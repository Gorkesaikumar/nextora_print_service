"""Service for managing multiple hardware printer profiles and default selection."""

import logging
from typing import List, Optional
from app.database.repositories import LogRepository, PrinterProfileRepository
from app.models.entities import ApplicationLogModel, PrinterProfileModel
from app.services.printer_settings_service import PrinterSettingsService

logger = logging.getLogger("nextora_print_service.services.profiles")


class PrinterProfileService:
    """Manages printer hardware profile definitions (Receipt, Kitchen, Bar, Label, etc.)."""

    def __init__(
        self,
        printer_repo: PrinterProfileRepository,
        settings_service: Optional[PrinterSettingsService] = None,
        log_repo: Optional[LogRepository] = None,
    ):
        self.printer_repo = printer_repo
        self.settings_service = settings_service
        self.log_repo = log_repo

    def list_profiles(self) -> List[PrinterProfileModel]:
        """Return all configured printer hardware profiles ordered by name."""
        return self.printer_repo.list_all()

    def get_profile(self, name: str) -> Optional[PrinterProfileModel]:
        """Retrieve a specific printer profile by unique name."""
        return self.printer_repo.get_by_name(name)

    def get_default_profile(self) -> Optional[PrinterProfileModel]:
        """Retrieve the currently designated default printer profile."""
        return self.printer_repo.get_default()

    def save_profile(self, profile: PrinterProfileModel) -> PrinterProfileModel:
        """Create or update a printer hardware profile. Syncs default printer selection if is_default=True."""
        old_default = self.get_default_profile()
        old_name = old_default.name if old_default else ""

        self.printer_repo.save(profile)
        saved = self.printer_repo.get_by_name(profile.name) or profile

        if saved.is_default and saved.name != old_name:
            logger.info("Printer Changed: Default profile set to '%s'", saved.name)
            if self.log_repo:
                self.log_repo.record_app_log(
                    ApplicationLogModel(
                        level="INFO",
                        logger_name="nextora_print_service.services.profiles",
                        message=f"Printer Changed: Default profile set to '{saved.name}'",
                        details_json=f'{{"default_profile": "{saved.name}"}}',
                    )
                )
            if self.settings_service:
                self.settings_service.save_settings({"default_printer": saved.name})

        return saved

    def delete_profile(self, name: str) -> bool:
        """Delete a printer profile by name."""
        return self.printer_repo.delete(name)
