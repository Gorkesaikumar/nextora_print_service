"""Centralized Printer Classification Engine for Nextora Print Service.

Every discovered printer is classified by:
- Connection type: USB, Bluetooth, Network, Shared, Serial, Virtual, Unknown, Test
- Physical flag: is_physical, is_virtual, is_test
- Capability: THERMAL_RECEIPT, DOCUMENT, LABEL, VIRTUAL, UNKNOWN

This is the SINGLE source of truth for all printer classification logic.
Do NOT scatter printer-name checks across multiple files.
"""

import logging
import re
from dataclasses import dataclass
from typing import Optional, Set

logger = logging.getLogger("nextora_print_service.services.printer_classifier")


# ── Known virtual printer patterns ───────────────────────────────────────────

_VIRTUAL_PRINTER_NAMES: Set[str] = {
    "microsoft print to pdf",
    "microsoft xps document writer",
    "fax",
    "send to onenote",
    "onenote for windows 10",
    "onenote desktop",
    "onenote",
    "microsoft print to pdf (redirected)",
    "microsoft xps document writer (redirected)",
    "virtual print class driver",
    "pdf creator",
    "xps document writer",
    "microsoft software printer driver",
}

# Keywords that appear in virtual printer names (substring match)
_VIRTUAL_NAME_KEYWORDS = (
    "onenote", "fax", "xps document writer",
    "virtual print", "software printer driver",
)

_VIRTUAL_PORT_PREFIXES = (
    "FILE:", "PORTPROMPT:", "SHRFAX:", "NUL:",
)

_VIRTUAL_PORT_KEYWORDS = (
    "PDF", "XPS", "ONENOTE", "FAX", "NUL", "FILE:", "PORTPROMPT:", "SHRFAX:",
)

_VIRTUAL_DRIVER_KEYWORDS = (
    "pdf", "xps", "onenote", "fax", "virtual",
    "document writer", "microsoft print", "microsoft xps",
)

# ── Known test/mock printer names (configurable registry) ────────────────────

_DEFAULT_TEST_PRINTER_NAMES: Set[str] = {
    "offline_pos",
    "pos_offline_test",
    "pos_test_printer",
    "paper_out_pos",
}

_TEST_NAME_KEYWORDS = (
    "_test", "test_", "mock", "fake", "dummy",
)

# ── Known thermal receipt printer patterns ────────────────────────────────────

# Specific model patterns (high confidence)
_THERMAL_MODEL_PATTERNS = (
    "tm-t", "tm-t88", "tm-t20", "tm-t70", "tm-t90", "tm-t100", "tm-t200",
    "tm-t300", "tm-t500", "tm-t700", "tm-t800", "tm-t900",
    "bixolon", "srp-", "star", "tsp", "sp-", "rp-",
    "posbox", "citizen", "cbm", "gprinter", "elon",
    "escpos", "esc/pos",
)

# General keywords (medium confidence, require driver or port context)
_THERMAL_CONTEXT_KEYWORDS = (
    "thermal", "receipt", "80mm", "58mm", "76mm",
)

_THERMAL_DRIVER_KEYWORDS = (
    "pos", "receipt", "thermal", "escpos", "esc/pos",
    "bixolon", "star", "citizen", "epson",
)

# ── Serial / Parallel / Vendor-specific port patterns ────────────────────────

_SERIAL_PORT_PATTERN = re.compile(r"^COM\d+$", re.IGNORECASE)
_PARALLEL_PORT_PATTERN = re.compile(r"^LPT\d+$", re.IGNORECASE)
_VENDOR_LOCAL_PORT_PATTERN = re.compile(r"^CP\d+$", re.IGNORECASE)

# ── USB port patterns ────────────────────────────────────────────────────────

_USB_PORT_PATTERN = re.compile(r"^USB\d{3}$", re.IGNORECASE)

# ── Bluetooth patterns ───────────────────────────────────────────────────────

_BLUETOOTH_PORT_KEYWORDS = ("BTH", "BLUETOOTH", "BT_SPP", "RFCOMM", "BTHENUM")
_BLUETOOTH_NAME_KEYWORDS = ("bluetooth", "bt_", "bth", "wireless")

# ── Network port patterns ────────────────────────────────────────────────────

_NETWORK_IP_PATTERN = re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}")
_NETWORK_PORT_KEYWORDS = ("IP_", "TCP", "WSD", "NETWORK")


@dataclass
class PrinterClassification:
    """Result of classifying a printer. Invariants enforced:
    - If connection_type == "Virtual" then is_virtual=True, is_physical=False
    - If is_virtual == True then is_physical == False
    - A printer cannot be both is_virtual=True and is_physical=True
    """
    connection_type: str
    is_physical: bool
    is_virtual: bool
    is_test: bool
    printer_capability: str
    confidence: str
    classification_notes: str


