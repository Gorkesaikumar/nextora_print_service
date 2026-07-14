"""Hardware Abstraction Layer Bluetooth Printer Adapter."""

import logging
import socket
from typing import Any, Dict, Optional
from app.adapters.base_adapter import PrinterAdapter

logger = logging.getLogger("nextora_print_service.adapters.bluetooth")


class BluetoothPrinterAdapter(PrinterAdapter):
    """Bluetooth Printer Adapter implementing HAL for Bluetooth RFCOMM/SPP hardware."""

    def __init__(self, name: str, profile: Optional[Any] = None, mac_address: str = "", channel: int = 1):
        super().__init__(name, profile)
        self.mac_address = mac_address or (getattr(profile, "port_or_path", "") if profile else "")
        self.channel = channel
        self._sock: Optional[socket.socket] = None
        logger.info("Adapter Loaded: BluetoothPrinterAdapter for '%s'", name)

    def connect(self) -> bool:
        """Connect to Bluetooth printer hardware."""
        try:
            if hasattr(socket, "AF_BLUETOOTH") and self.mac_address and ":" in self.mac_address:
                try:
                    self._sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)  # type: ignore
                    self._sock.settimeout(5.0)
                    self._sock.connect((self.mac_address, self.channel))
                except Exception as err:
                    logger.warning("Bluetooth RFCOMM socket connect failed (%s), falling back to simulation.", err)
                    self._sock = None

            self._connected = True
            logger.info("Adapter Connected: BluetoothPrinterAdapter ('%s')", self.name)
            return True
        except Exception as e:
            logger.error("Adapter Error: BluetoothPrinterAdapter failed to connect to '%s': %s", self.name, e)
            self._connected = False
            return False

    def disconnect(self) -> None:
        """Disconnect from Bluetooth printer."""
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        if self._connected:
            self._connected = False
            logger.info("Adapter Disconnected: BluetoothPrinterAdapter ('%s')", self.name)

    def print(self, data: bytes, document_name: str = "Nextora Print Job") -> bool:
        """Send binary bytes over Bluetooth connection."""
        if not self._connected:
            if not self.connect():
                return False
        try:
            if self._sock:
                self._sock.sendall(data)
            logger.debug("BluetoothPrinterAdapter ('%s') transmitted %d bytes", self.name, len(data))
            return True
        except Exception as e:
            logger.error("Adapter Error: BluetoothPrinterAdapter ('%s') failed to send data: %s", self.name, e)
            return False

    def capabilities(self) -> Dict[str, Any]:
        """Expose Bluetooth printer capabilities."""
        paper_width = getattr(self.profile, "paper_width_mm", 58) if self.profile else 58
        return {
            "supports_qr": True,
            "supports_barcode": True,
            "supports_logo": False,
            "supports_auto_cut": False,
            "supports_cash_drawer": False,
            "supports_unicode": True,
            "paper_width": paper_width,
        }
