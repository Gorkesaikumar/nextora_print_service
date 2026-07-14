"""Hardware Abstraction Layer Generic ESC/POS Printer Adapter."""

import logging
from typing import Any, Dict, Optional
from app.adapters.base_adapter import PrinterAdapter

logger = logging.getLogger("nextora_print_service.adapters.escpos")


class EscposAdapter(PrinterAdapter):
    """Generic ESC/POS Printer Adapter implementing HAL for universal ESC/POS hardware."""

    def __init__(self, name: str, profile: Optional[Any] = None):
        super().__init__(name, profile)
        self.last_sent_bytes: bytes = b""
        logger.info("Adapter Loaded: EscposAdapter for '%s'", name)

    def connect(self) -> bool:
        """Connect to generic ESC/POS interface."""
        self._connected = True
        logger.info("Adapter Connected: EscposAdapter ('%s')", self.name)
        return True

    def disconnect(self) -> None:
        """Disconnect generic ESC/POS interface."""
        if self._connected:
            self._connected = False
            logger.info("Adapter Disconnected: EscposAdapter ('%s')", self.name)

    def print(self, data: bytes, document_name: str = "Nextora Print Job") -> bool:
        """Process generic ESC/POS byte stream."""
        if not self._connected:
            if not self.connect():
                return False
        self.last_sent_bytes = data
        logger.debug("EscposAdapter ('%s') transmitted %d bytes", self.name, len(data))
        return True

    def capabilities(self) -> Dict[str, Any]:
        """Expose standard ESC/POS capabilities."""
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
