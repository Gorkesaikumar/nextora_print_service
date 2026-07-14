"""Rule evaluator matching order items to production stations."""

from typing import Any, Dict, List
from app.routing.routing_rules import RoutingRule, RoutingRuleType


class RuleEvaluator:
    """Evaluates order items and context against priority-ordered routing rules."""

    def __init__(self, rules: List[RoutingRule] = None):
        self.rules: List[RoutingRule] = rules or []

    def add_rule(self, rule: RoutingRule):
        """Add a routing rule."""
        self.rules.append(rule)
        self.rules.sort(key=lambda r: r.priority, reverse=True)

    def evaluate_item(self, item: Dict[str, Any], order_context: Dict[str, Any] = None) -> str:
        """Determine target production station name for a menu item."""
        # 1. Direct explicit station assignment on item
        explicit_station = item.get("station") or item.get("production_station")
        if explicit_station and isinstance(explicit_station, str):
            return explicit_station.upper()

        # 2. Evaluate custom routing rules by priority
        category = str(item.get("category", "")).strip().lower()
        dept = str(item.get("department", "")).strip().lower()
        order_type = str((order_context or {}).get("type", "")).strip().lower()

        for rule in self.rules:
            if not rule.enabled:
                continue
            t_val = rule.target_value.strip().lower()
            if rule.rule_type == RoutingRuleType.CATEGORY and category == t_val:
                return rule.station_name.upper()
            elif rule.rule_type == RoutingRuleType.DEPARTMENT and dept == t_val:
                return rule.station_name.upper()
            elif rule.rule_type == RoutingRuleType.ORDER_TYPE and order_type == t_val:
                return rule.station_name.upper()

        # 3. Canonical default category mappings
        if any(c in category for c in ("drink", "beverage", "cocktail", "coffee", "tea", "alcohol", "bar")):
            return "BAR"
        if any(c in category for c in ("bakery", "cake", "bread", "pastry", "croissant")):
            return "BAKERY"
        if any(c in category for c in ("dessert", "ice cream", "pudding", "sweet")):
            return "DESSERT"

        return "KITCHEN"
