"""Printer connection service for communicating with hardware printers across multiple connection types."""

import logging
import time
from dataclasses import dataclass
from typing import Optional
from app.adapters.factory import PrinterAdapterFactory
from app.models.entities import PrinterProfileModel

logger = logging.getLogger("nextora_print_service.services.connection")


@dataclass
class PrinterConnectionResult:
    """Result of an attempted communication with a printer."""

    success: bool
    printer_name: str
    duration_ms: int = 0
    error_message: Optional[str] = None


class PrinterConnectionService:
    """Manages opening, validating, writing data, and closing hardware printer connections."""

    def __init__(self, profile_service=None):
        self.profile_service = profile_service

    def send_bytes(
        self,
        printer_name: str,
        data: bytes,
        profile: Optional[PrinterProfileModel] = None,
    ) -> PrinterConnectionResult:
        """Open communication with printer, send ESC/POS byte stream, and monitor status.

        Never crashes; captures all hardware exceptions into structured results.
        """
        start_time = time.perf_counter()
        if not printer_name:
            return PrinterConnectionResult(
                success=False,
                printer_name="Unknown",
                error_message="Invalid Printer: printer name cannot be empty",
            )

        try:
            # 1. Resolve profile or construct virtual profile
            if not profile and self.profile_service:
                profile = self.profile_service.get_profile(printer_name)

            if not profile:
                profile = PrinterProfileModel(
                    name=printer_name,
                    display_name=printer_name,
                    printer_type="windows_raw",
                    port_or_path=printer_name,
                )

            # 2. Instantiate hardware adapter
            adapter = PrinterAdapterFactory.create_adapter(profile)

            # 3. Validate and send bytes
            try:
                adapter.open()
                success = adapter.print_raw(data)
            finally:
                try:
                    adapter.close()
                except Exception:
                    pass

            duration_ms = int((time.perf_counter() - start_time) * 1000)


            if success:
                logger.info(
                    "Successfully sent %d bytes to printer '%s' in %dms",
                    len(data),
                    printer_name,
                    duration_ms,
                )
                return PrinterConnectionResult(
                    success=True,
                    printer_name=printer_name,
                    duration_ms=duration_ms,
                )

            return PrinterConnectionResult(
                success=False,
                printer_name=printer_name,
                duration_ms=duration_ms,
                error_message="Printer Offline or Driver Missing",
            )

        except PermissionError as exc:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.error("Access Denied when opening printer '%s': %s", printer_name, exc)
            return PrinterConnectionResult(
                success=False,
                printer_name=printer_name,
                duration_ms=duration_ms,
                error_message=f"Access Denied: {exc}",
            )
        except TimeoutError as exc:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.error("Timeout connecting to printer '%s': %s", printer_name, exc)
            return PrinterConnectionResult(
                success=False,
                printer_name=printer_name,
                duration_ms=duration_ms,
                error_message="Timeout communicating with printer",
            )
        except Exception as exc:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            err_str = str(exc)
            # Classify error strings for cleaner reporting
            if "offline" in err_str.lower():
                msg = "Printer Offline"
            elif "busy" in err_str.lower():
                msg = "Printer Busy"
            elif "paper" in err_str.lower():
                msg = "Paper Out"
            elif "bluetooth" in err_str.lower():
                msg = "Bluetooth Lost"
            elif "usb" in err_str.lower():
                msg = "USB Removed"
            elif "driver" in err_str.lower() or "not found" in err_str.lower():
                msg = "Driver Missing or Invalid Printer"
            else:
                msg = f"Printer Communication Error: {err_str}"

            logger.error("Error communicating with printer '%s': %s", printer_name, msg)
            return PrinterConnectionResult(
                success=False,
                printer_name=printer_name,
                duration_ms=duration_ms,
                error_message=msg,
            )
