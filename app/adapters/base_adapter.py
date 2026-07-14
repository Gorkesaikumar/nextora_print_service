"""Hardware Abstraction Layer (HAL) base printer adapter."""

import abc
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("nextora_print_service.adapters.base")


class PrinterAdapter(abc.ABC):
    """Abstract PrinterAdapter defining the Hardware Abstraction Layer interface across all printer hardware."""

    def __init__(self, name: str, profile: Optional[Any] = None):
        self.name = name
        self.profile = profile
        self._connected: bool = False

    @abc.abstractmethod
    def connect(self) -> bool:
        """Establish a connection to the hardware printer."""
        raise NotImplementedError

    @abc.abstractmethod
    def disconnect(self) -> None:
        """Close any active connection to the hardware printer."""
        raise NotImplementedError

    @abc.abstractmethod
    def print(self, data: bytes, document_name: str = "Nextora Print Job") -> bool:
        """Send raw binary bytes to the printer."""
        raise NotImplementedError

    def status(self) -> Dict[str, Any]:
        """Retrieve current printer hardware status."""
        return {
            "name": self.name,
            "connected": self._connected,
            "state": "ready" if self._connected else "offline",
        }

    def validate(self) -> bool:
        """Validate whether the printer is reachable and ready."""
        try:
            connected = self.connect()
            if connected:
                self.disconnect()
            return connected
        except Exception as e:
            logger.warning("Validation failed for printer '%s': %s", self.name, e)
            return False

    def test(self) -> bool:
        """Send a diagnostic test feed/print to verify hardware communication."""
        try:
            connected = self.connect()
            if not connected:
                return False
            # ESC @ (init) + test line + LF
            test_bytes = b"\x1b@Nextora HAL Test\n\n"
            res = self.print(test_bytes, document_name="Nextora HAL Test")
            self.disconnect()
            return res
        except Exception as e:
            logger.warning("Test print failed for printer '%s': %s", self.name, e)
            return False

    def capabilities(self) -> Dict[str, Any]:
        """Expose standard hardware capabilities supported by this printer/adapter."""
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

    # Backward compatibility aliases for existing code calling open/close/print_raw
    def open(self) -> bool:
        return self.connect()

    def close(self) -> None:
        return self.disconnect()

    def print_raw(self, data: bytes, document_name: str = "Nextora Print Job") -> bool:
        return self.print(data, document_name=document_name)

    def is_connected(self) -> bool:
        return self._connected

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()
