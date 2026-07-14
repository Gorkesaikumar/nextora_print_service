"""Supermarket receipt template."""

from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject
from app.templates.receipt_templates.retail_template import RetailTemplate


class SupermarketTemplate(RetailTemplate):
    """Receipt template specialized for Supermarkets and Grocery stores."""

    def render_totals(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        super().render_totals(receipt, builder)
        tot = receipt.totals
        if tot.discount and float(str(tot.discount).replace("$", "").replace("₹", "") or 0) > 0:
            builder.add_text(f"YOU SAVED: {tot.discount}!", align="center", bold=True)
            builder.add_divider("-")
