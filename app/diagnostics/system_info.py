"""Diagnostic utilities for runtime inspection and health checks."""

import time
from typing import Any, Dict
from app.database.session import DatabaseManager

_START_TIME = time.time()


class DiagnosticsService:
    """Provides system diagnostics, uptime statistics, and database status."""

    def __init__(self, db_mgr: DatabaseManager):
        self.db_mgr = db_mgr

    def get_uptime_seconds(self) -> float:
        """Return elapsed uptime in seconds since service startup."""
        return round(time.time() - _START_TIME, 2)

    def get_system_summary(self, port: int, localhost_only: bool) -> Dict[str, Any]:
        """Aggregate application health status summary."""
        db_ok = self.db_mgr.check_connection()
        return {
            "status": "running" if db_ok else "degraded",
            "database_connected": db_ok,
            "uptime_seconds": self.get_uptime_seconds(),
            "port": port,
            "localhost_only": localhost_only,
        }
