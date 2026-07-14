"""Service for validating printer communication readiness and detecting hardware capabilities."""

import json
import logging
from typing import Any, Dict, List, Optional
from app.database.repositories import LogRepository, PrinterProfileRepository
from app.models.entities import ApplicationLogModel, DiscoveredPrinterModel
from app.schemas.printers import PrinterCapabilitiesResponse, PrinterValidationResponse
from app.services.discovery_service import PrinterDiscoveryService
from app.services.printer_settings_service import PrinterSettingsService

logger = logging.getLogger("nextora_print_service.services.validation")


class PrinterValidationService:
    """Validates printer readiness, diagnostics, and hardware capability profiles."""

    def __init__(
        self,
        discovery_service: Optional[PrinterDiscoveryService] = None,
        settings_service: Optional[PrinterSettingsService] = None,
        printer_repo: Optional[PrinterProfileRepository] = None,
        log_repo: Optional[LogRepository] = None,
    ):
        self.discovery_service = discovery_service
        self.settings_service = settings_service
        self.printer_repo = printer_repo
        self.log_repo = log_repo

    def _resolve_printer_name(self, target_name: Optional[str] = None) -> str:
        if target_name and target_name.strip():
            return target_name.strip()

        if self.settings_service:
            def_info = self.settings_service.get_default_printer()
            if def_info.get("default_printer"):
                return str(def_info["default_printer"])

        if self.discovery_service:
            def_disc = self.discovery_service.get_default_printer()
            if def_disc:
                return def_disc.printer_name

        return ""

    def get_capabilities(
        self, printer_name: Optional[str] = None
    ) -> PrinterCapabilitiesResponse:
        """Detect and store hardware capabilities for the specified printer."""
        target = self._resolve_printer_name(printer_name)
        if not target:
            return PrinterCapabilitiesResponse()

        disc_model: Optional[DiscoveredPrinterModel] = None
        if self.discovery_service:
            disc_model = self.discovery_service.get_printer(target)

        # Defaults
        supports_escpos = True
        supports_auto_cut = True
        supports_cash_drawer = True
        paper_width_mm = 80
        driver_version = ""
        connection_type = "Unknown"

        if disc_model:
            connection_type = disc_model.connection_type
            driver_version = disc_model.driver_name

        # Check settings
        if self.settings_service:
            settings = self.settings_service.get_settings()
            paper_width_mm = settings.receipt_width_mm
            supports_auto_cut = settings.auto_cut_supported
            supports_cash_drawer = settings.cash_drawer_supported

        # Check profile overrides
        if self.printer_repo:
            profile = self.printer_repo.get_by_name(target)
            if profile:
                if profile.paper_width_mm in (58, 80):
                    paper_width_mm = profile.paper_width_mm
                # Store discovered capabilities back into profile metadata
                try:
                    meta = json.loads(profile.metadata_json or "{}")
                except Exception:
                    meta = {}
                meta["capabilities"] = {
                    "supports_escpos": supports_escpos,
                    "supports_auto_cut": supports_auto_cut,
                    "supports_cash_drawer": supports_cash_drawer,
                    "paper_width_mm": paper_width_mm,
                    "driver_version": driver_version,
                    "connection_type": connection_type,
                }
                profile.metadata_json = json.dumps(meta)
                self.printer_repo.save(profile)

        return PrinterCapabilitiesResponse(
            printer_name=target,
            supports_escpos=supports_escpos,
            supports_auto_cut=supports_auto_cut,
            supports_cash_drawer=supports_cash_drawer,
            paper_width_mm=paper_width_mm,
            driver_version=driver_version,
            connection_type=connection_type,
        )

    def validate_printer(
        self, printer_name: Optional[str] = None
    ) -> PrinterValidationResponse:
        """Validate printer communication readiness and diagnostic state."""
        target = self._resolve_printer_name(printer_name)
        errors: List[str] = []

        if not target:
            msg = "No printer specified and no default printer configured"
            errors.append(msg)
            self._log_validation_failed(target or "Unknown", errors)
            return PrinterValidationResponse(
                printer_name="",
                printer_exists=False,
                is_online=False,
                driver_installed=False,
                port_available=False,
                paper_available=True,
                ready_to_print=False,
                status="Printer Not Found",
                errors=errors,
            )

        # Inspect discovered printer
        disc_model: Optional[DiscoveredPrinterModel] = None
        if self.discovery_service:
            disc_model = self.discovery_service.get_printer(target)
            # If not in DB, try a quick scan
            if not disc_model:
                self.discovery_service.scan_printers()
                disc_model = self.discovery_service.get_printer(target)

        # Also check profiles
        profile = None
        if self.printer_repo:
            profile = self.printer_repo.get_by_name(target)

        if not disc_model and not profile:
            errors.append(f"Printer '{target}' does not exist on host system")
            self._log_validation_failed(target, errors)
            return PrinterValidationResponse(
                printer_name=target,
                printer_exists=False,
                is_online=False,
                driver_installed=False,
                port_available=False,
                paper_available=True,
                ready_to_print=False,
                status="Printer Not Found",
                errors=errors,
            )

        printer_exists = True
        is_online = True
        driver_installed = True
        port_available = True
        paper_available = True
        status = "Ready"

        if disc_model:
            is_online = disc_model.is_online
            driver_installed = bool(disc_model.driver_name.strip())
            port_available = bool(disc_model.port_name.strip())

            # Check specific status flags / error attributes
            status_lower = (disc_model.status or "").lower()
            if "offline" in status_lower or not is_online:
                is_online = False
                status = "Printer Offline"
                errors.append("Printer is offline or unreachable")
            elif "busy" in status_lower:
                status = "Printer Busy"
                errors.append("Printer is busy")
            elif "access denied" in status_lower:
                status = "Access Denied"
                errors.append("Access denied to printer queue")
            elif "paper out" in status_lower:
                paper_available = False
                status = "Paper Out"
                errors.append("Printer is out of paper")

            if not driver_installed:
                status = "Driver Missing"
                errors.append("Printer driver is not installed or missing")

            if not port_available:
                status = "Connection Lost"
                errors.append("Printer port is unavailable or connection lost")
        elif profile:
            # Profile exists
            is_online = True
            driver_installed = True
            port_available = bool(profile.port_or_path.strip() or profile.name.strip())

        ready_to_print = (
            printer_exists
            and is_online
            and driver_installed
            and port_available
            and paper_available
            and len(errors) == 0
        )

        if not ready_to_print and status == "Ready":
            status = "Validation Failed"

        if not ready_to_print:
            self._log_validation_failed(target, errors)

        capabilities = self.get_capabilities(target).model_dump()

        return PrinterValidationResponse(
            printer_name=target,
            printer_exists=printer_exists,
            is_online=is_online,
            driver_installed=driver_installed,
            port_available=port_available,
            paper_available=paper_available,
            ready_to_print=ready_to_print,
            status=status,
            errors=errors,
            capabilities=capabilities,
        )

    def _log_validation_failed(self, printer_name: str, errors: List[str]) -> None:
        logger.warning("Validation Failed for printer '%s': %s", printer_name, errors)
        if self.log_repo:
            self.log_repo.record_app_log(
                ApplicationLogModel(
                    level="WARNING",
                    logger_name="nextora_print_service.services.validation",
                    message=f"Validation Failed for printer '{printer_name}'",
                    details_json=json.dumps({"printer_name": printer_name, "errors": errors}),
                )
            )
