"""USB ESC/POS adapter compatibility module."""

from app.adapters.usb_adapter import USBPrinterAdapter

USBEscposAdapter = USBPrinterAdapter

__all__ = ["USBPrinterAdapter", "USBEscposAdapter"]
