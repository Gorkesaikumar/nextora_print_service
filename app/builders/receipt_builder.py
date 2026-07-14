"""Receipt builder for creating ESC/POS binary receipt payloads."""

import logging
from typing import Any, Dict, List, Optional, Union
from app.builders.barcode_builder import BarcodeBuilder
from app.builders.escpos_constants import (
    ALIGN_CENTER,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    BOLD_OFF,
    BOLD_ON,
    FULL_CUT,
    GS,
    INIT,
    LF,
    PAPER_58MM_CHARS,
    PAPER_80MM_CHARS,
    PARTIAL_CUT,
    SIZE_DOUBLE,
    SIZE_NORMAL,
    UNDERLINE_OFF,
    UNDERLINE_ON,
)

from app.builders.qrcode_builder import QRCodeBuilder
from app.builders.raster_builder import RasterImageBuilder

from dataclasses import dataclass, field
logger = logging.getLogger("nextora_print_service.builders.receipt")


@dataclass
class ReceiptItemObject:
    """Structured representation of a receipt line item."""
    name: str
    qty: Union[int, float, str]
    price: Union[int, float, str]
    amount: Optional[Union[int, float, str]] = None


@dataclass
class ReceiptHeaderObject:
    """Structured representation of receipt store/restaurant header."""
    name: str = ""
    subtitle: str = ""
    address: str = ""
    phone: str = ""
    gst: str = ""
    logo: Optional[str] = None


@dataclass
class ReceiptMetadataObject:
    """Structured representation of receipt order/invoice metadata."""
    invoice_number: str = ""
    date: str = ""
    time: str = ""
    cashier: str = ""
    customer: str = ""
    table: str = ""
    order_type: str = ""


@dataclass
class ReceiptTotalsObject:
    """Structured representation of receipt financial summary."""
    subtotal: Union[int, float, str] = 0
    discount: Union[int, float, str] = 0
    gst: Union[int, float, str] = 0
    tax: Union[int, float, str] = 0
    grand_total: Union[int, float, str] = 0
    payment_method: str = ""


@dataclass
class ReceiptFooterObject:
    """Structured representation of receipt footer section."""
    thank_you: str = "Thank You"
    visit_again: str = "Visit Again"
    return_policy: str = ""
    website: str = ""
    social_media: str = ""
    custom_text: str = ""


@dataclass
class ReceiptObject:
    """Complete structured receipt object ready for ESC/POS rendering."""
    header: ReceiptHeaderObject = field(default_factory=ReceiptHeaderObject)
    metadata: ReceiptMetadataObject = field(default_factory=ReceiptMetadataObject)
    items: List[ReceiptItemObject] = field(default_factory=list)
    totals: ReceiptTotalsObject = field(default_factory=ReceiptTotalsObject)
    footer: ReceiptFooterObject = field(default_factory=ReceiptFooterObject)
    paper_width_mm: int = 80
    receipt_type: str = "Customer Receipt"
    template_name: str = "restaurant"
    qrcode: Optional[str] = None
    barcode: Optional[str] = None
    character_encoding: str = "utf-8"



