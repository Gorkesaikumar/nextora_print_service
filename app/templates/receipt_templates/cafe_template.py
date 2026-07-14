"""Cafe receipt template."""

from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject
from app.templates.receipt_templates.restaurant_template import RestaurantTemplate


class CafeTemplate(RestaurantTemplate):
    """Receipt template specialized for Cafes and Quick Service orders."""

    def render_header(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        super().render_header(receipt, builder)
        if receipt.metadata.table or receipt.metadata.order_type:
            badge = f"[{receipt.metadata.order_type.upper()}]" if receipt.metadata.order_type else ""
            if receipt.metadata.table:
                badge += f" Table: {receipt.metadata.table}"
            if badge:
                builder.add_text(badge, align="center", bold=True)
                builder.add_divider("-")
