"""Service for formatting invoices, refunds, and shift reports into canonical print payloads."""

from typing import Any, Dict, Optional
from printing.utils.payload_builder import ReceiptPayloadBuilder


class ReceiptService:
    """Formats POS invoices and reports into structured receipt JSON."""

    @classmethod
    def generate_invoice_receipt(
        cls,
        invoice_data: Dict[str, Any],
        restaurant_data: Optional[Dict[str, Any]] = None,
        printer_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate receipt payload for a customer invoice."""
        return ReceiptPayloadBuilder.build_invoice_payload(invoice_data, restaurant_data, printer_profile)

    @classmethod
    def generate_shift_closing_receipt(
        cls,
        shift_data: Dict[str, Any],
        restaurant_data: Optional[Dict[str, Any]] = None,
        printer_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate summary receipt payload for cashier shift closing."""
        dummy_invoice = {
            "number": f"SHIFT-{shift_data.get('shift_id', 'END')}",
            "date": str(shift_data.get("closed_at", "2026-07-10 23:59:59")),
            "subtotal": float(shift_data.get("total_sales", 0.0)),
            "tax_total": float(shift_data.get("total_taxes", 0.0)),
            "discount_total": 0.0,
            "total": float(shift_data.get("total_collected", 0.0)),
            "cashier": shift_data.get("cashier", {"name": "Admin Cashier", "id": "1"}),
            "items": [
                {"name": "Cash Collected", "quantity": 1, "unit_price": float(shift_data.get("cash_total", 0.0)), "total": float(shift_data.get("cash_total", 0.0))},
                {"name": "Card Collected", "quantity": 1, "unit_price": float(shift_data.get("card_total", 0.0)), "total": float(shift_data.get("card_total", 0.0))},
            ],
            "payment_method": "SHIFT_REPORT",
            "printer_profile": printer_profile or "POS_Default",
        }
        return ReceiptPayloadBuilder.build_invoice_payload(dummy_invoice, restaurant_data, printer_profile)
