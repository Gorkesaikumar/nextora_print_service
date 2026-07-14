"""Service for managing application printer settings and default printer selection."""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from app.database.repositories import (
    DiscoveredPrinterRepository,
    LogRepository,
    PrinterProfileRepository,
    SettingsRepository,
)
from app.models.entities import ApplicationLogModel
from app.schemas.printers import PrinterSettingsModel

logger = logging.getLogger("nextora_print_service.services.settings")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PrinterSettingsService:
    """Manages global printer configuration settings and default printer selection."""

    SETTING_KEY = "printer_settings"

    def __init__(
        self,
        settings_repo: SettingsRepository,
        printer_repo: Optional[PrinterProfileRepository] = None,
        disc_repo: Optional[DiscoveredPrinterRepository] = None,
        log_repo: Optional[LogRepository] = None,
        win32print_module: Optional[Any] = None,
    ):
        self.settings_repo = settings_repo
        self.printer_repo = printer_repo
        self.disc_repo = disc_repo
        self.log_repo = log_repo
        self._win32print = win32print_module
        if self._win32print is None:
            try:
                import win32print  # type: ignore
                self._win32print = win32print
            except ImportError:
                self._win32print = None

    def get_settings(self) -> PrinterSettingsModel:
        """Load current printer settings from database storage."""
        # Try loading composite JSON object first
        data = self.settings_repo.get_value(self.SETTING_KEY)
        if isinstance(data, str) and data:
            import json
            try:
                parsed = json.loads(data)
                if isinstance(parsed, dict):
                    return PrinterSettingsModel(**parsed)
            except Exception:
                pass

        # Or load individual keys or defaults
        default_printer = self.settings_repo.get_value("default_printer", "")
        receipt_width = int(self.settings_repo.get_value("receipt_width_mm", 80))
        paper_type = str(self.settings_repo.get_value("paper_type", "thermal"))
        character_encoding = str(self.settings_repo.get_value("character_encoding", "utf-8"))
        auto_cut = str(self.settings_repo.get_value("auto_cut_supported", "True")).lower() in ("true", "1")
        cash_drawer = str(self.settings_repo.get_value("cash_drawer_supported", "True")).lower() in ("true", "1")
        logo_enabled = str(self.settings_repo.get_value("logo_enabled", "False")).lower() in ("true", "1")
        copies = int(self.settings_repo.get_value("copies", 1))

        return PrinterSettingsModel(
            default_printer=default_printer,
            receipt_width_mm=receipt_width,
            paper_type=paper_type,
            character_encoding=character_encoding,
            auto_cut_supported=auto_cut,
            cash_drawer_supported=cash_drawer,
            logo_enabled=logo_enabled,
            copies=copies,
        )

    def save_settings(self, updates: Dict[str, Any]) -> PrinterSettingsModel:
        """Update printer settings and persist to database."""
        current = self.get_settings()
        current_dict = current.model_dump()
        old_default = current_dict.get("default_printer", "")

        for k, v in updates.items():
            if k in current_dict and k != "updated_at":
                current_dict[k] = v

        current_dict["updated_at"] = _now_iso()
        model = PrinterSettingsModel(**current_dict)

        # Persist composite settings JSON
        self.settings_repo.set_value(
            self.SETTING_KEY,
            model.model_dump(),
            description="Global Printer Settings",
        )
        # Persist individual settings keys for quick access
        self.settings_repo.set_value("default_printer", model.default_printer)
        self.settings_repo.set_value("receipt_width_mm", str(model.receipt_width_mm))
        self.settings_repo.set_value("paper_type", model.paper_type)
        self.settings_repo.set_value("character_encoding", model.character_encoding)
        self.settings_repo.set_value("auto_cut_supported", str(model.auto_cut_supported))
        self.settings_repo.set_value("cash_drawer_supported", str(model.cash_drawer_supported))
        self.settings_repo.set_value("logo_enabled", str(model.logo_enabled))
        self.settings_repo.set_value("copies", str(model.copies))

        # Check if default printer changed
        if model.default_printer and model.default_printer != old_default:
            self._on_default_printer_changed(model.default_printer)

        return model

    def _on_default_printer_changed(self, printer_name: str) -> None:
        """Handle default printer change logging and Windows / database state sync."""
        logger.info("Printer Changed: Default printer set to '%s'", printer_name)
        if self.log_repo:
            self.log_repo.record_app_log(
                ApplicationLogModel(
                    level="INFO",
                    logger_name="nextora_print_service.services.settings",
                    message=f"Printer Changed: Default printer set to '{printer_name}'",
                    details_json=f'{{"default_printer": "{printer_name}"}}',
                )
            )

        # Update default status in printer profile repository if exists
        if self.printer_repo:
            profile = self.printer_repo.get_by_name(printer_name)
            if profile:
                profile.is_default = True
                self.printer_repo.save(profile)

        # Attempt to set OS default printer if running on Windows
        if self._win32print:
            try:
                self._win32print.SetDefaultPrinter(printer_name)
            except Exception as e:
                logger.debug("Could not set OS default printer '%s': %s", printer_name, e)

    def get_default_printer(self) -> Dict[str, Any]:
        """Retrieve current default printer configuration."""
        settings = self.get_settings()
        default_name = settings.default_printer

        # If no explicit setting, fall back to default profile or discovered printer
        if not default_name and self.printer_repo:
            def_profile = self.printer_repo.get_default()
            if def_profile:
                default_name = def_profile.name

        if not default_name and self.disc_repo:
            def_disc = self.disc_repo.get_default_printer()
            if def_disc:
                default_name = def_disc.printer_name

        return {
            "default_printer": default_name,
            "is_configured": bool(default_name),
            "updated_at": settings.updated_at,
        }

    def set_default_printer(self, printer_name: str) -> Dict[str, Any]:
        """Set the active default printer queue."""
        self.save_settings({"default_printer": printer_name})
        return self.get_default_printer()
