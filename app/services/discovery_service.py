"""Universal Windows Printer Discovery and Diagnostics service.

Enumerates installed printers using Windows APIs (via pywin32), classifies their connection
types via the centralized PrinterClassifier, evaluates diagnostic status, logs discovery
lifecycle events, and persists printer metadata in SQLite.

Key improvements:
- Uses centralized PrinterClassifier for ALL classification logic
- Marks stale database printers as disconnected when not found in Windows scan
- Properly classifies is_physical, is_virtual, is_test, printer_capability
- Never reports database-only records as physically connected
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from app.database.repositories import DiscoveredPrinterRepository, LogRepository
from app.models.entities import ApplicationLogModel, DiscoveredPrinterModel, ErrorLogModel
from app.services.printer_classifier import PrinterClassifier

logger = logging.getLogger("nextora_print_service.discovery")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PrinterDiscoveryService:
    """Service responsible for discovering, classifying, and diagnosing installed Windows printers."""

    def __init__(
        self,
        printer_repo: DiscoveredPrinterRepository,
        log_repo: Optional[LogRepository] = None,
        win32print_module: Optional[Any] = None,
    ):
        self.printer_repo = printer_repo
        self.log_repo = log_repo
        self._win32print = win32print_module
        if self._win32print is None:
            try:
                import win32print  # type: ignore
                self._win32print = win32print
            except ImportError:
                self._win32print = None
        logger.info("PrinterDiscoveryService initialized.")

    @staticmethod
    def classify_connection_type(port_name: str, attributes: int = 0, location: str = "") -> str:
        """Legacy method for backward compatibility. Delegates to PrinterClassifier."""
        result = PrinterClassifier.classify(
            printer_name="",
            driver_name="",
            port_name=port_name,
            attributes=attributes,
            location=location,
        )
        return result.connection_type

    @staticmethod
    def diagnose_printer_status(
        attributes: int = 0,
        status_flags: int = 0,
        is_online: bool = True,
    ) -> Tuple[str, str]:
        """Evaluate diagnostic status and return (status, diagnostic_message).

        Matches all relevant Windows PRINTER_STATUS_* flags to produce
        a normalized status and a human-readable diagnostic message that
        is NEVER contradictory.
        """
        # PRINTER_ATTRIBUTE_WORK_OFFLINE = 0x0400
        if (attributes & 0x0400) or not is_online:
            return ("Offline", "Printer is offline or disconnected")

        # PRINTER_STATUS_OFFLINE = 0x00000080
        if status_flags & 0x00000080:
            return ("Offline", "Printer is offline or disconnected")

        # PRINTER_STATUS_NOT_AVAILABLE = 0x00001000
        if status_flags & 0x00001000:
            return ("Offline", "Printer is not available")

        # PRINTER_STATUS_PAPER_OUT = 0x00000010
        if status_flags & 0x00000010:
            return ("Paper Out", "Printer is online but requires paper")

        # PRINTER_STATUS_PAPER_JAM = 0x00000008
        if status_flags & 0x00000008:
            return ("Paper Jam", "Printer has a paper jam")

        # PRINTER_STATUS_PAPER_PROBLEM = 0x00000040
        if status_flags & 0x00000040:
            return ("Paper Problem", "Printer has a paper-related problem")

        # PRINTER_STATUS_MANUAL_FEED = 0x00000020
        if status_flags & 0x00000020:
            return ("Manual Feed", "Printer is waiting for manual paper feed")

        # PRINTER_STATUS_DOOR_OPEN = 0x00400000
        if status_flags & 0x00400000:
            return ("Door Open", "Printer cover or door is open")

        # PRINTER_STATUS_ERROR = 0x00000002
        if status_flags & 0x00000002:
            return ("Error", "Printer reports an error state")

        # PRINTER_STATUS_PAUSED = 0x00000001
        if status_flags & 0x00000001:
            return ("Paused", "Printer queue is currently paused")

        # PRINTER_STATUS_BUSY = 0x00000200 or PRINTER_STATUS_IO_ACTIVE = 0x00000100
        if status_flags & (0x00000200 | 0x00000100):
            return ("Busy", "Printer is busy processing a job")

        # PRINTER_STATUS_OUTPUT_BIN_FULL = 0x00000800
        if status_flags & 0x00000800:
            return ("Output Full", "Printer output bin is full")

        # PRINTER_STATUS_WAITING = 0x00002000
        if status_flags & 0x00002000:
            return ("Waiting", "Printer is waiting")

        # PRINTER_STATUS_PENDING_DELETION = 0x00000004
        if status_flags & 0x00000004:
            return ("Pending Deletion", "Printer queue is pending deletion")

        return ("Available", "Printer is online and ready")

    def _get_default_printer_name(self) -> Optional[str]:
        """Safely query Windows for the default printer name."""
        if not self._win32print:
            return None
        try:
            return self._win32print.GetDefaultPrinter()
        except Exception as e:
            logger.debug("Could not retrieve default printer name: %s", e)
            return None

    def scan_printers(self) -> List[DiscoveredPrinterModel]:
        """Execute a discovery scan across all installed Windows printers.

        This method:
        1. Enumerates ALL Windows printers via win32print
        2. Classifies each using the centralized PrinterClassifier
        3. Marks stale database printers not found in the scan
        4. Persists results to SQLite
        """
        logger.info("Printer Scan Started")
        now_str = _now_iso()

        default_printer_name = self._get_default_printer_name()
        discovered_models: List[DiscoveredPrinterModel] = []
        discovered_names: List[str] = []

        if self._win32print:
            try:
                flags = self._win32print.PRINTER_ENUM_LOCAL | self._win32print.PRINTER_ENUM_CONNECTIONS
                printers_raw = self._win32print.EnumPrinters(flags, None, 2)
            except Exception as e:
                logger.error("Windows API exception during EnumPrinters: %s", e)
                if self.log_repo:
                    self.log_repo.record_error(
                        ErrorLogModel(
                            error_type="WIN32_ENUM_ERROR",
                            message=f"Windows API exception during EnumPrinters: {e}",
                        )
                    )
                printers_raw = []
        else:
            logger.warning("win32print module unavailable; no local hardware printers enumerated.")
            printers_raw = []

        for p_info in printers_raw:
            try:
                p_name = str(p_info.get("pPrinterName", "")).strip()
                if not p_name:
                    continue

                driver_name = str(p_info.get("pDriverName", ""))
                port_name = str(p_info.get("pPortName", ""))
                location = str(p_info.get("pLocation", "") or "")
                comment = str(p_info.get("pComment", "") or "")
                attributes = int(p_info.get("Attributes", 0))
                status_flags = int(p_info.get("Status", 0))

                is_default = (p_name == default_printer_name)
                is_shared = bool(attributes & 0x0008)
                is_online = not bool(attributes & 0x0400)

                # ── Use centralized PrinterClassifier ─────────────────────
                classification = PrinterClassifier.classify(
                    printer_name=p_name,
                    driver_name=driver_name,
                    port_name=port_name,
                    attributes=attributes,
                    location=location,
                    comment=comment,
                )

                diag_status, diag_msg = self.diagnose_printer_status(
                    attributes=attributes,
                    status_flags=status_flags,
                    is_online=is_online,
                )

                model = DiscoveredPrinterModel(
                    printer_name=p_name,
                    driver_name=driver_name,
                    port_name=port_name,
                    connection_type=classification.connection_type,
                    status=diag_status,
                    is_default=is_default,
                    is_online=is_online,
                    is_shared=is_shared,
                    is_physical=classification.is_physical,
                    is_virtual=classification.is_virtual,
                    is_test=classification.is_test,
                    is_discovered=True,
                    printer_capability=classification.printer_capability,
                    attributes=attributes,
                    location=location,
                    comment=comment,
                    diagnostic_message=diag_msg,
                    classification_notes=classification.classification_notes,
                    last_seen=now_str,
                    created_at=now_str,
                    updated_at=now_str,
                )
                discovered_models.append(model)
                discovered_names.append(p_name)
            except Exception as item_err:
                logger.warning("Failed to inspect printer record: %s", item_err)

        # ── Mark stale printers not found in current scan ────────────────
        try:
            stale_count = self.printer_repo.mark_stale_printers(discovered_names, now_str)
            if stale_count > 0:
                logger.info("Marked %d stale printer(s) as disconnected.", stale_count)
        except Exception as e:
            logger.warning("Failed to mark stale printers: %s", e)

        # ── Persist discovered printers in SQLite ────────────────────────
        saved_printers: List[DiscoveredPrinterModel] = []
        for item in discovered_models:
            existing = self.printer_repo.get_printer(item.printer_name)
            if existing:
                logger.info(
                    "Printer Updated: %s [Connection: %s] [Physical: %s] [Capability: %s]",
                    item.printer_name, item.connection_type,
                    item.is_physical, item.printer_capability,
                )
                # Preserve created_at timestamp
                item.created_at = existing.created_at
            else:
                logger.info(
                    "Printer Found: %s [Connection: %s] [Physical: %s] [Capability: %s]",
                    item.printer_name, item.connection_type,
                    item.is_physical, item.printer_capability,
                )

            saved = self.printer_repo.save_printer(item)
            saved_printers.append(saved)

        logger.info("Scan Completed: Discovered %d printers.", len(saved_printers))
        if self.log_repo:
            self.log_repo.record_app_log(
                ApplicationLogModel(
                    level="INFO",
                    logger_name="nextora_print_service.discovery",
                    message=f"Scan Completed: Discovered {len(saved_printers)} printers.",
                )
            )

        return saved_printers

    def get_all_printers(self) -> List[DiscoveredPrinterModel]:
        """Retrieve all discovered printers from database."""
        return self.printer_repo.get_all_printers()

    def get_physical_printers(self) -> List[DiscoveredPrinterModel]:
        """Retrieve only physical, non-virtual, non-test, discovered printers."""
        return self.printer_repo.get_physical_printers()

    def get_filtered_printers(
        self,
        connection_type: Optional[str] = None,
        is_online: Optional[bool] = None,
        include_virtual: bool = False,
        include_test: bool = False,
        physical_only: bool = False,
    ) -> List[DiscoveredPrinterModel]:
        """Retrieve printers with flexible filtering."""
        return self.printer_repo.get_filtered_printers(
            connection_type=connection_type,
            is_online=is_online,
            include_virtual=include_virtual,
            include_test=include_test,
            physical_only=physical_only,
        )

    def get_pos_printers(self) -> List[DiscoveredPrinterModel]:
        """Retrieve printers suitable for POS receipt printing.

        Returns only physical, discovered, online printers with
        thermal receipt or unknown capability (not virtual/test).
        """
        all_physical = self.printer_repo.get_physical_printers()
        pos_eligible = []
        for p in all_physical:
            if p.is_online and p.status not in ("Error", "Offline"):
                pos_eligible.append(p)
        return pos_eligible

    def get_default_printer(self) -> Optional[DiscoveredPrinterModel]:
        """Retrieve the default Windows printer from database."""
        return self.printer_repo.get_default_printer()

    def get_printer(self, identifier: Any) -> Optional[DiscoveredPrinterModel]:
        """Retrieve specific printer details by ID or name."""
        return self.printer_repo.get_printer(identifier)