class PrinterClassifier:
    """Centralized engine for classifying discovered Windows printers.

    This is the SINGLE source of truth. Every component must call
    PrinterClassifier.classify() instead of doing its own checks.
    """

    # Configurable test printer names (set at runtime via config)
    _configured_test_names: Set[str] = set(_DEFAULT_TEST_PRINTER_NAMES)

    @classmethod
    def set_test_printer_names(cls, names: Set[str]) -> None:
        """Configure the explicit test printer registry from application config."""
        cls._configured_test_names = {n.lower().strip() for n in names}
        logger.info("Test printer registry updated: %d names configured", len(cls._configured_test_names))

    @classmethod
    def classify(
        cls,
        printer_name: str,
        driver_name: str = "",
        port_name: str = "",
        attributes: int = 0,
        location: str = "",
        comment: str = "",
    ) -> PrinterClassification:
        """Classify a printer based on all available metadata.

        Classification flow (in order):
        1. TEST detection (configurable registry + keyword fallback)
        2. VIRTUAL detection (name, port, driver signals)
        3. SHARED detection (attribute flag or UNC path)
        4. Connection type (USB / Bluetooth / Network / Serial / Parallel / Local / Unknown)
        5. Capability detection (thermal receipt / label / document / unknown)
        6. Confidence assessment

        INVARIANTS enforced:
        - connection_type == "Virtual" => is_virtual=True, is_physical=False
        - is_virtual == True => is_physical == False
        - is_test == True => is_virtual=False, is_physical=False
        """
        name_lower = (printer_name or "").strip().lower()
        driver_lower = (driver_name or "").strip().lower()
        port_upper = (port_name or "").strip().upper()
        loc_upper = (location or "").strip().upper()

        notes: list[str] = []

        # ── Step 1: TEST printer detection ───────────────────────────────
        if cls._is_test_printer(name_lower):
            notes.append("Matched test printer (configurable registry)")
            return PrinterClassification(
                connection_type="TEST", is_physical=False, is_virtual=False,
                is_test=True, printer_capability="UNKNOWN", confidence="HIGH",
                classification_notes="; ".join(notes),
            )

        # ── Step 2: VIRTUAL printer detection ────────────────────────────
        if cls._is_virtual_printer(name_lower, driver_lower, port_upper):
            notes.append("Matched virtual printer")
            return PrinterClassification(
                connection_type="Virtual", is_physical=False, is_virtual=True,
                is_test=False, printer_capability="VIRTUAL", confidence="HIGH",
                classification_notes="; ".join(notes),
            )

        # ── Step 3: SHARED printer detection ─────────────────────────────
        is_shared = bool(attributes & 0x0008) or port_upper.startswith("\\\\")
        if is_shared:
            notes.append("Shared attribute or UNC path")
            connection_type = "Shared"
        else:
            connection_type = None

        # ── Step 4: Connection type classification ────────────────────────
        if not connection_type:
            connection_type, conn_note = cls._classify_connection(
                port_upper, loc_upper, name_lower, driver_lower
            )
            if conn_note:
                notes.append(conn_note)

        # ── Step 5: Physical flag (post-connection) ──────────────────────
        is_physical = connection_type in ("USB", "Bluetooth", "Network", "Shared", "Serial", "Parallel", "Local")

        # ── Step 6: Capability detection ──────────────────────────────────
        capability, cap_note = cls._determine_capability(
            name_lower, driver_lower, port_upper, connection_type
        )
        if cap_note:
            notes.append(cap_note)

        # ── Step 7: Confidence ────────────────────────────────────────────
        if connection_type == "Unknown":
            confidence = "LOW"
        elif capability == "UNKNOWN":
            confidence = "MEDIUM"
        else:
            confidence = "HIGH"

        return PrinterClassification(
            connection_type=connection_type,
            is_physical=is_physical,
            is_virtual=False,
            is_test=False,
            printer_capability=capability,
            confidence=confidence,
            classification_notes="; ".join(notes) if notes else "No classification notes",
        )

    # ── TEST printer detection ───────────────────────────────────────────────

    @classmethod
    def _is_test_printer(cls, name_lower: str) -> bool:
        """Detect test/mock printers using configurable registry + keyword fallback."""
        # 1. Check explicit configurable registry
        if name_lower in cls._configured_test_names:
            return True
        # 2. Fallback: keyword-based detection
        for keyword in _TEST_NAME_KEYWORDS:
            if keyword in name_lower:
                logger.debug("Test printer detected by keyword '%s': %s", keyword, name_lower)
                return True
        return False

    # ── VIRTUAL printer detection ────────────────────────────────────────────

    @classmethod
    def _is_virtual_printer(
        cls, name_lower: str, driver_lower: str, port_upper: str
    ) -> bool:
        """Detect virtual/software printers using multiple signals."""
        # 1. Exact name match against known virtual names
        if name_lower in _VIRTUAL_PRINTER_NAMES:
            return True

        # 2. Substring match on printer name for common virtual patterns
        for keyword in _VIRTUAL_NAME_KEYWORDS:
            if keyword in name_lower:
                return True

        # 3. Port name virtual patterns
        for prefix in _VIRTUAL_PORT_PREFIXES:
            if port_upper.startswith(prefix):
                return True
        for keyword in _VIRTUAL_PORT_KEYWORDS:
            if keyword in port_upper:
                return True

        # 4. Driver name virtual patterns
        for keyword in _VIRTUAL_DRIVER_KEYWORDS:
            if keyword in driver_lower:
                return True

        return False

    # ── Connection type classification ────────────────────────────────────────

    @classmethod
    def _classify_connection(
        cls, port_upper: str, loc_upper: str, name_lower: str, driver_lower: str
    ) -> tuple[str, str]:
        """Classify connection type from port, location, name, and driver."""
        # USB
        if _USB_PORT_PATTERN.match(port_upper):
            return "USB", f"USB port: {port_upper}"

        # Bluetooth (port name or name/driver hints)
        for kw in _BLUETOOTH_PORT_KEYWORDS:
            if kw in port_upper or kw in loc_upper:
                return "Bluetooth", f"Bluetooth port: {port_upper}"
        for kw in _BLUETOOTH_NAME_KEYWORDS:
            if kw in name_lower or kw in driver_lower:
                return "Bluetooth", f"Bluetooth hint in name/driver"

        # Network (IP, TCP/IP, WSD, UNC)
        if _NETWORK_IP_PATTERN.match(port_upper):
            return "Network", f"Network IP port: {port_upper}"
        for kw in _NETWORK_PORT_KEYWORDS:
            if kw in port_upper:
                return "Network", f"Network port keyword: {port_upper}"

        # Serial (COM ports)
        if _SERIAL_PORT_PATTERN.match(port_upper):
            return "Serial", f"Serial port: {port_upper}"

        # Parallel (LPT ports)
        if _PARALLEL_PORT_PATTERN.match(port_upper):
            return "Parallel", f"Parallel port: {port_upper}"

        # Vendor-specific local ports (CP001, CP002, etc.)
        if _VENDOR_LOCAL_PORT_PATTERN.match(port_upper):
            return "Local", f"Vendor-specific local port: {port_upper}"

        # UNC path shared
        if port_upper.startswith("\\\\"):
            return "Shared", f"UNC path: {port_upper}"

        # Unknown
        return "Unknown", f"Unrecognized port: {port_upper}"

    # ── Capability detection ──────────────────────────────────────────────────

    @classmethod
    def _determine_capability(
        cls, name_lower: str, driver_lower: str, port_upper: str, connection_type: str
    ) -> tuple[str, str]:
        """Determine printer capability from name, driver, and connection context."""
        # 1. High-confidence: specific thermal receipt model patterns
        for pattern in _THERMAL_MODEL_PATTERNS:
            if pattern in name_lower:
                return "THERMAL_RECEIPT", f"Thermal model pattern: {pattern}"
            if pattern in driver_lower:
                return "THERMAL_RECEIPT", f"Thermal driver pattern: {pattern}"

        # 2. Context keywords: thermal/receipt in name + physical connection
        if connection_type in ("USB", "Bluetooth", "Serial", "Network"):
            for kw in _THERMAL_CONTEXT_KEYWORDS:
                if kw in name_lower:
                    return "THERMAL_RECEIPT", f"Thermal context keyword: {kw}"

        # 3. Driver-level thermal hints
        for kw in _THERMAL_DRIVER_KEYWORDS:
            if kw in driver_lower:
                return "THERMAL_RECEIPT", f"Thermal driver keyword: {kw}"

        # 4. Label printers
        label_keywords = ("label", "zebra", "dymo", "labelwriter", "barcode")
        for kw in label_keywords:
            if kw in name_lower or kw in driver_lower:
                return "LABEL", f"Label keyword: {kw}"

        return "UNKNOWN", ""

    # ── Legacy compatibility ──────────────────────────────────────────────────

    @staticmethod
    def classify_connection_type(port_name: str, attributes: int = 0, location: str = "") -> str:
        """Legacy method. Use classify() instead."""
        result = PrinterClassifier.classify(
            printer_name="", driver_name="", port_name=port_name,
            attributes=attributes, location=location,
        )
        return result.connection_type
