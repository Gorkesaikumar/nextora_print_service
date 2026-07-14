"""Restaurant Print Routing Engine central decision maker."""

from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional
import uuid

from app.routing.destination_manager import DestinationManager
from app.routing.printer_selector import PrinterSelector
from app.routing.rule_evaluator import RuleEvaluator

logger = logging.getLogger("nextora_print_service.routing.engine")


@dataclass
class RoutedPrintJob:
    """Represents a generated print job targeted at a specific production station printer."""

    job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    station_name: str = "KITCHEN"
    target_printer: str = ""
    failover_status: str = "PRIMARY"
    ticket_type: str = "KOT"
    priority: int = 10
    payload: Dict[str, Any] = field(default_factory=dict)
    items: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "station_name": self.station_name,
            "target_printer": self.target_printer,
            "failover_status": self.failover_status,
            "ticket_type": self.ticket_type,
            "priority": self.priority,
            "items_count": len(self.items),
            "payload": self.payload,
        }


class PrintRoutingEngine:
    """Central decision maker categorizing and routing restaurant orders to station printers."""

    def __init__(
        self,
        destination_manager: Optional[DestinationManager] = None,
        printer_selector: Optional[PrinterSelector] = None,
        rule_evaluator: Optional[RuleEvaluator] = None,
    ):
        self.destinations = destination_manager or DestinationManager()
        self.selector = printer_selector or PrinterSelector()
        self.evaluator = rule_evaluator or RuleEvaluator()

    def route_order(
        self,
        order_data: Dict[str, Any],
        include_customer_bill: bool = True,
    ) -> List[RoutedPrintJob]:
        """Categorize and split order items into station-specific print jobs."""
        logger.info("Routing restaurant order: order_no=%s", order_data.get("order_number", order_data.get("id")))

        # Group items by target station
        station_items: Dict[str, List[Dict[str, Any]]] = {}
        for item in order_data.get("items", []):
            station_name = self.evaluator.evaluate_item(item, order_context=order_data)
            if station_name not in station_items:
                station_items[station_name] = []
            station_items[station_name].append(item)

        routed_jobs: List[RoutedPrintJob] = []

        # Generate ticket for each production station (Merging items of same station)
        for station_name, items in station_items.items():
            station = self.destinations.get_station(station_name)
            if not station:
                logger.warning("Unknown production station '%s', using default KITCHEN", station_name)
                station = self.destinations.get_station("KITCHEN")

            target_printer, failover = self.selector.select_printer(station)

            # Determine priority
            priority = 10 if station.name in ("KITCHEN", "BAR") else 7

            ticket_payload = {
                "ticket_type": station.ticket_type,
                "station_name": station.name,
                "token_number": order_data.get("token_number", "T-01"),
                "order_number": order_data.get("order_number", order_data.get("id", "ORD-1001")),
                "table_number": order_data.get("table_number", "Table 1"),
                "waiter": order_data.get("waiter", "Waiter 1"),
                "order_time": order_data.get("order_time", "12:00:00"),
                "special_instructions": order_data.get("special_instructions", ""),
                "customer_notes": order_data.get("customer_notes", ""),
                "items": items,
            }

            job = RoutedPrintJob(
                station_name=station.name,
                target_printer=target_printer,
                failover_status=failover,
                ticket_type=station.ticket_type,
                priority=priority,
                payload=ticket_payload,
                items=items,
            )
            logger.info(
                "Route Selected -> Station: %s | Printer: %s (%s) | Items: %d",
                station.name,
                target_printer,
                failover,
                len(items),
            )
            routed_jobs.append(job)

        # Optionally generate Customer Receipt Job for billing
        if include_customer_bill:
            bill_station = self.destinations.get_station("BILLING")
            target_printer, failover = self.selector.select_printer(bill_station)
            bill_job = RoutedPrintJob(
                station_name="BILLING",
                target_printer=target_printer,
                failover_status=failover,
                ticket_type="RECEIPT",
                priority=5,
                payload=order_data,
                items=order_data.get("items", []),
            )
            routed_jobs.append(bill_job)

        # Sort jobs by descending priority
        routed_jobs.sort(key=lambda j: j.priority, reverse=True)
        return routed_jobs
