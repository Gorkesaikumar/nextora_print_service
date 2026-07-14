"""Scheduler for delayed and retrying print jobs."""

import logging
from datetime import datetime, timezone
from typing import List
from app.database.repositories import PrintJobRepository
from app.models.entities import PrintJobModel

logger = logging.getLogger("nextora_print_service.queue.scheduler")


class DelayedQueueScheduler:
    """Manages delayed/scheduled print jobs, promoting them when due."""

    def __init__(self, job_repo: PrintJobRepository):
        self.job_repo = job_repo

    def promote_due_jobs(self) -> int:
        """Scan delayed/retry jobs and promote any whose scheduled_for time has arrived."""
        now_str = datetime.now(timezone.utc).isoformat()
        # Fetch retrying or waiting jobs
        candidate_jobs = self.job_repo.list_jobs(statuses=["retrying", "waiting"], limit=100)
        promoted = 0

        for job in candidate_jobs:
            scheduled_for = getattr(job, "scheduled_for", "")
            if scheduled_for and scheduled_for <= now_str:
                job.status = "queued"
                job.scheduled_for = ""
                job.updated_at = now_str
                self.job_repo.save_job(job)
                promoted += 1
                logger.debug("Promoted delayed job '%s' to queued status.", job.job_id)

        return promoted
