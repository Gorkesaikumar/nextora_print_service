"""Unit tests for ESC/POS receipt and document builders."""

from PIL import Image
from app.builders import (
    BarcodeBuilder,
    QRCodeBuilder,
    RasterImageBuilder,
    ReceiptBuilder,
)
from app.builders.escpos_constants import FULL_CUT, INIT


def test_receipt_builder_fluent_api():
    builder = ReceiptBuilder(paper_width_mm=80)
    data = (
        builder.init_printer()
        .add_text("NEXTORA CAFE", align="center", bold=True, double_size=True)
        .add_divider()
        .add_key_value("Table:", "12")
        .add_item_row("2", "Latte", "4.50", "9.00")
        .add_divider("=")
        .add_key_value("TOTAL", "$9.00", bold_value=True)
        .feed_lines(3)
        .cut_paper(partial=False)
        .build()
    )

    assert isinstance(data, bytes)
    assert data.startswith(INIT)
    assert b"NEXTORA CAFE" in data
    assert b"Latte" in data
    assert b"$9.00" in data
    assert data.endswith(FULL_CUT)


def test_receipt_builder_from_dict():
    payload = {
        "store_name": "NEXTORA BAKERY",
        "subtitle": "123 Main Street",
        "order_id": "#4502",
        "cashier": "Alice",
        "items": [
            {"qty": 1, "name": "Sourdough Loaf", "price": "6.00", "amount": "6.00"},
            {"qty": 2, "name": "Croissant", "price": "3.50", "amount": "7.00"},
        ],
        "subtotal": "$13.00",
        "tax": "$1.04",
        "total": "$14.04",
        "qrcode": "https://nextora.io/receipt/4502",
        "barcode": "450200001",
        "footer": "Thank you for your visit!",
    }

    raw = ReceiptBuilder.from_dict(payload, paper_width_mm=80)
    assert isinstance(raw, bytes)
    assert len(raw) > 50
    assert b"NEXTORA BAKERY" in raw
    assert b"Sourdough Loaf" in raw
    assert b"$14.04" in raw


def test_raster_image_builder():
    img = Image.new("RGB", (100, 40), color="white")
    raster_bytes = RasterImageBuilder.to_raster_bytes(img, max_width_dots=576)
    assert isinstance(raster_bytes, bytes)
    # Checks GS v 0 header sequence
    assert raster_bytes.startswith(b"\x1dv0\x00")


def test_qrcode_builder_native():
    qr_native = QRCodeBuilder.build_native_qrcode("https://nextora.io")
    assert isinstance(qr_native, bytes)
    assert len(qr_native) > 10
    # GS ( k header check
    assert b"\x1d(k" in qr_native


def test_barcode_builder_native():
    bc_native = BarcodeBuilder.build_native_barcode("123456789", barcode_type="CODE128")
    assert isinstance(bc_native, bytes)
    assert len(bc_native) > 5
    # GS k check
    assert b"\x1dk" in bc_native


def test_receipt_builder_cash_drawer():
    from app.builders.escpos_constants import CASH_DRAWER_PIN2
    payload = {
        "store_name": "NEXTORA POS",
        "open_cash_drawer": True,
        "cash_drawer_pin": 2,
    }
    raw = ReceiptBuilder.from_dict(payload)
    assert CASH_DRAWER_PIN2 in raw
