"""Routing rules configuration and types for Restaurant Print Routing Engine."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict
import uuid


class RoutingRuleType(str, Enum):
    CATEGORY = "CATEGORY"
    DEPARTMENT = "DEPARTMENT"
    STATION = "STATION"
    ORDER_TYPE = "ORDER_TYPE"
    BRANCH = "BRANCH"
    AVAILABILITY = "AVAILABILITY"
    PRIORITY = "PRIORITY"


@dataclass
class RoutingRule:
    """Configurable routing rule matching menu items or orders to production stations."""

    rule_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    rule_type: RoutingRuleType = RoutingRuleType.CATEGORY
    target_value: str = ""
    station_name: str = "KITCHEN"
    priority: int = 10
    enabled: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "rule_type": self.rule_type.value if isinstance(self.rule_type, Enum) else str(self.rule_type),
            "target_value": self.target_value,
            "station_name": self.station_name,
            "priority": self.priority,
            "enabled": self.enabled,
            "metadata": self.metadata,
        }
