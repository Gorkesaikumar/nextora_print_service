"""Queue Monitor View for Nextora Print Engine Desktop Application."""

from typing import Any, Dict, List
from app.gui.api_client import NextoraApiClient


class QueueMonitorView:
    """Queue Monitor UI logic and operations."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.jobs: List[Dict[str, Any]] = []
        self.failed_jobs: List[Dict[str, Any]] = []

    def refresh_data(self) -> Dict[str, Any]:
        """Fetch print queue jobs and status via API."""
        self.jobs = self.api_client.get_queue_jobs()
        self.failed_jobs = self.api_client.get_failed_jobs()
        pending = [j for j in self.jobs if j.get("status") == "PENDING"]
        printing = [j for j in self.jobs if j.get("status") == "PROCESSING"]
        completed = [j for j in self.jobs if j.get("status") == "COMPLETED"]
        retry_queue = [j for j in self.jobs if j.get("status") == "RETRY_PENDING"]

        return {
            "pending_count": len(pending),
            "printing_count": len(printing),
            "completed_count": len(completed),
            "failed_count": len(self.failed_jobs),
            "retry_count": len(retry_queue),
            "jobs": self.jobs,
            "failed_jobs": self.failed_jobs,
        }

    def retry_job(self, job_id: str) -> Dict[str, Any]:
        """Retry a failed job via API."""
        res = self.api_client.retry_job(job_id)
        self.refresh_data()
        return res

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """Cancel a pending/active job via API."""
        res = self.api_client.cancel_job(job_id)
        self.refresh_data()
        return res

    def delete_job(self, job_id: str) -> Dict[str, Any]:
        """Delete a job from queue via API."""
        res = self.api_client.delete_job(job_id)
        self.refresh_data()
        return res
