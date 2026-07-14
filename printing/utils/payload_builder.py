"""Utility for converting POS invoice and order data into canonical Print Engine JSON payload."""

from typing import Any, Dict, List, Optional
from django.conf import settings


class ReceiptPayloadBuilder:
    """Builds canonical receipt JSON payloads matching the Nextora Print Engine /print API schema."""

    @classmethod
    def build_invoice_payload(
        cls,
        invoice_data: Dict[str, Any],
        restaurant_data: Optional[Dict[str, Any]] = None,
        printer_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Convert invoice/payment dictionary into canonical /print API payload."""
        rest = restaurant_data or {
            "name": invoice_data.get("restaurant_name", "Nextora POS Cafe"),
            "address": invoice_data.get("restaurant_address", "123 Main Street"),
            "phone": invoice_data.get("restaurant_phone", "+1 800 555 NEXT"),
            "tax_id": invoice_data.get("tax_id", "GST-998877"),
        }

        profile = (
            printer_profile
            or invoice_data.get("printer_profile")
            or getattr(settings, "DEFAULT_PRINTER_PROFILE", "POS_Default")
        )

        items: List[Dict[str, Any]] = []
        for item in invoice_data.get("items", []):
            items.append(
                {
                    "name": item.get("name", "Item"),
                    "quantity": float(item.get("quantity", 1)),
                    "unit_price": float(item.get("unit_price", 0.0)),
                    "total": float(item.get("total", item.get("quantity", 1) * item.get("unit_price", 0.0))),
                }
            )

        taxes: List[Dict[str, Any]] = []
        for tax in invoice_data.get("taxes", []):
            taxes.append(
                {
                    "name": tax.get("name", "TAX"),
                    "rate": float(tax.get("rate", 0.0)),
                    "amount": float(tax.get("amount", 0.0)),
                }
            )

        discount = invoice_data.get("discount", {"amount": 0.0, "reason": ""})

        return {
            "restaurant": rest,
            "invoice": {
                "number": str(invoice_data.get("number", invoice_data.get("id", "INV-0001"))),
                "date": str(invoice_data.get("date", "2026-07-10 12:00:00")),
                "subtotal": float(invoice_data.get("subtotal", 0.0)),
                "tax_total": float(invoice_data.get("tax_total", 0.0)),
                "discount_total": float(invoice_data.get("discount_total", 0.0)),
                "total": float(invoice_data.get("total", 0.0)),
            },
            "cashier": invoice_data.get("cashier", {"name": "Admin Cashier", "id": "1"}),
            "customer": invoice_data.get("customer", {"name": "Walk-in Customer", "phone": ""}),
            "order": invoice_data.get("order", {"type": "DINE_IN", "table": "Table 1"}),
            "items": items,
            "taxes": taxes,
            "discount": discount,
            "payment_method": str(invoice_data.get("payment_method", "CASH")),
            "printer_profile": str(profile),
        }
