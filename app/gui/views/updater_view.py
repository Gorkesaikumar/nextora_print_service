"""Updates View for Nextora Print Engine Desktop Application."""

from typing import Dict, Any

from app.gui.api_client import NextoraApiClient


class UpdaterView:
    """Manages data retrieval for the Auto Updates UI section."""

    def __init__(self, api_client: NextoraApiClient):
        self.api_client = api_client
        self.update_status: Dict[str, Any] = {}

    def refresh_data(self) -> Dict[str, Any]:
        """Fetch latest updater status from API."""
        try:
            self.update_status = self.api_client.get_update_status()
        except Exception:
            self.update_status = {"error": "Failed to load update status"}
            
        return {
            "section": "Updates",
            "status": self.update_status,
        }

    def check_for_updates(self) -> Dict[str, Any]:
        """Trigger update check."""
        return self.api_client.check_for_updates()

    def download_update(self) -> Dict[str, Any]:
        """Trigger update download."""
        return self.api_client.download_update()

    def install_update(self) -> Dict[str, Any]:
        """Trigger update installation."""
        return self.api_client.install_update()

    def rollback_update(self) -> Dict[str, Any]:
        """Trigger rollback to previous backup."""
        return self.api_client.rollback_update()
