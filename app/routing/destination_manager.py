"""Production station destination manager for Restaurant Print Routing Engine."""

from dataclasses import dataclass
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger("nextora_print_service.routing.destinations")


@dataclass
class ProductionStation:
    """Represents a restaurant production station or destination."""

    station_id: str
    name: str
    display_name: str
    ticket_type: str = "KOT"
    primary_printer: str = ""
    secondary_printer: str = ""
    emergency_printer: str = ""
    is_active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "station_id": self.station_id,
            "name": self.name,
            "display_name": self.display_name,
            "ticket_type": self.ticket_type,
            "primary_printer": self.primary_printer,
            "secondary_printer": self.secondary_printer,
            "emergency_printer": self.emergency_printer,
            "is_active": self.is_active,
        }


class DestinationManager:
    """Manages production stations and their assigned primary/secondary/emergency printers."""

    def __init__(self):
        self._stations: Dict[str, ProductionStation] = {}
        self._init_defaults()

    def _init_defaults(self):
        defaults = [
            ProductionStation("KITCHEN", "KITCHEN", "Kitchen Display & Hot Kitchen", "KOT", "POS_Kitchen", "POS_Kitchen_Backup"),
            ProductionStation("BAR", "BAR", "Main Bar & Beverage Station", "BAR_TICKET", "POS_Bar", "POS_Bar_Backup"),
            ProductionStation("BAKERY", "BAKERY", "Bakery & Pastry Station", "BAKERY_TICKET", "POS_Bakery", "POS_Kitchen"),
            ProductionStation("DESSERT", "DESSERT", "Desserts & Ice Cream", "DESSERT_TICKET", "POS_Dessert", "POS_Kitchen"),
            ProductionStation("BILLING", "BILLING", "Customer Billing Counter", "RECEIPT", "POS_Receipt", "POS_Default"),
        ]
        for st in defaults:
            self._stations[st.name.upper()] = st

    def register_station(self, station: ProductionStation) -> ProductionStation:
        """Register or update a production station."""
        key = station.name.upper()
        self._stations[key] = station
        logger.info("Registered production station: %s -> primary=%s", station.name, station.primary_printer)
        return station

    def get_station(self, name: str) -> Optional[ProductionStation]:
        """Retrieve production station by canonical name."""
        return self._stations.get(name.upper())

    def list_stations(self, active_only: bool = True) -> List[ProductionStation]:
        """List all configured production stations."""
        stations = list(self._stations.values())
        if active_only:
            stations = [s for s in stations if s.is_active]
        return stations

    def delete_station(self, name: str) -> bool:
        """Remove a production station."""
        key = name.upper()
        if key in self._stations:
            del self._stations[key]
            return True
        return False
