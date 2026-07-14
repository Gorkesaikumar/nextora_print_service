"""Dashboard View for Nextora Print Engine Desktop Application.

Phase 13: Displays GREEN/YELLOW/RED health status for all subsystems.
"""

from typing import Any, Dict
from app.gui.api_client import NextoraApiClient


class DashboardView:
    """Dashboard UI logic and data binding with Phase 13 monitoring integration."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.state: Dict[str, Any] = {
            "app_status": "Running",
            "overall_status": "UNKNOWN",
            "api_status": "Checking...",
            "default_printer": "None",
            "connected_printers": 0,
            "queue_size": 0,
            "today_jobs": 0,
            "failed_jobs": 0,
            "app_version": "1.0.0",
            "cpu_percent": 0.0,
            "memory_percent": 0.0,
            "disk_free_mb": 0.0,
            "jobs_per_minute": 0.0,
            "components": {},
        }

    def refresh_data(self) -> Dict[str, Any]:
        """Fetch dashboard metrics and health from backend REST API."""
        health = self.api_client.get_health()
        monitoring = self.api_client.get_monitoring_health()
        metrics = self.api_client.get_metrics()
        printers = self.api_client.get_printer_status()
        stats = self.api_client.get_queue_statistics()
        failed = self.api_client.get_failed_jobs()
        default_printer = self.api_client.get_default_printer()

        api_ok = isinstance(health, dict) and health.get("status") in ("ok", "running", "healthy")
        overall = "GREEN" if api_ok else "RED"
        if isinstance(monitoring, dict):
            overall = monitoring.get("overall", overall)

        connected_count = 0
        if isinstance(printers, dict) and "online" in printers:
            connected_count = printers["online"]
        else:
            old_printers = self.api_client.get_printers()
            if isinstance(old_printers, list):
                connected_count = len(old_printers)

        self.state = {
            "app_status": "Running",
            "overall_status": overall,
            "api_status": "Online" if api_ok else "Offline",
            "default_printer": default_printer or "None",
            "connected_printers": connected_count,
            "queue_size": stats.get("queue_size", 0) if isinstance(stats, dict) else 0,
            "today_jobs": stats.get("completed_jobs", 0) if isinstance(stats, dict) else 0,
            "failed_jobs": len(failed) if isinstance(failed, list) else 0,
            "app_version": health.get("version", "1.0.0") if isinstance(health, dict) else "1.0.0",
            # Phase 13 metrics
            "cpu_percent": metrics.get("cpu_percent", 0.0) if isinstance(metrics, dict) else 0.0,
            "memory_percent": metrics.get("memory_percent", 0.0) if isinstance(metrics, dict) else 0.0,
            "disk_free_mb": metrics.get("disk_free_mb", 0.0) if isinstance(metrics, dict) else 0.0,
            "jobs_per_minute": metrics.get("jobs_per_minute", 0.0) if isinstance(metrics, dict) else 0.0,
            "components": monitoring.get("components", {}) if isinstance(monitoring, dict) else {},
        }

        return self.state


