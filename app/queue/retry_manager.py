"""Retry Manager handling print job retries, backoff delays, and dead-letter classification."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Tuple
from app.models.entities import PrintJobModel

logger = logging.getLogger("nextora_print_service.queue.retry_manager")


class RetryManager:
    """Manages retry scheduling, exponential backoff, and dead-letter queue classification."""

    def __init__(self, max_retries: int = 3, base_delay_seconds: float = 0.0):
        self.max_retries = max_retries
        self.base_delay_seconds = base_delay_seconds

    def compute_next_retry(self, job: PrintJobModel, error_message: str) -> Tuple[bool, str, str]:
        """Determine if job should retry or fail permanently.

        Returns:
            (should_retry, new_status, scheduled_for_iso_string)
        """
        current_retries = getattr(job, "retry_count", 0)
        job_max_retries = self.max_retries


        if current_retries < job_max_retries:
            next_retry_count = current_retries + 1
            delay_sec = self.base_delay_seconds * (2 ** (next_retry_count - 1))
            scheduled_for = (
                (datetime.now(timezone.utc) + timedelta(seconds=delay_sec)).isoformat()
                if delay_sec > 0
                else ""
            )
            logger.warning(
                "Job '%s' scheduled for retry %d/%d after %.1fs delay (error: %s)",
                job.job_id,
                next_retry_count,
                job_max_retries,
                delay_sec,
                error_message,
            )
            return True, "pending", scheduled_for


        # Exceeded max retries -> Move permanently to Dead Letter Queue (status = "failed")
        logger.error(
            "Job '%s' exceeded maximum retries (%d). Moving to Dead Letter Queue (failed). Error: %s",
            job.job_id,
            job_max_retries,
            error_message,
        )
        return False, "failed", ""
