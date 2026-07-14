"""Factory for resolving receipt templates by name."""

from app.templates.receipt_templates.bakery_template import BakeryTemplate
from app.templates.receipt_templates.base_template import BaseReceiptTemplate
from app.templates.receipt_templates.cafe_template import CafeTemplate
from app.templates.receipt_templates.restaurant_template import RestaurantTemplate
from app.templates.receipt_templates.retail_template import RetailTemplate
from app.templates.receipt_templates.supermarket_template import SupermarketTemplate


class ReceiptTemplateFactory:
    """Factory class to retrieve receipt templates based on template name."""

    _TEMPLATES = {
        "restaurant": RestaurantTemplate,
        "cafe": CafeTemplate,
        "bakery": BakeryTemplate,
        "retail": RetailTemplate,
        "supermarket": SupermarketTemplate,
    }

    @classmethod
    def get_template(cls, template_name: str) -> BaseReceiptTemplate:
        """Return template instance corresponding to template_name, defaulting to RestaurantTemplate."""
        key = (template_name or "restaurant").lower().strip()
        template_cls = cls._TEMPLATES.get(key, RestaurantTemplate)
        return template_cls()

    @classmethod
    def register_template(cls, name: str, template_cls: type) -> None:
        """Register a new custom receipt template."""
        cls._TEMPLATES[name.lower().strip()] = template_cls
