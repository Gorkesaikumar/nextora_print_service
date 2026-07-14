"""Comprehensive Unit Tests for Nextora POS Django Print Engine Integration (Phase 10)."""

from concurrent.futures import ThreadPoolExecutor
import json
from unittest.mock import MagicMock
from django.test import Client, TransactionTestCase
from printing.clients.print_engine_client import PrintEngineClient
from printing.exceptions import PrintEngineOfflineError, PrintJobTimeoutError
from printing.models import PrinterAdminSetting, PrintJob, PrintJobStatus
from printing.services import (
    PrintHistoryService,
    PrintService,
    PrinterStatusService,
    ReceiptService,
)
from printing.signals.handlers import payment_completed


class TestDjangoPrintIntegration(TransactionTestCase):
    """Test suite for Phase 10 Django POS <-> Print Engine integration."""

    def setUp(self):
        PrintJob.objects.all().delete()
        self.mock_client = MagicMock(spec=PrintEngineClient)
        self.mock_client.health_check.return_value = {"status": "healthy", "version": "2.4.0"}
        self.mock_client.send_print_job.return_value = {"success": True, "job_id": "mock-print-1"}

    def test_successful_printing(self):
        """Test standard successful invoice receipt printing."""
        service = PrintService(client=self.mock_client)
        invoice = {
            "number": "INV-1001",
            "date": "2026-07-10 12:30:00",
            "subtotal": 50.0,
            "tax_total": 5.0,
            "total": 55.0,
            "items": [{"name": "Coffee", "quantity": 2, "unit_price": 25.0}],
            "payment_method": "CARD",
        }

        job = service.print_invoice(invoice)
        self.assertEqual(job.status, PrintJobStatus.PRINTED)
        self.assertEqual(job.invoice_id, "INV-1001")
        self.mock_client.send_print_job.assert_called_once()

    def test_printer_offline_and_offline_queue_retry(self):
        """Test offline mode saving pending jobs and retrying automatically when available."""
        offline_client = MagicMock(spec=PrintEngineClient)
        offline_client.send_print_job.side_effect = PrintEngineOfflineError("Engine offline")

        service = PrintService(client=offline_client)
        invoice = {"number": "INV-OFFLINE-1", "total": 20.0, "items": []}

        job = service.print_invoice(invoice)
        self.assertEqual(job.status, PrintJobStatus.PENDING)
        self.assertIn("Offline", job.error_message)

        # Now simulate engine coming back online
        online_client = MagicMock(spec=PrintEngineClient)
        online_client.health_check.return_value = {"status": "healthy"}
        online_client.send_print_job.return_value = {"success": True}

        service.client = online_client
        processed = service.process_offline_queue()
        self.assertEqual(processed, 1)

        job.refresh_from_db()
        self.assertEqual(job.status, PrintJobStatus.PRINTED)
        self.assertEqual(job.retry_count, 1)

    def test_print_timeout_handling(self):
        """Test handling when Print Engine times out."""
        timeout_client = MagicMock(spec=PrintEngineClient)
        timeout_client.send_print_job.side_effect = PrintJobTimeoutError("Timeout exceeded 5.0s")

        service = PrintService(client=timeout_client)
        job = service.print_invoice({"number": "INV-TIMEOUT"})
        self.assertEqual(job.status, PrintJobStatus.FAILED)
        self.assertIn("Timeout exceeded", job.error_message)

    def test_large_receipts_handling(self):
        """Test receipt generation and printing with 150+ items."""
        items = [{"name": f"Item #{i}", "quantity": 1, "unit_price": 10.0} for i in range(1, 151)]
        invoice = {
            "number": "INV-LARGE-150",
            "items": items,
            "total": 1500.0,
        }

        service = PrintService(client=self.mock_client)
        job = service.print_invoice(invoice)

        self.assertEqual(job.status, PrintJobStatus.PRINTED)
        payload = json.loads(job.payload_json)
        self.assertEqual(len(payload["items"]), 150)

    def test_100_concurrent_requests(self):
        """Test system stability under 100 concurrent print job submissions."""
        PrinterAdminSetting.get_settings()
        service = PrintService(client=self.mock_client)

        def submit_job(idx: int):
            inv = {"number": f"INV-CONCURRENT-{idx}", "total": 10.0, "items": []}
            return service.print_invoice(inv)

        with ThreadPoolExecutor(max_workers=5) as executor:
            jobs = list(executor.map(submit_job, range(100)))

        self.assertEqual(len(jobs), 100)
        self.assertEqual(PrintJob.objects.filter(status=PrintJobStatus.PRINTED).count(), 100)
        self.assertEqual(self.mock_client.send_print_job.call_count, 100)

    def test_payment_completed_signal(self):
        """Test payment_completed Django signal automatically triggering a print job."""
        from unittest.mock import patch
        with patch("printing.services.print_service.PrintEngineClient") as mock_cls:
            instance = mock_cls.return_value
            instance.send_print_job.return_value = {"success": True}

            invoice = {"number": "INV-SIGNAL-1", "total": 99.0}
            payment_completed.send(sender=self.__class__, invoice_data=invoice)

            job = PrintJob.objects.filter(invoice_id="INV-SIGNAL-1").first()
            self.assertIsNotNone(job)
            self.assertEqual(job.status, PrintJobStatus.PRINTED)

    def test_reprint_receipt_and_history_service(self):
        """Test listing print history and reprinting an existing job."""
        service = PrintService(client=self.mock_client)
        job1 = service.print_invoice({"number": "INV-HIST-1", "total": 30.0})

        history = PrintHistoryService.list_history(invoice_id="INV-HIST-1")
        self.assertEqual(len(history), 1)

        reprinted = PrintHistoryService.reprint_job(job1.job_id, client=self.mock_client)
        self.assertEqual(reprinted.status, PrintJobStatus.PRINTED)

    def test_admin_settings_endpoints(self):
        """Test API endpoints for managing Admin Printing Settings."""
        client = Client()
        resp = client.post(
            "/api/printing/settings",
            data=json.dumps({"enable_printing": True, "receipt_width": 58, "max_copies": 2}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["receipt_width"], 58)
        self.assertEqual(data["max_copies"], 2)
