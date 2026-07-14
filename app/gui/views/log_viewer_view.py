"""Log Viewer View for Nextora Print Engine Desktop Application."""

from typing import Any, Dict, List, Optional
from app.gui.api_client import NextoraApiClient


class LogViewerView:
    """Log Viewer UI logic supporting searching, level filtering, and clearing logs."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.logs: List[Dict[str, Any]] = []

    def refresh_data(self, level: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
        """Fetch application and printer log entries via API."""
        self.logs = self.api_client.get_logs(limit=limit, level=level)
        return self.logs

    def filter_logs(self, query: str = "", level_filter: str = "") -> List[Dict[str, Any]]:
        """Filter log records by text search or log severity level."""
        results = []
        for log in self.logs:
            lvl = str(log.get("level", "")).upper()
            if level_filter and level_filter.upper() != lvl:
                continue
            if query:
                q = query.lower()
                msg = str(log.get("message", "")).lower()
                logger_name = str(log.get("logger_name", "")).lower()
                if q not in msg and q not in logger_name:
                    continue
            results.append(log)
        return results

    def clear_logs(self) -> Dict[str, Any]:
        """Clear all stored logs via API."""
        res = self.api_client.clear_logs()
        self.logs = []
        return res
