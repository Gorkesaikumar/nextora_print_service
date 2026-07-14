"""System Monitor service tracking printer state changes and lifecycle diffs."""

import logging
from typing import Any, Dict, List, Set
from app.models.entities import DiscoveredPrinterModel
from app.services.discovery_service import PrinterDiscoveryService

logger = logging.getLogger("nextora_print_service.monitor")


class PrinterMonitorService:
    """Monitors installed Windows printers, detecting newly connected and disconnected printers."""

    def __init__(self, discovery_service: PrinterDiscoveryService):
        self.discovery_service = discovery_service
        self._known_printer_names: Set[str] = set()

    def refresh_printers(self) -> Dict[str, Any]:
        """Trigger a discovery rescan, detect connected/disconnected diffs, and log lifecycle events."""
        current_list: List[DiscoveredPrinterModel] = self.discovery_service.scan_printers()
        current_names: Set[str] = {p.printer_name for p in current_list}

        new_printers = current_names - self._known_printer_names
        removed_printers = self._known_printer_names - current_names

        for p_name in new_printers:
            logger.info("Printer Found (Newly connected): %s", p_name)

        for p_name in removed_printers:
            logger.info("Printer Removed (Disconnected or uninstalled): %s", p_name)

        self._known_printer_names = current_names

        return {
            "scanned_count": len(current_list),
            "printers": current_list,
            "new_printers": sorted(list(new_printers)),
            "removed_printers": sorted(list(removed_printers)),
        }
