"""Print job manager coordinating job persistence, priority resolution, and queue submission."""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.database.repositories import PrintJobRepository
from app.models.entities import PrintJobModel
from app.queue.print_queue import PrintQueue
from app.queue.priority_manager import PriorityManager

logger = logging.getLogger("nextora_print_service.queue.manager")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PrintJobManager:
    """Manages print job lifecycle, validation, priority ranking, and queue submission."""

    def __init__(self, job_repo: PrintJobRepository, print_queue: Optional[PrintQueue] = None):
        self.job_repo = job_repo
        self.print_queue = print_queue or PrintQueue(job_repo)

    def submit_job(
        self,
        job_type: str,
        printer_name: str,
        payload: Dict[str, Any],
        job_id: Optional[str] = None,
        priority: Optional[str] = None,
        copies: int = 1,
        delay_seconds: float = 0.0,
    ) -> PrintJobModel:
        """Create, validate, prioritize, and enqueue a new print job."""
        if not job_id:
            job_id = f"job-{uuid.uuid4().hex[:12]}"

        payload_json = json.dumps(payload)
        now_str = _now_iso()

        resolved_priority = PriorityManager.resolve_priority(
            requested_priority=priority or "Medium",
            job_type=job_type,
            payload=payload,
        )

        job = PrintJobModel(
            job_id=job_id,
            job_type=job_type,
            printer_name=printer_name,
            status="created",
            priority=resolved_priority,
            copies=max(1, copies),
            payload_json=payload_json,
            created_at=now_str,
            updated_at=now_str,
        )

        self.job_repo.save_job(job)
        enqueued_job = self.print_queue.enqueue(job, delay_seconds=delay_seconds)
        logger.info(
            "Submitted print job '%s' for printer '%s' [Priority: %s]",
            job_id,
            printer_name,
            resolved_priority,
        )
        return enqueued_job

    def get_job(self, job_id: str) -> Optional[PrintJobModel]:
        """Retrieve print job details by ID."""
        return self.job_repo.get_job(job_id)

    def list_jobs(
        self, status: Optional[str] = None, limit: int = 50
    ) -> List[PrintJobModel]:
        """Retrieve recent print jobs filtered by status."""
        return self.job_repo.list_jobs(status=status, limit=limit)

    def cancel_job(self, job_id: str) -> bool:
        """Cancel an existing print job."""
        job = self.print_queue.cancel_job(job_id)
        return job is not None and job.status == "cancelled"

    def retry_job(self, job_id: str) -> Optional[PrintJobModel]:
        """Retry a failed or dead-letter job."""
        return self.print_queue.retry_job(job_id)

    def delete_job(self, job_id: str) -> bool:
        """Delete a print job record completely."""
        return self.job_repo.delete_job(job_id)
