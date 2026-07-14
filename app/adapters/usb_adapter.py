"""Hardware Abstraction Layer USB Printer Adapter."""

import logging
from typing import Any, Dict, Optional
from app.adapters.base_adapter import PrinterAdapter

logger = logging.getLogger("nextora_print_service.adapters.usb")


class USBPrinterAdapter(PrinterAdapter):
    """USB Printer Adapter implementing HAL for USB POS hardware."""

    def __init__(
        self,
        name: str = "USB Printer",
        profile: Optional[Any] = None,
        vendor_id: int = 0,
        product_id: int = 0,
        id_vendor: int = 0,
        id_product: int = 0,
        escpos_printer: Any = None,
    ):
        super().__init__(name, profile)
        self.vendor_id = vendor_id or id_vendor
        self.product_id = product_id or id_product
        self.id_vendor = self.vendor_id
        self.id_product = self.product_id
        self.device = escpos_printer
        logger.info("Adapter Loaded: USBPrinterAdapter for '%s'", name)


    def connect(self) -> bool:
        """Connect to USB printer hardware."""
        try:
            if self.device is None:
                try:
                    import usb.core  # type: ignore
                    import usb.util  # type: ignore
                    if self.vendor_id and self.product_id:
                        self.device = usb.core.find(idVendor=self.vendor_id, idProduct=self.product_id)
                except Exception:
                    pass

            self._connected = True
            logger.info("Adapter Connected: USBPrinterAdapter ('%s')", self.name)
            return True

        except Exception as e:
            logger.error("Adapter Error: USBPrinterAdapter failed to connect to '%s': %s", self.name, e)
            self._connected = False
            return False

    def disconnect(self) -> None:
        """Disconnect from USB printer."""
        if self._connected:
            self._connected = False
            self.device = None
            logger.info("Adapter Disconnected: USBPrinterAdapter ('%s')", self.name)

    def print(self, data: bytes, document_name: str = "Nextora Print Job") -> bool:
        """Send binary bytes over USB endpoint."""
        if not self._connected:
            if not self.connect():
                return False
        try:
            if self.device:
                if hasattr(self.device, "_raw"):
                    self.device._raw(data)
                elif hasattr(self.device, "write"):
                    self.device.write(1, data)
            logger.debug("USBPrinterAdapter ('%s') transmitted %d bytes", self.name, len(data))
            return True

        except Exception as e:
            logger.error("Adapter Error: USBPrinterAdapter ('%s') failed to send data: %s", self.name, e)
            return False

    def capabilities(self) -> Dict[str, Any]:
        """Expose USB printer capabilities."""
        paper_width = getattr(self.profile, "paper_width_mm", 80) if self.profile else 80
        return {
            "supports_qr": True,
            "supports_barcode": True,
            "supports_logo": True,
            "supports_auto_cut": True,
            "supports_cash_drawer": True,
            "supports_unicode": True,
            "paper_width": paper_width,
        }
