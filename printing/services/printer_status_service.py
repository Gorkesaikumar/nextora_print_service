"""Services for inspecting printer hardware status and querying/reprinting print history."""

import json
from typing import Any, Dict, List, Optional

from printing.clients.print_engine_client import PrintEngineClient
from printing.models import PrintJob, PrintJobStatus
from printing.services.print_service import PrintService


class PrinterStatusService:
    """Checks overall engine health and individual printer hardware status."""

    def __init__(self, client: Optional[PrintEngineClient] = None):
        self.client = client or PrintEngineClient()

    def get_dashboard_status(self) -> Dict[str, Any]:
        """Aggregate printer status, queue size, today's prints, and failed prints for dashboard."""
        online = False
        try:
            health = self.client.health_check()
            online = isinstance(health, dict) and health.get("status") == "healthy"
        except Exception:
            online = False

        failed_jobs = PrintJob.objects.filter(status=PrintJobStatus.FAILED).count()
        today_jobs = PrintJob.objects.filter(status=PrintJobStatus.PRINTED).count()
        pending_jobs = PrintJob.objects.filter(status=PrintJobStatus.PENDING).count()

        return {
            "printer_online": online,
            "printer_offline": not online,
            "queue_size": pending_jobs,
            "failed_prints": failed_jobs,
            "todays_prints": today_jobs,
        }


class PrintHistoryService:
    """Manages historical print jobs and reprint capabilities."""

    @classmethod
    def list_history(
        cls,
        invoice_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[PrintJob]:
        """Retrieve print history filtered by invoice ID or status."""
        qs = PrintJob.objects.all()
        if invoice_id:
            qs = qs.filter(invoice_id__icontains=invoice_id)
        if status:
            qs = qs.filter(status=status)
        return list(qs[:limit])

    @classmethod
    def reprint_job(cls, job_id: str, client: Optional[PrintEngineClient] = None) -> PrintJob:
        """Reprint a specific historical print job by its job_id."""
        job = PrintJob.objects.get(job_id=job_id)
        payload = json.loads(job.payload_json)

        service = PrintService(client=client)
        return service._dispatch_job(job, payload)

    @classmethod
    def reprint_last_receipt(cls, client: Optional[PrintEngineClient] = None) -> Optional[PrintJob]:
        """Reprint the most recent receipt."""
        last_job = PrintJob.objects.first()
        if not last_job:
            return None
        payload = json.loads(last_job.payload_json)
        service = PrintService(client=client)
        return service._dispatch_job(last_job, payload)
