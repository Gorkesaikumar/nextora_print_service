"""Diagnostics View for Nextora Print Engine Desktop Application."""

import json
import platform
import sys
from typing import Any, Dict
from app.gui.api_client import NextoraApiClient


class DiagnosticsView:
    """System Diagnostics UI logic and report generator."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.state: Dict[str, Any] = {}

    def refresh_data(self) -> Dict[str, Any]:
        """Fetch diagnostics from API and local system environment."""
        diag = self.api_client.get_diagnostics()
        health = self.api_client.get_health()
        queue_st = self.api_client.get_queue_status()

        self.state = {
            "api_status": "OK" if isinstance(health, dict) and health.get("status") == "healthy" else "ERROR",
            "printer_status": diag.get("printer_status", "Ready") if isinstance(diag, dict) else "Ready",
            "driver_status": diag.get("driver_status", "Installed") if isinstance(diag, dict) else "Installed",
            "database_status": diag.get("database_status", "OK") if isinstance(diag, dict) else "OK",
            "queue_status": queue_st.get("status", "running") if isinstance(queue_st, dict) else "running",
            "windows_version": platform.platform(),
            "python_version": sys.version.split(" ")[0],
            "raw_diagnostics": diag if isinstance(diag, dict) else {},
        }
        return self.state

    def generate_diagnostic_report(self) -> str:
        """Produce a formatted JSON diagnostic report."""
        if not self.state:
            self.refresh_data()
        return json.dumps(
            {
                "report_title": "Nextora Print Engine Diagnostic Report",
                "system": {
                    "windows_version": self.state.get("windows_version"),
                    "python_version": self.state.get("python_version"),
                },
                "status": {
                    "api_status": self.state.get("api_status"),
                    "printer_status": self.state.get("printer_status"),
                    "driver_status": self.state.get("driver_status"),
                    "database_status": self.state.get("database_status"),
                    "queue_status": self.state.get("queue_status"),
                },
                "raw": self.state.get("raw_diagnostics", {}),
            },
            indent=2,
        )
