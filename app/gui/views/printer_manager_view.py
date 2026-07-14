"""Printer Manager View for Nextora Print Engine Desktop Application."""

from typing import Any, Dict, List
from app.gui.api_client import NextoraApiClient


class PrinterManagerView:
    """Printer Manager UI logic and data binding."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.printers: List[Dict[str, Any]] = []
        self.default_printer: str = ""

    def refresh_data(self) -> List[Dict[str, Any]]:
        """Fetch discovered and configured printers via API."""
        self.printers = self.api_client.get_printers()
        self.default_printer = self.api_client.get_default_printer()
        return self.printers

    def refresh_printers(self) -> Dict[str, Any]:
        """Trigger hardware rescan via POST /printers/scan."""
        res = self.api_client.scan_printers()
        self.refresh_data()
        return res

    def change_default_printer(self, printer_name: str) -> Dict[str, Any]:
        """Update default printer via API."""
        res = self.api_client.set_default_printer(printer_name)
        self.default_printer = printer_name
        return res

    def test_printer(self, printer_name: str) -> Dict[str, Any]:
        """Trigger test print on printer via API."""
        return self.api_client.test_printer(printer_name)

    def view_capabilities(self, printer_name: str) -> Dict[str, Any]:
        """Query capabilities for printer via API."""
        return self.api_client.get_printer_capabilities(printer_name)
