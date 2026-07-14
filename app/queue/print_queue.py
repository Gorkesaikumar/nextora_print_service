"""Production-Grade Print Queue System coordinating FIFO, Priority, Delayed, Retry, and Dead-Letter Queues."""

import logging
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.database.repositories import PrintJobRepository
from app.models.entities import PrintJobModel
from app.queue.priority_manager import PriorityManager
from app.queue.retry_manager import RetryManager
from app.queue.scheduler import DelayedQueueScheduler

logger = logging.getLogger("nextora_print_service.queue.print_queue")


class PrintQueue:
    """Thread-safe production print queue coordinating job submission, prioritization, and dead-letter retrieval."""

    def __init__(
        self,
        job_repo: PrintJobRepository,
        retry_manager: Optional[RetryManager] = None,
        scheduler: Optional[DelayedQueueScheduler] = None,
    ):
        self.job_repo = job_repo
        self.retry_manager = retry_manager or RetryManager()
        self.scheduler = scheduler or DelayedQueueScheduler(job_repo)
        self._lock = threading.RLock()
        self._in_flight_job_ids: set = set()
        self._is_paused = False

    def pause(self) -> None:
        """Suspend dispensing of new jobs to worker threads (used during Auto Update)."""
        with self._lock:
            self._is_paused = True
            logger.info("PrintQueue has been PAUSED.")

    def resume(self) -> None:
        """Resume dispensing jobs."""
        with self._lock:
            self._is_paused = False
            logger.info("PrintQueue has been RESUMED.")

    def is_paused(self) -> bool:
        with self._lock:
            return self._is_paused

    def is_idle(self) -> bool:
        """Returns True if no jobs are currently printing in-flight."""
        with self._lock:
            return len(self._in_flight_job_ids) == 0

    def enqueue(
        self,
        job: PrintJobModel,
        delay_seconds: float = 0.0,
    ) -> PrintJobModel:
        """Add job to print queue with priority ranking and optional delay."""
        with self._lock:
            now_dt = datetime.now(timezone.utc)
            now_str = now_dt.isoformat()

            if delay_seconds > 0:
                job.status = "waiting"
                from datetime import timedelta
                job.scheduled_for = (now_dt + timedelta(seconds=delay_seconds)).isoformat()
            else:
                job.status = "pending"
                job.scheduled_for = ""


            job.updated_at = now_str
            self.job_repo.save_job(job)
            logger.info(
                "Enqueued job '%s' (printer: '%s', priority: %s, status: %s)",
                job.job_id,
                job.printer_name,
                job.priority,
                job.status,
            )
            return job

    def pop_next_job(self) -> Optional[PrintJobModel]:
        """Atomically fetch and claim the next highest-priority ready job from the queue."""
        with self._lock:
            if self._is_paused:
                return None

            # Promote any delayed jobs whose time has arrived

            self.scheduler.promote_due_jobs()

            ready_jobs = self.job_repo.get_ready_jobs(limit=10)
            for candidate in ready_jobs:
                if candidate.job_id in self._in_flight_job_ids:
                    continue

                # Atomically claim job
                candidate.status = "printing"
                candidate.started_at = datetime.now(timezone.utc).isoformat()
                candidate.updated_at = candidate.started_at
                self.job_repo.save_job(candidate)
                self._in_flight_job_ids.add(candidate.job_id)
                return candidate

            return None

    def release_job(self, job_id: str) -> None:
        """Remove job_id from in-flight memory tracking lock."""
        with self._lock:
            self._in_flight_job_ids.discard(job_id)

    def get_queue_size(self) -> int:
        """Count jobs currently waiting to be printed."""
        with self._lock:
            counts = self.job_repo.count_by_status()
            return counts.get("queued", 0) + counts.get("created", 0) + counts.get("waiting", 0)

    def get_statistics(self) -> Dict[str, Any]:
        """Retrieve comprehensive queue monitor metrics."""
        with self._lock:
            counts = self.job_repo.count_by_status()
            queue_size = counts.get("queued", 0) + counts.get("created", 0) + counts.get("waiting", 0)
            return {
                "queue_size": queue_size,
                "active_jobs": counts.get("printing", 0) + len(self._in_flight_job_ids),
                "waiting_jobs": counts.get("waiting", 0) + counts.get("queued", 0),
                "failed_jobs": counts.get("failed", 0),
                "retry_jobs": counts.get("retrying", 0),
                "completed_jobs": counts.get("completed", 0),
                "cancelled_jobs": counts.get("cancelled", 0),
                "status_breakdown": counts,
            }

    def get_dead_letter_jobs(self, limit: int = 50) -> List[PrintJobModel]:
        """Retrieve permanently failed jobs from Dead Letter Queue."""
        with self._lock:
            return self.job_repo.list_jobs(status="failed", limit=limit)

    def retry_job(self, job_id: str) -> Optional[PrintJobModel]:
        """Administrator action: retry a failed or dead-letter job."""
        with self._lock:
            job = self.job_repo.get_job(job_id)
            if not job:
                return None
            job.status = "queued"
            job.retry_count = 0
            job.error_message = ""
            job.scheduled_for = ""
            job.updated_at = datetime.now(timezone.utc).isoformat()
            self.job_repo.save_job(job)
            self._in_flight_job_ids.discard(job_id)
            logger.info("Administrator manually retried job '%s'", job_id)
            return job

    def cancel_job(self, job_id: str) -> Optional[PrintJobModel]:
        """Cancel a queued, waiting, or retrying job."""
        with self._lock:
            job = self.job_repo.get_job(job_id)
            if not job or job.status not in ("pending", "queued", "waiting", "retrying", "created"):
                return None
            job.status = "cancelled"
            job.updated_at = datetime.now(timezone.utc).isoformat()
            self.job_repo.save_job(job)
            self._in_flight_job_ids.discard(job_id)
            logger.info("Cancelled print job '%s'", job_id)
            return job

