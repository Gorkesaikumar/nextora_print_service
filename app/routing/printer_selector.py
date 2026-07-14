"""Printer selection and failover engine for Restaurant Print Routing."""

import logging
from typing import Callable, Optional, Tuple

from app.routing.destination_manager import ProductionStation

logger = logging.getLogger("nextora_print_service.routing.printer_selector")


class PrinterSelector:
    """Selects optimal printer for a station with primary -> secondary -> emergency failover."""

    def __init__(self, availability_checker: Optional[Callable[[str], bool]] = None):
        # Optional callback to inspect if a printer name is online/available
        self.availability_checker = availability_checker or (lambda printer_name: True)

    def select_printer(self, station: ProductionStation) -> Tuple[str, str]:
        """Select printer for station.

        Returns:
            Tuple[printer_name, failover_level ('PRIMARY', 'SECONDARY', 'EMERGENCY', 'NONE')]
        """
        primary = station.primary_printer
        if primary and self._is_available(primary):
            return primary, "PRIMARY"

        secondary = station.secondary_printer
        if secondary and self._is_available(secondary):
            logger.warning("Primary printer '%s' for station '%s' offline -> failed over to SECONDARY '%s'", primary, station.name, secondary)
            return secondary, "SECONDARY"

        emergency = station.emergency_printer
        if emergency and self._is_available(emergency):
            logger.warning("Primary & Secondary printers offline for station '%s' -> failed over to EMERGENCY '%s'", station.name, emergency)
            return emergency, "EMERGENCY"

        fallback = primary or secondary or emergency or "POS_Default"
        logger.error("All configured printers offline for station '%s', defaulting to '%s'", station.name, fallback)
        return fallback, "NONE"

    def _is_available(self, printer_name: str) -> bool:
        if not printer_name:
            return False
        try:
            return bool(self.availability_checker(printer_name))
        except Exception as e:
            logger.debug("Error checking availability of printer '%s': %s", printer_name, e)
            return True
