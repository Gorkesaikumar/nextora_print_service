"""Printer Monitor — tracks real-time status of each discovered printer."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("nextora_print_service.monitoring.printer_monitor")


class PrinterState(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    PAUSED = "PAUSED"
    BUSY = "BUSY"
    PAPER_OUT = "PAPER_OUT"
    DOOR_OPEN = "DOOR_OPEN"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"


@dataclass
class PrinterStatus:
    """Live status record for a single printer."""
    printer_name: str
    state: PrinterState = PrinterState.UNKNOWN
    message: str = ""
    last_checked: float = field(default_factory=time.time)
    consecutive_failures: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "printer_name": self.printer_name,
            "state": self.state.value,
            "message": self.message,
            "last_checked": self.last_checked,
            "last_checked_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.last_checked)),
            "consecutive_failures": self.consecutive_failures,
            "metadata": self.metadata,
        }


# Win32 printer status bit masks
_WIN32_STATUS_PAUSED = 0x00000001
_WIN32_STATUS_ERROR = 0x00000002
_WIN32_STATUS_PENDING_DELETION = 0x00000004
_WIN32_STATUS_PAPER_JAM = 0x00000008
_WIN32_STATUS_PAPER_OUT = 0x00000010
_WIN32_STATUS_MANUAL_FEED = 0x00000020
_WIN32_STATUS_PAPER_PROBLEM = 0x00000040
_WIN32_STATUS_OFFLINE = 0x00000080
_WIN32_STATUS_IO_ACTIVE = 0x00000100
_WIN32_STATUS_BUSY = 0x00000200
_WIN32_STATUS_OUTPUT_BIN_FULL = 0x00000800
_WIN32_STATUS_NOT_AVAILABLE = 0x00001000
_WIN32_STATUS_WAITING = 0x00002000
_WIN32_STATUS_DOOR_OPEN = 0x00400000


def _decode_win32_status(status_bits: int) -> PrinterState:
    if status_bits == 0:
        return PrinterState.ONLINE
    if status_bits & (_WIN32_STATUS_OFFLINE | _WIN32_STATUS_NOT_AVAILABLE):
        return PrinterState.OFFLINE
    if status_bits & (_WIN32_STATUS_PAPER_OUT | _WIN32_STATUS_PAPER_PROBLEM | _WIN32_STATUS_PAPER_JAM):
        return PrinterState.PAPER_OUT
    if status_bits & _WIN32_STATUS_DOOR_OPEN:
        return PrinterState.DOOR_OPEN
    if status_bits & _WIN32_STATUS_PAUSED:
        return PrinterState.PAUSED
    if status_bits & (_WIN32_STATUS_BUSY | _WIN32_STATUS_IO_ACTIVE):
        return PrinterState.BUSY
    if status_bits & _WIN32_STATUS_ERROR:
        return PrinterState.ERROR
    return PrinterState.ONLINE


class PrinterMonitor:
    """Continuously monitors the state of all installed Windows printers.

    Uses win32print when available; falls back to the discovery service.
    Fires `on_state_change` callback whenever a printer transitions state.
    """

    def __init__(
        self,
        check_interval_seconds: int = 30,
        discovery_service: Optional[Any] = None,
        on_state_change: Optional[Callable[[PrinterStatus], None]] = None,
    ):
        self.check_interval = check_interval_seconds
        self.discovery_service = discovery_service
        self.on_state_change = on_state_change or (lambda ps: None)

        self._lock = threading.Lock()
        self._printers: Dict[str, PrinterStatus] = {}
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="PrinterMonitor", daemon=True
        )
        self._thread.start()
        logger.info("PrinterMonitor started (interval=%ds)", self.check_interval)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    # ------------------------------------------------------------------
    # Public queries
    # ------------------------------------------------------------------

    def get_all(self) -> List[PrinterStatus]:
        with self._lock:
            return list(self._printers.values())

    def get_printer(self, name: str) -> Optional[PrinterStatus]:
        with self._lock:
            return self._printers.get(name)

    def get_offline_printers(self) -> List[PrinterStatus]:
        with self._lock:
            return [p for p in self._printers.values() if p.state == PrinterState.OFFLINE]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "printers": [p.to_dict() for p in self.get_all()],
            "total": len(self._printers),
            "online": sum(1 for p in self._printers.values() if p.state == PrinterState.ONLINE),
            "offline": sum(1 for p in self._printers.values() if p.state == PrinterState.OFFLINE),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self._poll_all_printers()
            self._stop_event.wait(self.check_interval)

    def _poll_all_printers(self) -> None:
        """Poll each printer using win32print if available, else discovery service."""
        import sys
        if sys.platform == "win32":
            self._poll_via_win32print()
        else:
            self._poll_via_discovery_service()

    def _poll_via_win32print(self) -> None:
        try:
            import win32print
            printers = win32print.EnumPrinters(
                win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            )
            for flags, desc, name, comment in printers:
                try:
                    h = win32print.OpenPrinter(name)
                    info = win32print.GetPrinter(h, 2)
                    win32print.ClosePrinter(h)
                    status_bits = info.get("Status", 0)
                    state = _decode_win32_status(status_bits)
                    self._record(name, state, f"Win32 status: 0x{status_bits:08X}", {"status_bits": status_bits})
                except Exception as exc:
                    self._record(name, PrinterState.UNKNOWN, f"Win32 query error: {exc}")
        except ImportError:
            self._poll_via_discovery_service()
        except Exception as exc:
            logger.debug("win32print poll error: %s", exc)

    def _poll_via_discovery_service(self) -> None:
        if not self.discovery_service:
            return
        try:
            printers = self.discovery_service.get_all_printers() or []
            for p in printers:
                name = getattr(p, "printer_name", str(p))
                is_online = getattr(p, "is_online", True)
                state = PrinterState.ONLINE if is_online else PrinterState.OFFLINE
                self._record(name, state, getattr(p, "diagnostic_message", ""))
        except Exception as exc:
            logger.debug("discovery_service poll error: %s", exc)

    def _record(self, name: str, state: PrinterState, message: str, metadata: Dict = None) -> None:
        with self._lock:
            prev = self._printers.get(name)
            prev_state = prev.state if prev else PrinterState.UNKNOWN
            consecutive = (prev.consecutive_failures + 1) if prev and state != PrinterState.ONLINE else 0
            status = PrinterStatus(
                printer_name=name,
                state=state,
                message=message,
                last_checked=time.time(),
                consecutive_failures=consecutive,
                metadata=metadata or {},
            )
            self._printers[name] = status

        if prev_state != state:
            logger.info("Printer state change [%s]: %s → %s", name, prev_state.value, state.value)
            try:
                self.on_state_change(status)
            except Exception as exc:
                logger.debug("on_state_change error: %s", exc)
