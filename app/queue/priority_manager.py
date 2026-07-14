"""Priority Manager for print queue jobs."""

from typing import Any, Dict


class PriorityManager:
    """Manages print job priority assignment and ranking."""

    PRIORITY_LEVELS = {
        "High": 1,
        "Medium": 2,
        "Low": 3,
    }

    @classmethod
    def get_rank(cls, priority_str: str) -> int:
        """Return numerical priority rank (lower number = higher priority)."""
        return cls.PRIORITY_LEVELS.get(priority_str.capitalize(), 2)

    @classmethod
    def resolve_priority(
        cls,
        requested_priority: str = None,
        job_type: str = "receipt",
        payload: Dict[str, Any] = None,
    ) -> str:
        """Determine print job priority based on explicit request or business rules (e.g. Kitchen orders)."""
        payload = payload or {}

        # Kitchen Orders should automatically be High Priority
        if (
            job_type.lower() == "kitchen"
            or payload.get("order_type", "").lower() == "kitchen"
            or payload.get("destination", "").lower() == "kitchen"
            or payload.get("is_kitchen", False)
        ):
            return "High"

        if requested_priority and requested_priority.capitalize() in cls.PRIORITY_LEVELS:
            return requested_priority.capitalize()

        return "Medium"

