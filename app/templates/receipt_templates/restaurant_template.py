"""Restaurant receipt template."""

from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject
from app.templates.receipt_templates.base_template import BaseReceiptTemplate


class RestaurantTemplate(BaseReceiptTemplate):
    """Receipt template specialized for Restaurants and Dine-In orders."""

    def render_header(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        builder.add_divider("-")
        if receipt.header.logo:
            builder.add_raster_image(receipt.header.logo, align="center")
            builder.feed_lines(1)

        if receipt.receipt_type and receipt.receipt_type.lower() != "customer receipt":
            builder.add_text(f"*** {receipt.receipt_type.upper()} ***", align="center", bold=True)

        if receipt.header.name:
            builder.add_text(receipt.header.name.upper(), align="center", bold=True, double_size=True)
        if receipt.header.subtitle:
            builder.add_text(receipt.header.subtitle, align="center")
        if receipt.header.address:
            for line in self.wrap_text(receipt.header.address, builder.line_width):
                builder.add_text(line, align="center")
        if receipt.header.phone:
            builder.add_text(f"Phone: {receipt.header.phone}", align="center")
        if receipt.header.gst:
            builder.add_text(f"GST: {receipt.header.gst}", align="center")
        builder.add_divider("-")

    def render_metadata(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        meta = receipt.metadata
        if meta.invoice_number:
            builder.add_key_value("Invoice:", str(meta.invoice_number))
        if meta.date:
            date_display = meta.date
            if meta.time:
                date_display = f"{meta.date} {meta.time}"
            builder.add_key_value("Date:", date_display)
        if meta.cashier:
            builder.add_key_value("Cashier:", str(meta.cashier))
        if meta.customer:
            builder.add_key_value("Customer:", str(meta.customer))
        if meta.table:
            builder.add_key_value("Table:", str(meta.table))
        if meta.order_type:
            builder.add_key_value("Order Type:", str(meta.order_type))
        builder.add_divider("-")

    def render_items(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        for item in receipt.items:
            # Print wrapped item name
            wrapped_names = self.wrap_text(item.name, builder.line_width)
            for line in wrapped_names:
                builder.add_text(line, align="left", bold=True)

            qty_price = f"{item.qty} x {item.price}"
            amt_str = str(item.amount if item.amount is not None else "")
            row = self.format_key_value(qty_price, amt_str, builder.line_width)
            builder.add_text(row, align="left")
        builder.add_divider("-")

    def render_totals(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        tot = receipt.totals
        if tot.subtotal:
            builder.add_key_value("Subtotal", str(tot.subtotal))
        if tot.discount:
            builder.add_key_value("Discount", str(tot.discount))
        if tot.gst or tot.tax:
            val = tot.gst if tot.gst else tot.tax
            builder.add_key_value("GST", str(val))
        if tot.grand_total:
            builder.add_key_value("Grand Total", str(tot.grand_total), bold_value=True)
        builder.add_divider("-")

    def render_footer(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        tot = receipt.totals
        foot = receipt.footer
        if tot.payment_method:
            builder.add_text(f"Payment: {tot.payment_method}", align="left")

        if foot.thank_you:
            builder.add_text(foot.thank_you, align="center")
        if foot.visit_again:
            builder.add_text(foot.visit_again, align="center")
        if foot.return_policy:
            for line in self.wrap_text(foot.return_policy, builder.line_width):
                builder.add_text(line, align="center")
        if foot.website:
            builder.add_text(foot.website, align="center")
        if foot.social_media:
            builder.add_text(foot.social_media, align="center")
        if foot.custom_text:
            for line in self.wrap_text(foot.custom_text, builder.line_width):
                builder.add_text(line, align="center")

        builder.add_divider("-")

        if receipt.qrcode:
            builder.feed_lines(1)
            builder.add_qrcode(receipt.qrcode, align="center", native=True)
        if receipt.barcode:
            builder.feed_lines(1)
            builder.add_barcode(receipt.barcode, align="center", native=True)
