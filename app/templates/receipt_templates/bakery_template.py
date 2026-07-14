"""Bakery receipt template."""

from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject
from app.templates.receipt_templates.restaurant_template import RestaurantTemplate


class BakeryTemplate(RestaurantTemplate):
    """Receipt template specialized for Bakeries and Confectioneries."""

    def render_footer(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        builder.add_text("Freshly Baked Every Day!", align="center", bold=True)
        super().render_footer(receipt, builder)
