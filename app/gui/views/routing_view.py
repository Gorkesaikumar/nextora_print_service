"""Restaurant Print Routing GUI View for Windows Desktop application."""

import logging
from typing import Any, Dict, List

logger = logging.getLogger("nextora_print_service.gui.routing_view")


class RoutingView:
    """Displays Station Status, Assigned Printer, Backup Printer, and Routing Rules."""

    def __init__(self, api_client: Any):
        self.api_client = api_client
        self.stations: List[Dict[str, Any]] = []
        self.rules: List[Dict[str, Any]] = []
        self.status: Dict[str, Any] = {}

    def refresh_data(self) -> Dict[str, Any]:
        """Fetch latest production stations and routing status from backend REST API."""
        try:
            status_res = self.api_client._get("/routing/status") or {}
            self.status = status_res
            self.stations = status_res.get("stations", [])
            rules_res = self.api_client._get("/routing/rules") or {}
            self.rules = rules_res.get("rules", [])
        except Exception as e:
            logger.debug("Failed to fetch routing status from backend: %s", e)
            self.stations = []
            self.rules = []

        return {
            "section": "Restaurant Routing",
            "stations": self.stations,
            "rules": self.rules,
            "status": self.status,
        }
