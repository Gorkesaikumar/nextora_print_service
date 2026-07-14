"""Universal Print Engine coordinating hardware print execution.

Receives rendered ESC/POS binary streams and executes them safely across supported printers.
Never generates receipts itself.
"""

import logging
from typing import Any, Dict, List, Optional
from app.services.job_executor import JobExecutor
from app.services.printer_connection_service import PrinterConnectionService

logger = logging.getLogger("nextora_print_service.services.print_engine")


class PrintEngine:
    """Universal print engine responsible only for transmitting ESC/POS bytes to printers."""

    def __init__(
        self,
        connection_service: Optional[PrinterConnectionService] = None,
        job_executor: Optional[JobExecutor] = None,
        job_repo=None,
        history_repo=None,
    ):
        self.connection_service = connection_service or PrinterConnectionService()
        self.job_executor = job_executor or JobExecutor(
            self.connection_service, job_repo=job_repo, history_repo=history_repo
        )
        self.job_repo = job_repo
        self.history_repo = history_repo

    def print_raw(
        self,
        printer_name: str,
        escpos_bytes: bytes,
        job_id: Optional[str] = None,
        copies: int = 1,
        dry_run: bool = False,
        mode: str = "Normal",
    ) -> Dict[str, Any]:
        """Execute print job using pre-rendered ESC/POS bytes."""
        res = self.job_executor.execute_job(
            printer_name=printer_name,
            escpos_bytes=escpos_bytes,
            job_id=job_id,
            copies=copies,
            dry_run=dry_run,
            mode=mode,
        )

        output: Dict[str, Any] = {
            "success": res.success,
            "job_id": res.job_id,
            "printer": res.printer,
            "duration": res.duration,
            "status": res.status,
            "copies": res.copies,
        }
        if not res.success:
            output["error"] = res.error_message
        return output

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve print job details by job ID."""
        if not self.job_repo:
            return None
        job = self.job_repo.get_job(job_id)
        if not job:
            return None
        return {
            "job_id": job.job_id,
            "printer_name": job.printer_name,
            "job_type": job.job_type,
            "status": job.status,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
        }

    def list_jobs(self) -> List[Dict[str, Any]]:
        """List active/recent print jobs."""
        if not self.job_repo:
            return []
        jobs = self.job_repo.list_jobs()
        return [
            {
                "job_id": j.job_id,
                "printer_name": j.printer_name,
                "job_type": j.job_type,
                "status": j.status,
                "created_at": j.created_at,
                "updated_at": j.updated_at,
            }
            for j in jobs
        ]

    def list_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Retrieve print job execution history."""
        if not self.history_repo:
            return []
        history = self.history_repo.list_history(limit=limit)
        return [
            {
                "id": h.id,
                "job_id": h.job_id,
                "printer_name": h.printer_name,
                "status": h.status,
                "error_message": getattr(h, "error_message", None) or getattr(h, "details_json", ""),
                "duration_ms": h.duration_ms,
                "printed_at": h.printed_at,
            }
            for h in history
        ]


    def delete_job(self, job_id: str) -> bool:
        """Delete a print job record by ID."""
        if not self.job_repo:
            return False
        return self.job_repo.delete_job(job_id)
