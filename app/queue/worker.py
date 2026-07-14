"""Background worker pool processing asynchronous print jobs from PrintQueue."""

import base64
import json
import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.database.repositories import (
    LogRepository,
    PrinterProfileRepository,
    PrintHistoryRepository,
    PrintJobRepository,
)
from app.models.entities import (
    ErrorLogModel,
    PrinterProfileModel,
    PrintHistoryModel,
    PrintJobModel,
)
from app.queue.print_queue import PrintQueue
from app.renderers.escpos_renderer import EscposRenderer
from app.adapters.factory import PrinterAdapterFactory
from app.builders.receipt_builder import ReceiptBuilder

logger = logging.getLogger("nextora_print_service.queue.worker")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PrintQueueWorker:
    """Multi-threaded background worker pool monitoring PrintQueue and dispatching jobs to PrintEngine."""

    def __init__(
        self,
        job_repo: PrintJobRepository,
        history_repo: PrintHistoryRepository,
        printer_repo: PrinterProfileRepository,
        log_repo: Optional[LogRepository] = None,
        print_queue: Optional[PrintQueue] = None,
        print_engine: Optional[Any] = None,
        poll_interval_seconds: float = 0.5,
        worker_count: int = 1,
        max_retries: int = 0,
    ):

        self.job_repo = job_repo
        self.history_repo = history_repo
        self.printer_repo = printer_repo
        self.log_repo = log_repo
        self.print_queue = print_queue or PrintQueue(job_repo)
        self.print_queue.retry_manager.max_retries = max_retries
        self.print_engine = print_engine
        self.poll_interval_seconds = poll_interval_seconds
        self.worker_count = max(1, worker_count)
        self.max_retries = max_retries

        self._stop_event = threading.Event()
        self._notify_event = threading.Event()
        self._threads: List[threading.Thread] = []

    @property
    def _thread(self) -> Optional[threading.Thread]:
        return self._threads[0] if self._threads else None


    def start(self) -> None:
        """Start background worker pool threads."""
        if self._threads and any(t.is_alive() for t in self._threads):
            return

        self._stop_event.clear()
        self._notify_event.clear()
        self._threads = []

        for idx in range(self.worker_count):
            thread = threading.Thread(
                target=self._run_loop,
                name=f"PrintQueueWorkerThread-{idx+1}",
                daemon=True,
            )
            thread.start()
            self._threads.append(thread)

        logger.info("PrintQueueWorker started pool with %d worker threads.", len(self._threads))

    def stop(self, timeout: float = 3.0) -> None:
        """Gracefully terminate all worker pool threads."""
        self._stop_event.set()
        self._notify_event.set()
        for thread in self._threads:
            if thread.is_alive():
                thread.join(timeout=timeout)
        self._threads.clear()
        logger.info("PrintQueueWorker pool stopped.")

    def notify(self) -> None:
        """Wake up workers immediately to process queued jobs."""
        self._notify_event.set()

    def _run_loop(self) -> None:
        """Worker thread processing loop."""
        while not self._stop_event.is_set():
            try:
                processed = self.process_pending_jobs()
                if processed == 0:
                    self._notify_event.wait(timeout=self.poll_interval_seconds)
                    self._notify_event.clear()
            except Exception as e:
                logger.error("Unhandled exception in PrintQueueWorker loop: %s", e)
                time.sleep(1.0)

    def process_pending_jobs(self) -> int:
        """Pop and process available jobs from the queue."""
        job = self.print_queue.pop_next_job()
        if not job:
            return 0

        try:
            self._execute_single_job(job)
        finally:
            self.print_queue.release_job(job.job_id)

        return 1

    def _execute_single_job(self, job: PrintJobModel) -> None:
        """Execute single print job lifecycle using PrintEngine."""
        start_time = time.monotonic()
        printer_name = job.printer_name or ""
        profile = self.printer_repo.get_by_name(printer_name)

        payload_dict: Dict[str, Any] = {}
        try:
            payload_dict = json.loads(job.payload_json or "{}")
        except Exception:
            payload_dict = {}

        # Render binary ESC/POS payload
        raw_payload = b""
        if payload_dict.get("raw_base64"):
            try:
                raw_payload = base64.b64decode(payload_dict["raw_base64"])
            except Exception as e:
                logger.error("Failed decoding raw_base64 for job %s: %s", job.job_id, e)
        elif payload_dict.get("raw_bytes") and isinstance(payload_dict["raw_bytes"], bytes):
            raw_payload = payload_dict["raw_bytes"]
        else:
            try:
                raw_payload = EscposRenderer.render(payload_dict)
            except Exception:
                paper_width = profile.paper_width_mm if profile else 80
                raw_payload = ReceiptBuilder.from_dict(payload_dict, paper_width_mm=paper_width)

        success = False
        error_message = ""

        # Dispatch via Universal Print Engine
        if self.print_engine:
            res = self.print_engine.print_raw(
                printer_name=printer_name,
                escpos_bytes=raw_payload,
                job_id=job.job_id,
                copies=getattr(job, "copies", 1),
            )
            success = res.get("success", False)
            error_message = res.get("error", "")
        else:
            # Fallback direct adapter dispatch if engine not injected
            from app.adapters.factory import PrinterAdapterFactory
            target_profile = profile or PrinterProfileModel(
                name=printer_name, display_name=printer_name, printer_type="windows_raw", port_or_path=printer_name
            )
            adapter = PrinterAdapterFactory.create_adapter(target_profile)
            try:
                for _ in range(getattr(job, "copies", 1)):
                    success = adapter.print_raw(raw_payload, document_name=f"Nextora Job {job.job_id}")
                    if not success:
                        break
            except Exception as err:
                success = False
                error_message = str(err)

        duration_ms = int((time.monotonic() - start_time) * 1000)
        now_str = _now_iso()

        if success:
            job.status = "completed"
            job.finished_at = now_str
            job.duration_ms = duration_ms
            logger.info("Completed print job '%s' on printer '%s' in %d ms", job.job_id, printer_name, duration_ms)
        else:
            should_retry, new_status, scheduled_for = self.print_queue.retry_manager.compute_next_retry(
                job, error_message or "Printer communication failed"
            )
            job.status = new_status
            job.error_message = error_message
            if should_retry:
                job.retry_count = getattr(job, "retry_count", 0) + 1
                job.scheduled_for = scheduled_for
            else:
                job.finished_at = now_str
                if self.log_repo:
                    self.log_repo.record_error(
                        ErrorLogModel(
                            error_type="JOB_EXECUTION_FAILURE",
                            message=f"Job '{job.job_id}' failed on printer '{printer_name}'",
                            context_json=json.dumps({"job_id": job.job_id, "error": error_message}),
                        )
                    )

        self.job_repo.save_job(job)

        # Audit History
        history_entry = PrintHistoryModel(
            job_id=job.job_id,
            printer_name=printer_name,
            status=job.status,
            printed_at=now_str,
            duration_ms=duration_ms,
            details_json=json.dumps(
                {
                    "job_type": job.job_type,
                    "payload_size": len(raw_payload),
                    "error": error_message,
                    "priority": getattr(job, "priority", "Medium"),
                }
            ),
        )
        self.history_repo.record_history(history_entry)
