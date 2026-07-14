"""Serializers for Nextora POS printing endpoints."""

from typing import Any, Dict


class PrintJobSerializer:
    """Serializes PrintJob models to dictionary representations."""

    @classmethod
    def serialize(cls, job: Any) -> Dict[str, Any]:
        return {
            "job_id": job.job_id,
            "invoice_id": job.invoice_id,
            "printer_profile": job.printer_profile,
            "receipt_type": job.receipt_type,
            "status": job.status,
            "error_message": job.error_message,
            "retry_count": job.retry_count,
            "duration_ms": job.duration_ms,
            "copies": job.copies,
            "cashier": job.cashier,
            "created_at": job.created_at.isoformat() if hasattr(job.created_at, "isoformat") else str(job.created_at),
        }
