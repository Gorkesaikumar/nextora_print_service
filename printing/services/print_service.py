"""Print Service orchestrating print requests, offline queueing, and database persistence."""

import json
import logging
import time
from typing import Any, Dict, Optional

from printing.clients.print_engine_client import PrintEngineClient
from printing.exceptions import PrintEngineOfflineError
from printing.models import PrinterAdminSetting, PrintJob, PrintJobStatus
from printing.services.receipt_service import ReceiptService

logger = logging.getLogger("nextora_pos.printing.service")


class PrintService:
    """Orchestrates printing invoices and reports, handling offline queueing automatically."""

    def __init__(self, client: Optional[PrintEngineClient] = None):
        self.client = client or PrintEngineClient()

    def print_invoice(
        self,
        invoice_data: Dict[str, Any],
        restaurant_data: Optional[Dict[str, Any]] = None,
        printer_profile: Optional[str] = None,
    ) -> PrintJob:
        """Submit an invoice receipt for printing."""
        settings_obj = PrinterAdminSetting.get_settings()
        if not settings_obj.enable_printing:
            logger.info("Printing disabled in Admin Settings, skipping print for invoice %s", invoice_data.get("number"))
            job = PrintJob.objects.create(
                invoice_id=str(invoice_data.get("number", "")),
                printer_profile=printer_profile or settings_obj.default_printer_profile,
                receipt_type="INVOICE",
                status=PrintJobStatus.CANCELLED,
                error_message="Printing disabled by administrator",
            )
            return job

        payload = ReceiptService.generate_invoice_receipt(
            invoice_data,
            restaurant_data=restaurant_data,
            printer_profile=printer_profile or settings_obj.default_printer_profile,
        )

        job = self._create_job_with_retry(
            invoice_id=str(invoice_data.get("number", "INV-UNKNOWN")),
            printer_profile=payload.get("printer_profile", settings_obj.default_printer_profile),
            receipt_type="INVOICE",
            payload_json=json.dumps(payload),
            status=PrintJobStatus.PENDING,
            copies=settings_obj.max_copies if invoice_data.get("copies") else 1,
            cashier=str(invoice_data.get("cashier", {}).get("name", "")),
        )

        return self._dispatch_job(job, payload)

    @staticmethod
    def _create_job_with_retry(**kwargs) -> PrintJob:
        from django.db import OperationalError
        for attempt in range(10):
            try:
                return PrintJob.objects.create(**kwargs)
            except OperationalError as e:
                if "locked" in str(e).lower() and attempt < 9:
                    time.sleep(0.01 * (attempt + 1))
                else:
                    raise

    @staticmethod
    def _save_job_with_retry(job: PrintJob, update_fields=None) -> None:
        from django.db import OperationalError
        for attempt in range(10):
            try:
                job.save(update_fields=update_fields)
                return
            except OperationalError as e:
                if "locked" in str(e).lower() and attempt < 9:
                    time.sleep(0.01 * (attempt + 1))
                else:
                    raise

    def print_shift_closing(
        self,
        shift_data: Dict[str, Any],
        restaurant_data: Optional[Dict[str, Any]] = None,
        printer_profile: Optional[str] = None,
    ) -> PrintJob:
        """Submit a shift closing report for printing."""
        payload = ReceiptService.generate_shift_closing_receipt(shift_data, restaurant_data, printer_profile)
        job = PrintJob.objects.create(
            invoice_id=payload["invoice"]["number"],
            printer_profile=payload["printer_profile"],
            receipt_type="SHIFT_REPORT",
            payload_json=json.dumps(payload),
            status=PrintJobStatus.PENDING,
        )
        return self._dispatch_job(job, payload)

    def _dispatch_job(self, job: PrintJob, payload: Dict[str, Any]) -> PrintJob:
        start_ts = time.time()
        try:
            job.status = PrintJobStatus.QUEUED
            self._save_job_with_retry(job, update_fields=["status"])

            res = self.client.send_print_job(payload)
            elapsed_ms = int((time.time() - start_ts) * 1000)

            if res.get("success"):
                job.status = PrintJobStatus.PRINTED
                job.duration_ms = elapsed_ms
                self._save_job_with_retry(job, update_fields=["status", "duration_ms"])
                logger.info("Print successful: job_id=%s duration=%dms", job.job_id, elapsed_ms)
            else:
                job.status = PrintJobStatus.FAILED
                job.error_message = str(res.get("error", "Print failed"))
                job.duration_ms = elapsed_ms
                self._save_job_with_retry(job, update_fields=["status", "error_message", "duration_ms"])
                logger.error("Print failed for job %s: %s", job.job_id, job.error_message)

        except PrintEngineOfflineError as e:
            elapsed_ms = int((time.time() - start_ts) * 1000)
            logger.warning("Printing Service Offline - saving job %s for automatic offline retry (%s)", job.job_id, e)
            job.status = PrintJobStatus.PENDING
            job.error_message = f"Printing Service Offline: {e}"
            job.duration_ms = elapsed_ms
            self._save_job_with_retry(job, update_fields=["status", "error_message", "duration_ms"])
        except Exception as e:
            elapsed_ms = int((time.time() - start_ts) * 1000)
            job.status = PrintJobStatus.FAILED
            job.error_message = str(e)
            job.duration_ms = elapsed_ms
            self._save_job_with_retry(job, update_fields=["status", "error_message", "duration_ms"])

        return job

    def process_offline_queue(self, limit: int = 50) -> int:
        """Retry pending/offline jobs when Print Engine returns online."""
        pending_jobs = PrintJob.objects.filter(status=PrintJobStatus.PENDING).order_by("created_at")[:limit]
        if not pending_jobs:
            return 0

        # Quick health check first
        try:
            self.client.health_check()
        except Exception:
            logger.debug("Print engine still offline during process_offline_queue check")
            return 0

        success_count = 0
        for job in pending_jobs:
            try:
                payload = json.loads(job.payload_json)
                job.retry_count += 1
                self._save_job_with_retry(job, update_fields=["retry_count"])
                self._dispatch_job(job, payload)
                if job.status == PrintJobStatus.PRINTED:
                    success_count += 1
            except Exception as e:
                logger.debug("Offline queue job %s retry failed: %s", job.job_id, e)

        return success_count
