"""Unit tests for Phase 5 Receipt Builder and ESC/POS Rendering Engine."""

from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject
from app.renderers.escpos_renderer import EscposRenderer
from app.templates.receipt_templates.base_template import BaseReceiptTemplate
from app.templates.receipt_templates.factory import ReceiptTemplateFactory

SAMPLE_PAYLOAD = {
    "restaurant": {
        "name": "Nextora Restaurant",
        "address": "Hyderabad",
        "phone": "9999999999",
        "gst": "36ABCDE1234F1Z5",
    },
    "invoice": {
        "number": "INV-1001",
        "date": "2026-07-10",
        "time": "10:45 AM",
    },
    "cashier": "Sai Kumar",
    "customer": "Walk-In",
    "table": "A5",
    "order_type": "Dine In",
    "items": [
        {
            "name": "Chicken Biryani",
            "qty": 2,
            "price": 250,
        },
        {
            "name": "Cool Drink",
            "qty": 1,
            "price": 40,
        },
    ],
    "subtotal": 540,
    "discount": 20,
    "gst": 28,
    "grand_total": 548,
    "payment_method": "Cash",
}


def test_receipt_builder_from_json():
    """Verify ReceiptBuilder correctly converts structured JSON into a ReceiptObject."""
    receipt_obj = ReceiptBuilder.build_receipt_object(SAMPLE_PAYLOAD)

    assert isinstance(receipt_obj, ReceiptObject)
    assert receipt_obj.header.name == "Nextora Restaurant"
    assert receipt_obj.header.address == "Hyderabad"
    assert receipt_obj.header.phone == "9999999999"
    assert receipt_obj.header.gst == "36ABCDE1234F1Z5"

    assert receipt_obj.metadata.invoice_number == "INV-1001"
    assert receipt_obj.metadata.date == "2026-07-10"
    assert receipt_obj.metadata.time == "10:45 AM"
    assert receipt_obj.metadata.cashier == "Sai Kumar"
    assert receipt_obj.metadata.table == "A5"

    assert len(receipt_obj.items) == 2
    assert receipt_obj.items[0].name == "Chicken Biryani"
    assert receipt_obj.items[0].qty == 2
    assert receipt_obj.items[0].price == 250
    assert receipt_obj.items[0].amount == 500.0  # calculated automatically

    assert receipt_obj.totals.subtotal == 540
    assert receipt_obj.totals.discount == 20
    assert receipt_obj.totals.gst == 28
    assert receipt_obj.totals.grand_total == 548
    assert receipt_obj.totals.payment_method == "Cash"


def test_escpos_renderer_generates_bytes():
    """Verify EscposRenderer receives JSON/ReceiptObject and returns valid ESC/POS byte stream without printing."""
    raw_bytes = EscposRenderer.render(SAMPLE_PAYLOAD)

    assert isinstance(raw_bytes, bytes)
    assert len(raw_bytes) > 0
    # ESC/POS initialization command \x1b@
    assert raw_bytes.startswith(b"\x1b@")

    content_str = raw_bytes.decode("utf-8", errors="replace")
    assert "NEXTORA RESTAURANT" in content_str
    assert "Hyderabad" in content_str
    assert "INV-1001" in content_str
    assert "Chicken Biryani" in content_str
    assert "Cool Drink" in content_str
    assert "548" in content_str
    assert "Thank You" in content_str


def test_receipt_wrapping_and_alignment():
    """Verify automatic text wrapping for long product names and columnar price alignment."""
    long_name = "Super Special Paneer Butter Masala Family Pack with Extra Butter and Gravy"
    wrapped_80mm = BaseReceiptTemplate.wrap_text(long_name, width=48)
    wrapped_58mm = BaseReceiptTemplate.wrap_text(long_name, width=32)

    assert len(wrapped_80mm) >= 2
    assert all(len(line) <= 48 for line in wrapped_80mm)
    assert len(wrapped_58mm) >= 2
    assert all(len(line) <= 32 for line in wrapped_58mm)

    # Test key-value price alignment
    row_80mm = BaseReceiptTemplate.format_key_value("Subtotal", "540.00", width=48)
    assert len(row_80mm) == 48
    assert row_80mm.startswith("Subtotal")
    assert row_80mm.endswith("540.00")

    row_58mm = BaseReceiptTemplate.format_key_value("Subtotal", "540.00", width=32)
    assert len(row_58mm) == 32
    assert row_58mm.startswith("Subtotal")
    assert row_58mm.endswith("540.00")


def test_multiple_receipt_templates():
    """Verify rendering works cleanly across all supported templates."""
    for tmpl_name in ["restaurant", "cafe", "bakery", "retail", "supermarket"]:
        payload = dict(SAMPLE_PAYLOAD)
        payload["template"] = tmpl_name

        rendered_bytes = EscposRenderer.render(payload)
        assert len(rendered_bytes) > 0
        content = rendered_bytes.decode("utf-8", errors="replace")

        if tmpl_name == "supermarket":
            assert "YOU SAVED:" in content
        elif tmpl_name == "bakery":
            assert "Freshly Baked Every Day!" in content


def test_logo_and_qrcode_rendering():
    """Verify logo and QR code binary generation in receipt stream."""
    payload = dict(SAMPLE_PAYLOAD)
    payload["qrcode"] = "https://nextora.pos/invoice/INV-1001"
    payload["barcode"] = "INV1001"

    rendered_bytes = EscposRenderer.render(payload)
    assert len(rendered_bytes) > 0
    # GS k or GS ( k commands for native barcode/QR codes
    assert b"\x1d" in rendered_bytes


def test_receipt_validation_and_large_receipt():
    """Verify validation handles large item counts and long product names cleanly."""
    large_items = [
        {"name": f"Item Number {i} With Very Long Description For Testing Purpose", "qty": 1, "price": 10}
        for i in range(550)
    ]
    payload = dict(SAMPLE_PAYLOAD)
    payload["items"] = large_items

    receipt_obj = ReceiptBuilder.build_receipt_object(payload)
    warnings = EscposRenderer.validate_receipt(receipt_obj)

    assert len(warnings) > 0
    assert any("Large receipt item count" in w for w in warnings)

    # Still renders successfully into ESC/POS bytes
    rendered = EscposRenderer.render(receipt_obj)
    assert len(rendered) > 1000


def test_underline_and_font_size():
    """Verify set_underline and set_font_size append proper ESC/POS control characters."""
    builder = ReceiptBuilder(paper_width_mm=80)
    builder.set_underline(True)
    builder.set_font_size(2, 2)
    builder.add_text("Double Sized Underlined", underline=True)
    out = builder.build()

    # ESC - 1 (underline on)
    assert b"\x1b-\x01" in out
    # GS ! n (size multiplier)
    assert b"\x1d!" in out


def test_raster_image_caching():
    """Verify that RasterImageBuilder caches raster bytes for string image paths."""
    from PIL import Image
    import io
    from app.builders.raster_builder import RasterImageBuilder

    RasterImageBuilder.clear_cache()

    # Create dummy 1x1 white PIL image and encode as base64 data URI
    img = Image.new("1", (8, 8), color=1)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    import base64
    b64_str = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    first = RasterImageBuilder.to_raster_bytes(b64_str)
    second = RasterImageBuilder.to_raster_bytes(b64_str)

    assert len(first) > 0
    assert first == second
    assert len(RasterImageBuilder._IMAGE_CACHE) == 1

