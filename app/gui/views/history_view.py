"""Print History View for Nextora Print Engine Desktop Application."""

import csv
import io
from typing import Any, Dict, List
from app.gui.api_client import NextoraApiClient


class HistoryView:
    """Print History UI logic with searching, filtering, and CSV export."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.history: List[Dict[str, Any]] = []

    def refresh_data(self, limit: int = 200) -> List[Dict[str, Any]]:
        """Fetch historical print records via API."""
        self.history = self.api_client.get_print_history(limit=limit)
        return self.history

    def filter_history(self, query: str = "", printer_filter: str = "", status_filter: str = "") -> List[Dict[str, Any]]:
        """Filter current history items by query, printer, or status."""
        results = []
        for item in self.history:
            if printer_filter and printer_filter.lower() not in str(item.get("printer", "")).lower():
                continue
            if status_filter and status_filter.upper() != str(item.get("status", "")).upper():
                continue
            if query:
                q = query.lower()
                fields = [
                    str(item.get("job_id", "")),
                    str(item.get("printer", "")),
                    str(item.get("receipt_type", "")),
                    str(item.get("status", "")),
                ]
                if not any(q in f.lower() for f in fields):
                    continue
            results.append(item)
        return results

    def export_csv(self, records: List[Dict[str, Any]]) -> str:
        """Export print history records to a CSV string."""
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["Date", "Printer", "Receipt Type", "Duration (ms)", "Status", "Copies"])
        for r in records:
            writer.writerow(
                [
                    r.get("created_at", ""),
                    r.get("printer", ""),
                    r.get("receipt_type", ""),
                    r.get("duration_ms", 0),
                    r.get("status", ""),
                    r.get("copies", 1),
                ]
            )
        return out.getvalue()
