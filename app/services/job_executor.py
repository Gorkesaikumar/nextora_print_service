"""Job Executor and Print Job management service for thread-safe print execution."""

import json
import logging
import threading

import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.models.entities import PrintHistoryModel, PrintJobModel
from app.services.printer_connection_service import PrinterConnectionService

logger = logging.getLogger("nextora_print_service.services.executor")


@dataclass
class PrintJobExecutionResult:
    """Result of a Print Job execution."""

    success: bool
    job_id: str
    printer: str
    duration: str
    duration_ms: int = 0
    status: str = "completed"
    error_message: Optional[str] = None
    copies: int = 1


class JobExecutor:
    """Thread-safe print job executor preventing race conditions across concurrent print jobs."""

    def __init__(
        self,
        connection_service: PrinterConnectionService,
        job_repo=None,
        history_repo=None,
    ):
        self.connection_service = connection_service
        self.job_repo = job_repo
        self.history_repo = history_repo
        self._printer_locks: Dict[str, threading.Lock] = {}
        self._global_lock = threading.Lock()

    def _get_printer_lock(self, printer_name: str) -> threading.Lock:
        with self._global_lock:
            if printer_name not in self._printer_locks:
                self._printer_locks[printer_name] = threading.Lock()
            return self._printer_locks[printer_name]

    def execute_job(
        self,
        printer_name: str,
        escpos_bytes: bytes,
        job_id: Optional[str] = None,
        copies: int = 1,
        dry_run: bool = False,
        mode: str = "Normal",
    ) -> PrintJobExecutionResult:
        """Execute a print job safely with locking, multiple copies, logging, and history persistence."""
        job_id = job_id or f"JOB{uuid.uuid4().hex[:8].upper()}"
        created_time = datetime.now(timezone.utc).isoformat()
        started_time = datetime.now(timezone.utc).isoformat()
        start_t = time.perf_counter()

        logger.info("Print Started: Job ID '%s' on printer '%s' (copies=%d, mode=%s)", job_id, printer_name, copies, mode)

        # 1. Record job creation in DB if repo available
        if self.job_repo:
            try:
                existing = self.job_repo.get_job(job_id)
                if existing:
                    self.job_repo.update_status(job_id, "printing")
                else:
                    job_model = PrintJobModel(
                        job_id=job_id,
                        job_type="receipt",
                        printer_name=printer_name,
                        status="printing",
                        created_at=created_time,
                        updated_at=started_time,
                    )
                    self.job_repo.save_job(job_model)
            except Exception as e:
                logger.warning("Failed saving initial print job '%s' to database: %s", job_id, e)


        # 2. Check Dry Run or Preview Mode
        if dry_run or mode.lower() in ("dry run", "preview mode"):
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            duration_str = f"{duration_ms / 1000.0:.1f}s"
            logger.info("Print Success (Dry Run): Job ID '%s' completed without hardware output in %s", job_id, duration_str)
            self._record_completion(job_id, printer_name, "completed", duration_ms, error_msg=None)
            return PrintJobExecutionResult(
                success=True,
                job_id=job_id,
                printer=printer_name,
                duration=duration_str,
                duration_ms=duration_ms,
                status="completed",
                copies=copies,
            )

        # 3. Acquire printer lock to prevent race conditions
        lock = self._get_printer_lock(printer_name)
        with lock:
            logger.info("Printer Selected: '%s' locked for Job ID '%s'", printer_name, job_id)
            last_error = None
            total_duration_ms = 0

            for copy_idx in range(max(1, copies)):
                logger.debug("Sending copy %d of %d for Job '%s'", copy_idx + 1, copies, job_id)
                res = self.connection_service.send_bytes(printer_name, escpos_bytes)
                total_duration_ms += res.duration_ms
                if not res.success:
                    last_error = res.error_message
                    break

            duration_sec = (time.perf_counter() - start_t)
            duration_str = f"{duration_sec:.1f}s"
            final_duration_ms = int(duration_sec * 1000)

            if last_error is None:
                logger.info("Data Sent & Print Success: Job ID '%s' on printer '%s' duration %s", job_id, printer_name, duration_str)
                self._record_completion(job_id, printer_name, "completed", final_duration_ms, error_msg=None)
                return PrintJobExecutionResult(
                    success=True,
                    job_id=job_id,
                    printer=printer_name,
                    duration=duration_str,
                    duration_ms=final_duration_ms,
                    status="completed",
                    copies=copies,
                )

            logger.error("Print Failed: Job ID '%s' on printer '%s' failed: %s", job_id, printer_name, last_error)
            self._record_completion(job_id, printer_name, "failed", final_duration_ms, error_msg=last_error)
            return PrintJobExecutionResult(
                success=False,
                job_id=job_id,
                printer=printer_name,
                duration=duration_str,
                duration_ms=final_duration_ms,
                status="failed",
                error_message=last_error,
                copies=copies,
            )

    def _record_completion(
        self,
        job_id: str,
        printer_name: str,
        status: str,
        duration_ms: int,
        error_msg: Optional[str] = None,
    ) -> None:
        completed_time = datetime.now(timezone.utc).isoformat()
        if self.job_repo:
            try:
                self.job_repo.update_status(job_id, status)
            except Exception as e:
                logger.debug("Failed updating job status in DB: %s", e)

        if self.history_repo:
            try:
                history = PrintHistoryModel(
                    job_id=job_id,
                    printer_name=printer_name,
                    status=status,
                    details_json=json.dumps({"error": error_msg}) if error_msg else "{}",
                    duration_ms=duration_ms,
                    printed_at=completed_time,
                )
                self.history_repo.record_history(history)
            except Exception as e:
                logger.debug("Failed recording history in DB: %s", e)

