"""Comprehensive Unit Tests for Nextora Print Routing Engine (Phase 11)."""

import pytest
from app.routing.destination_manager import DestinationManager, ProductionStation
from app.routing.printer_selector import PrinterSelector
from app.routing.rule_evaluator import RuleEvaluator
from app.routing.routing_rules import RoutingRule, RoutingRuleType
from app.routing.routing_engine import PrintRoutingEngine
from app.gui.views.routing_view import RoutingView


@pytest.fixture
def routing_engine():
    """Create a standalone PrintRoutingEngine with standard restaurant stations."""
    dest_mgr = DestinationManager()
    selector = PrinterSelector()
    evaluator = RuleEvaluator()
    return PrintRoutingEngine(
        destination_manager=dest_mgr,
        printer_selector=selector,
        rule_evaluator=evaluator,
    )


def test_mixed_restaurant_order_splitting(routing_engine):
    """Test that a mixed restaurant order splits items correctly to Kitchen, Bar, Bakery, Dessert, and Billing."""
    order = {
        "order_number": "ORD-MIXED-001",
        "token_number": "T-10",
        "table_number": "Table 5",
        "waiter": "Alex",
        "items": [
            {"name": "Chicken Biryani", "category": "Food", "qty": 2},
            {"name": "Butter Chicken", "category": "Food", "qty": 1},
            {"name": "Espresso Coffee", "category": "Drinks", "qty": 2},
            {"name": "Chocolate Cake", "category": "Bakery", "qty": 1},
            {"name": "Vanilla Ice Cream", "category": "Dessert", "qty": 3},
        ],
    }

    jobs = routing_engine.route_order(order, include_customer_bill=True)
    # Expected stations: KITCHEN (merged 2 food items), BAR (1 drink), BAKERY (1 cake), DESSERT (1 ice cream), BILLING (bill)
    assert len(jobs) == 5

    stations_produced = {j.station_name for j in jobs}
    assert stations_produced == {"KITCHEN", "BAR", "BAKERY", "DESSERT", "BILLING"}

    # Verify merging: Kitchen job should contain both Chicken Biryani and Butter Chicken
    kitchen_job = next(j for j in jobs if j.station_name == "KITCHEN")
    assert len(kitchen_job.items) == 2
    assert kitchen_job.priority == 10
    assert kitchen_job.ticket_type == "KOT"


def test_kitchen_only_order(routing_engine):
    """Test routing an order containing only food items."""
    order = {
        "order_number": "ORD-FOOD-002",
        "items": [
            {"name": "Paneer Tikka", "category": "Food", "qty": 1},
            {"name": "Garlic Naan", "category": "Food", "qty": 3},
        ],
    }
    jobs = routing_engine.route_order(order, include_customer_bill=False)
    assert len(jobs) == 1
    assert jobs[0].station_name == "KITCHEN"
    assert len(jobs[0].items) == 2


def test_bar_only_order(routing_engine):
    """Test routing an order containing only drink items."""
    order = {
        "order_number": "ORD-BAR-003",
        "items": [
            {"name": "Mojito Cocktail", "category": "Cocktail", "qty": 2},
            {"name": "Green Tea", "category": "Tea", "qty": 1},
        ],
    }
    jobs = routing_engine.route_order(order, include_customer_bill=False)
    assert len(jobs) == 1
    assert jobs[0].station_name == "BAR"
    assert len(jobs[0].items) == 2


def test_printer_failover_to_backup_printer():
    """Test automatic failover from offline primary printer to secondary backup printer."""
    # Simulate primary printer offline, backup printer online
    online_printers = {"POS_Kitchen_Backup", "POS_Bar"}

    def check_avail(name: str) -> bool:
        return name in online_printers

    selector = PrinterSelector(availability_checker=check_avail)
    station = ProductionStation(
        station_id="ST-1",
        name="KITCHEN",
        display_name="Kitchen",
        primary_printer="POS_Kitchen_Primary",
        secondary_printer="POS_Kitchen_Backup",
        emergency_printer="POS_Emergency",
    )

    printer, level = selector.select_printer(station)
    assert printer == "POS_Kitchen_Backup"
    assert level == "SECONDARY"


def test_custom_routing_rules_priority(routing_engine):
    """Test custom configured routing rules overriding default category mappings."""
    rule = RoutingRule(
        name="VIP VIP Drinks to Kitchen Bar",
        rule_type=RoutingRuleType.CATEGORY,
        target_value="vip_drink",
        station_name="KITCHEN",
        priority=100,
    )
    routing_engine.evaluator.add_rule(rule)

    item = {"name": "Special VIP Wine", "category": "vip_drink", "qty": 1}
    station = routing_engine.evaluator.evaluate_item(item)
    assert station == "KITCHEN"


def test_1000_orders_stress_routing(routing_engine):
    """Test performance and correctness routing 1000 mixed restaurant orders."""
    order = {
        "order_number": "ORD-STRESS",
        "items": [
            {"name": "Burger", "category": "Food"},
            {"name": "Cola Drink", "category": "Drink"},
        ],
    }

    all_jobs = []
    for i in range(1000):
        all_jobs.extend(routing_engine.route_order(order, include_customer_bill=False))

    # Each order produces 2 station jobs (Kitchen + Bar)
    assert len(all_jobs) == 2000


def test_desktop_gui_routing_view():
    """Test Windows Desktop GUI RoutingView data retrieval."""
    class MockApiClient:
        def _get(self, path):
            if path == "/routing/status":
                return {
                    "stations": [
                        {"name": "KITCHEN", "primary_printer": "POS_Kitchen"},
                        {"name": "BAR", "primary_printer": "POS_Bar"},
                    ]
                }
            elif path == "/routing/rules":
                return {"rules": [{"name": "Default Food", "station_name": "KITCHEN"}]}
            return {}

    view = RoutingView(MockApiClient())
    res = view.refresh_data()
    assert res["section"] == "Restaurant Routing"
    assert len(res["stations"]) == 2
    assert len(res["rules"]) == 1
