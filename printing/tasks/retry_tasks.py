"""Background tasks for retrying offline print queue items."""

import logging
from printing.services.print_service import PrintService

logger = logging.getLogger("nextora_pos.printing.tasks")


def retry_pending_jobs_task(limit: int = 50) -> int:
    """Run PrintService.process_offline_queue to send any queued offline print jobs."""
    logger.info("Executing periodic retry_pending_jobs_task")
    service = PrintService()
    processed = service.process_offline_queue(limit=limit)
    logger.info("Processed %d offline print jobs successfully", processed)
    return processed