class ReceiptBuilder:
    """Fluent ESC/POS receipt builder for 58mm and 80mm thermal printers."""

    def __init__(self, paper_width_mm: int = 80):
        self.paper_width_mm = paper_width_mm
        self.line_width = (
            PAPER_80MM_CHARS if paper_width_mm >= 80 else PAPER_58MM_CHARS
        )
        self._buffer = bytearray()

    def init_printer(self) -> "ReceiptBuilder":
        """Initialize printer state."""
        self._buffer.extend(INIT)
        return self

    def set_align(self, align: str) -> "ReceiptBuilder":
        """Set text alignment ('left', 'center', 'right')."""
        val = align.lower()
        if val == "center":
            self._buffer.extend(ALIGN_CENTER)
        elif val == "right":
            self._buffer.extend(ALIGN_RIGHT)
        else:
            self._buffer.extend(ALIGN_LEFT)
        return self

    def set_underline(self, enable: bool = True) -> "ReceiptBuilder":
        """Enable or disable text underline."""
        self._buffer.extend(UNDERLINE_ON if enable else UNDERLINE_OFF)
        return self

    def set_font_size(
        self,
        width_multiplier: int = 1,
        height_multiplier: int = 1,
    ) -> "ReceiptBuilder":
        """Set character width and height multiplier (1 to 8)."""
        w = max(1, min(8, width_multiplier)) - 1
        h = max(1, min(8, height_multiplier)) - 1
        n = (w << 4) | h
        self._buffer.extend(GS + b"!" + bytes([n]))
        return self

    def add_text(
        self,
        text: str,
        align: str = "left",
        bold: bool = False,
        double_size: bool = False,
        underline: bool = False,
    ) -> "ReceiptBuilder":
        """Append formatted line of text."""
        self.set_align(align)

        if bold:
            self._buffer.extend(BOLD_ON)
        if underline:
            self._buffer.extend(UNDERLINE_ON)
        if double_size:
            self._buffer.extend(SIZE_DOUBLE)

        self._buffer.extend(text.encode("utf-8", errors="replace") + LF)

        if double_size:
            self._buffer.extend(SIZE_NORMAL)
        if underline:
            self._buffer.extend(UNDERLINE_OFF)
        if bold:
            self._buffer.extend(BOLD_OFF)

        return self


    def add_divider(self, char: str = "-") -> "ReceiptBuilder":
        """Append horizontal divider line across the full receipt width."""
        line = (char * self.line_width)[: self.line_width]
        self._buffer.extend(line.encode("ascii", errors="replace") + LF)
        return self

    def add_key_value(
        self, key: str, value: str, bold_value: bool = False
    ) -> "ReceiptBuilder":
        """Format clean left-right aligned row (e.g. 'Subtotal          $45.00')."""
        self.set_align("left")
        available = self.line_width - len(value)
        if available <= len(key):
            # Key is long, truncate or wrap
            key_str = key[: available - 1] + " "
        else:
            spaces = available - len(key)
            key_str = key + (" " * spaces)

        self._buffer.extend(key_str.encode("utf-8", errors="replace"))
        if bold_value:
            self._buffer.extend(BOLD_ON)
        self._buffer.extend(value.encode("utf-8", errors="replace"))
        if bold_value:
            self._buffer.extend(BOLD_OFF)
        self._buffer.extend(LF)
        return self

    def add_item_row(
        self, qty: str, description: str, price: str, amount: str
    ) -> "ReceiptBuilder":
        """Format columnar item row (Qty | Description | Price | Amount)."""
        self.set_align("left")
        # Define fixed column widths for 80mm (48 chars) vs 58mm (32 chars)
        if self.line_width >= 48:
            q_w, p_w, a_w = 4, 9, 10
            d_w = self.line_width - (q_w + p_w + a_w)
        else:
            q_w, p_w, a_w = 3, 7, 8
            d_w = self.line_width - (q_w + p_w + a_w)

        q_str = qty.ljust(q_w)[:q_w]
        d_str = description.ljust(d_w)[:d_w]
        p_str = price.rjust(p_w)[:p_w]
        a_str = amount.rjust(a_w)[:a_w]

        row = f"{q_str}{d_str}{p_str}{a_str}"
        self._buffer.extend(row.encode("utf-8", errors="replace") + LF)
        return self

    def add_raster_image(
        self,
        image_source: Any,
        max_width_dots: Optional[int] = None,
        align: str = "center",
    ) -> "ReceiptBuilder":
        """Append monochrome ESC/POS raster image."""
        self.set_align(align)
        dots = max_width_dots or (576 if self.paper_width_mm >= 80 else 384)
        raster_bytes = RasterImageBuilder.to_raster_bytes(image_source, max_width_dots=dots)
        self._buffer.extend(raster_bytes)
        return self

    def add_qrcode(
        self,
        data: str,
        align: str = "center",
        native: bool = True,
    ) -> "ReceiptBuilder":
        """Append QR code."""
        self.set_align(align)
        if native:
            qr_bytes = QRCodeBuilder.build_native_qrcode(data)
        else:
            qr_bytes = QRCodeBuilder.build_raster_qrcode(data)
        self._buffer.extend(qr_bytes)
        return self

    def add_barcode(
        self,
        data: str,
        barcode_type: str = "CODE128",
        align: str = "center",
        native: bool = True,
    ) -> "ReceiptBuilder":
        """Append 1D barcode."""
        self.set_align(align)
        if native:
            bc_bytes = BarcodeBuilder.build_native_barcode(data, barcode_type=barcode_type)
        else:
            bc_bytes = BarcodeBuilder.build_raster_barcode(data, barcode_type=barcode_type)
        self._buffer.extend(bc_bytes)
        return self

    def feed_lines(self, count: int = 3) -> "ReceiptBuilder":
        """Feed paper by n lines."""
        self._buffer.extend(LF * max(1, count))
        return self

    def open_cash_drawer(self, pin: int = 2) -> "ReceiptBuilder":
        """Send cash drawer kick pulse command (RJ12 connector pin 2 or pin 5)."""
        from app.builders.escpos_constants import CASH_DRAWER_PIN2, CASH_DRAWER_PIN5
        if pin == 5:
            self._buffer.extend(CASH_DRAWER_PIN5)
        else:
            self._buffer.extend(CASH_DRAWER_PIN2)
        return self

    def cut_paper(self, partial: bool = False) -> "ReceiptBuilder":
        """Cut receipt paper."""
        self._buffer.extend(PARTIAL_CUT if partial else FULL_CUT)
        return self

    def build(self) -> bytes:
        """Return assembled binary ESC/POS buffer."""
        return bytes(self._buffer)

    @classmethod
    def from_dict(
        cls, payload: Dict[str, Any], paper_width_mm: int = 80
    ) -> bytes:
        """Construct full ESC/POS receipt from structured dictionary payload."""
        builder = cls(paper_width_mm=paper_width_mm)
        builder.init_printer()

        # Optional Cash Drawer Kick Pulse before printing
        if payload.get("open_cash_drawer"):
            pin = int(payload.get("cash_drawer_pin", 2))
            builder.open_cash_drawer(pin=pin)

        # Optional Store Logo (raster image base64 or path)
        if payload.get("logo"):
            builder.add_raster_image(payload["logo"], align="center")
            builder.feed_lines(1)

        # Header Title / Store Name
        store_name = payload.get("store_name") or payload.get("title", "NEXTORA POS")
        builder.add_text(store_name, align="center", bold=True, double_size=True)

        if payload.get("subtitle"):
            builder.add_text(payload["subtitle"], align="center")
        if payload.get("address"):
            builder.add_text(payload["address"], align="center")

        builder.add_divider()

        # Metadata (Order ID, Date, Cashier)
        if payload.get("order_id"):
            builder.add_key_value("Order ID:", str(payload["order_id"]))
        if payload.get("date"):
            builder.add_key_value("Date:", str(payload["date"]))
        if payload.get("cashier"):
            builder.add_key_value("Cashier:", str(payload["cashier"]))

        builder.add_divider("=")

        # Item Rows
        items = payload.get("items", [])
        if items:
            builder.add_item_row("QTY", "ITEM", "PRICE", "TOTAL")
            builder.add_divider("-")
            for item in items:
                qty = str(item.get("qty", "1"))
                desc = str(item.get("name") or item.get("description", ""))
                price = str(item.get("price", "0.00"))
                amt = str(item.get("amount") or item.get("total", "0.00"))
                builder.add_item_row(qty, desc, price, amt)

            builder.add_divider("=")

        # Summary Totals
        if payload.get("subtotal"):
            builder.add_key_value("Subtotal", str(payload["subtotal"]))
        if payload.get("tax"):
            builder.add_key_value("Tax", str(payload["tax"]))
        if payload.get("discount"):
            builder.add_key_value("Discount", str(payload["discount"]))
        if payload.get("total"):
            builder.add_key_value("TOTAL", str(payload["total"]), bold_value=True)

        # Optional QR Code or Barcode at bottom
        if payload.get("qrcode"):
            builder.feed_lines(1)
            builder.add_qrcode(payload["qrcode"], align="center", native=True)

        if payload.get("barcode"):
            builder.feed_lines(1)
            builder.add_barcode(payload["barcode"], align="center", native=True)

        # Footer Message
        if payload.get("footer"):
            builder.feed_lines(1)
            builder.add_text(payload["footer"], align="center")

        builder.feed_lines(4)
        builder.cut_paper(partial=False)

        return builder.build()

    @classmethod
    def build_receipt_object(
        cls,
        payload: Dict[str, Any],
        settings: Optional[Dict[str, Any]] = None,
    ) -> ReceiptObject:
        """Convert structured JSON input into a reusable ReceiptObject without rendering or printing."""
        settings = settings or {}

        # 1. Header
        rest = payload.get("restaurant") if isinstance(payload.get("restaurant"), dict) else {}
        header = ReceiptHeaderObject(
            name=str(rest.get("name") or payload.get("store_name") or payload.get("title") or settings.get("restaurant_name", "NEXTORA RESTAURANT")),
            subtitle=str(rest.get("subtitle") or payload.get("subtitle", "")),
            address=str(rest.get("address") or payload.get("address") or settings.get("address", "")),
            phone=str(rest.get("phone") or payload.get("phone", "")),
            gst=str(rest.get("gst") or payload.get("gst", "")),
            logo=payload.get("logo") or rest.get("logo") or settings.get("logo"),
        )

        # 2. Metadata
        inv = payload.get("invoice") if isinstance(payload.get("invoice"), dict) else {}
        metadata = ReceiptMetadataObject(
            invoice_number=str(inv.get("number") or payload.get("invoice_number") or payload.get("order_id", "")),
            date=str(inv.get("date") or payload.get("date", "")),
            time=str(inv.get("time") or payload.get("time", "")),
            cashier=str(payload.get("cashier", "")),
            customer=str(payload.get("customer", "")),
            table=str(payload.get("table", "")),
            order_type=str(payload.get("order_type", "")),
        )

        # 3. Items
        raw_items = payload.get("items", [])
        if len(raw_items) > 1000:
            logger.warning("Large item count detected (%d items) in receipt build.", len(raw_items))

        item_objects: List[ReceiptItemObject] = []
        for raw in raw_items:
            name = str(raw.get("name") or raw.get("description", ""))
            qty = raw.get("qty", 1)
            price = raw.get("price", 0)
            amount = raw.get("amount") or raw.get("total")
            if amount is None:
                try:
                    amount = float(qty) * float(price)
                except (ValueError, TypeError):
                    amount = 0
            item_objects.append(
                ReceiptItemObject(name=name, qty=qty, price=price, amount=amount)
            )

        # 4. Totals
        subtotal = payload.get("subtotal", 0)
        discount = payload.get("discount", 0)
        gst = payload.get("gst", 0)
        tax = payload.get("tax", gst)
        grand_total = payload.get("grand_total") or payload.get("total", 0)
        payment_method = str(payload.get("payment_method") or payload.get("payment", ""))

        totals = ReceiptTotalsObject(
            subtotal=subtotal,
            discount=discount,
            gst=gst,
            tax=tax,
            grand_total=grand_total,
            payment_method=payment_method,
        )

        # 5. Footer
        foot = payload.get("footer") if isinstance(payload.get("footer"), dict) else {}
        if isinstance(payload.get("footer"), str):
            custom_text = str(payload["footer"])
        else:
            custom_text = str(foot.get("custom_text", ""))

        footer = ReceiptFooterObject(
            thank_you=str(foot.get("thank_you") or "Thank You"),
            visit_again=str(foot.get("visit_again") or "Visit Again"),
            return_policy=str(foot.get("return_policy", "")),
            website=str(foot.get("website", "")),
            social_media=str(foot.get("social_media", "")),
            custom_text=custom_text,
        )

        paper_width_mm = int(
            payload.get("paper_width_mm") or settings.get("receipt_width_mm", 80)
        )
        receipt_type = str(
            payload.get("receipt_type") or settings.get("receipt_type", "Customer Receipt")
        )
        template_name = str(
            payload.get("template") or settings.get("template", "restaurant")
        )
        qrcode = (
            payload.get("qrcode")
            or payload.get("receipt_url")
            or payload.get("invoice_url")
            or payload.get("payment_url")
        )
        barcode = (
            payload.get("barcode")
            or payload.get("invoice_barcode")
            or payload.get("order_barcode")
        )
        char_enc = str(
            payload.get("character_encoding") or settings.get("character_encoding", "utf-8")
        )

        return ReceiptObject(
            header=header,
            metadata=metadata,
            items=item_objects,
            totals=totals,
            footer=footer,
            paper_width_mm=paper_width_mm,
            receipt_type=receipt_type,
            template_name=template_name,
            qrcode=qrcode,
            barcode=barcode,
            character_encoding=char_enc,
        )

