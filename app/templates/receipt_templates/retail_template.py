"""Retail receipt template."""

from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject
from app.templates.receipt_templates.restaurant_template import RestaurantTemplate


class RetailTemplate(RestaurantTemplate):
    """Receipt template specialized for Retail stores and boutiques."""

    def render_items(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        builder.add_item_row("QTY", "ITEM", "PRICE", "TOTAL")
        builder.add_divider("-")
        for item in receipt.items:
            qty = str(item.qty)
            desc = str(item.name)
            price = str(item.price)
            amt = str(item.amount if item.amount is not None else "")
            builder.add_item_row(qty, desc, price, amt)
        builder.add_divider("-")
