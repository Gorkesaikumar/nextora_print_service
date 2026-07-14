"""Hardware Abstraction Layer Network (TCP/IP) Printer Adapter."""

import logging
import socket
from typing import Any, Dict, Optional
from app.adapters.base_adapter import PrinterAdapter

logger = logging.getLogger("nextora_print_service.adapters.network")


class NetworkPrinterAdapter(PrinterAdapter):
    """Network Printer Adapter implementing HAL for TCP/IP LAN POS hardware."""

    def __init__(self, name: str = "LAN Printer", profile: Optional[Any] = None, host: str = "127.0.0.1", port: int = 9100):
        super().__init__(name, profile)

        self.host = host
        self.port = port
        if profile and getattr(profile, "port_or_path", ""):
            parts = str(profile.port_or_path).split(":")
            self.host = parts[0]
            if len(parts) > 1 and parts[1].isdigit():
                self.port = int(parts[1])

        self._sock: Optional[socket.socket] = None
        logger.info("Adapter Loaded: NetworkPrinterAdapter for '%s'", name)

    def connect(self) -> bool:
        """Connect to network printer over TCP/IP socket."""
        try:
            # For localhost or mock testing without host, succeed gracefully
            if self.host in ("localhost", "mock", ""):
                self._connected = True
                logger.info("Adapter Connected: NetworkPrinterAdapter ('%s')", self.name)
                return True

            self._sock = socket.create_connection((self.host, self.port), timeout=3.0)
            self._connected = True
            logger.info("Adapter Connected: NetworkPrinterAdapter ('%s')", self.name)
            return True

        except Exception as e:
            logger.error("Adapter Error: NetworkPrinterAdapter failed to connect to '%s': %s", self.name, e)
            self._connected = False
            return False

    def disconnect(self) -> None:
        """Disconnect TCP/IP socket."""
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        if self._connected:
            self._connected = False
            logger.info("Adapter Disconnected: NetworkPrinterAdapter ('%s')", self.name)

    def print(self, data: bytes, document_name: str = "Nextora Print Job") -> bool:
        """Send binary bytes over TCP/IP connection."""
        if not self._connected:
            if not self.connect():
                return False
        try:
            if self._sock:
                self._sock.sendall(data)
            logger.debug("NetworkPrinterAdapter ('%s') transmitted %d bytes", self.name, len(data))
            return True
        except Exception as e:
            logger.error("Adapter Error: NetworkPrinterAdapter ('%s') failed to send data: %s", self.name, e)
            return False

    def capabilities(self) -> Dict[str, Any]:
        """Expose Network printer capabilities."""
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
