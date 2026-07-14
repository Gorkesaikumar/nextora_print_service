"""Settings View for Nextora Print Engine Desktop Application."""

from typing import Any, Dict
from app.gui.api_client import NextoraApiClient


class SettingsView:
    """Settings UI logic for managing application configuration and printer defaults."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.app_settings: Dict[str, Any] = {
            "auto_start": True,
            "start_minimized": True,
            "theme": "Dark",
            "language": "en",
            "logging_level": "INFO",
        }
        self.printer_settings: Dict[str, Any] = {
            "default_printer": "",
            "receipt_width_mm": 80,
            "auto_print": True,
            "copies": 1,
        }

    def refresh_data(self) -> Dict[str, Any]:
        """Fetch current printer and application settings via API."""
        ps = self.api_client.get_settings()
        if isinstance(ps, dict):
            self.printer_settings.update(
                {
                    "default_printer": ps.get("default_printer", ""),
                    "receipt_width_mm": ps.get("receipt_width_mm", 80),
                    "auto_print": ps.get("auto_cut_supported", True),
                    "copies": 1,
                }
            )
        return {"app": self.app_settings, "printer": self.printer_settings}

    def save_app_settings(self, settings: Dict[str, Any]) -> Dict[str, Any]:
        """Update local desktop application settings."""
        self.app_settings.update(settings)
        return {"success": True, "app_settings": self.app_settings}

    def save_printer_settings(self, settings: Dict[str, Any]) -> Dict[str, Any]:
        """Persist printer settings to backend via API."""
        self.printer_settings.update(settings)
        payload = {
            "default_printer": self.printer_settings.get("default_printer", ""),
            "receipt_width_mm": int(self.printer_settings.get("receipt_width_mm", 80)),
        }
        res = self.api_client.save_settings(payload)
        return res
