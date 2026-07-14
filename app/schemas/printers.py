"""Pydantic schemas for Discovered Printers REST API."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.utils.compat import BaseModel, Field


class DiscoveredPrinterResponse(BaseModel):
    """Schema representing discovered Windows printer details."""
    id: Optional[int] = Field(default=None)
    printer_name: str = Field(...)
    driver_name: str = Field(default="")
    port_name: str = Field(default="")
    connection_type: str = Field(default="Unknown")
    status: str = Field(default="Available")
    is_default: bool = Field(default=False)
    is_online: bool = Field(default=True)
    is_shared: bool = Field(default=False)
    is_physical: bool = Field(default=True)
    is_virtual: bool = Field(default=False)
    is_test: bool = Field(default=False)
    is_discovered: bool = Field(default=True)
    printer_capability: str = Field(default="UNKNOWN")
    location: str = Field(default="")
    comment: str = Field(default="")
    diagnostic_message: str = Field(default="")
    classification_notes: str = Field(default="")
    last_seen: str = Field(default="")


class PrinterScanResponse(BaseModel):
    """Schema representing the summary of a printer discovery scan operation."""
    scanned_count: int = Field(default=0)
    printers: List[DiscoveredPrinterResponse] = Field(default_factory=list)
    timestamp: str = Field(...)


class PrinterSettingsModel(BaseModel):
    """Schema representing application printer settings."""
    default_printer: str = Field(default="", description="Default Printer queue name")
    receipt_width_mm: int = Field(default=80, description="Receipt Width: 58mm or 80mm")
    paper_type: str = Field(default="thermal", description="Paper Type")
    character_encoding: str = Field(default="utf-8", description="Character Encoding")
    auto_cut_supported: bool = Field(default=True, description="Auto Cut Supported")
    cash_drawer_supported: bool = Field(default=True, description="Cash Drawer Supported")
    logo_enabled: bool = Field(default=False, description="Logo Enabled")
    copies: int = Field(default=1, description="Copies")
    updated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class PrinterValidationResponse(BaseModel):
    """Schema representing printer readiness validation details."""
    printer_name: str = Field(default="")
    printer_exists: bool = Field(default=False)
    is_online: bool = Field(default=False)
    driver_installed: bool = Field(default=False)
    port_available: bool = Field(default=False)
    paper_available: bool = Field(default=True)
    ready_to_print: bool = Field(default=False)
    status: str = Field(default="Unknown")
    errors: List[str] = Field(default_factory=list)
    capabilities: Dict[str, Any] = Field(default_factory=dict)


class PrinterCapabilitiesResponse(BaseModel):
    """Schema representing discovered hardware capabilities of a printer."""
    printer_name: str = Field(default="")
    supports_escpos: bool = Field(default=True)
    supports_auto_cut: bool = Field(default=True)
    supports_cash_drawer: bool = Field(default=True)
    paper_width_mm: int = Field(default=80)
    driver_version: str = Field(default="")
    connection_type: str = Field(default="Unknown")


class TestPrintResponse(BaseModel):
    """Schema representing the outcome of a communication test print."""
    success: bool = Field(default=True)
    printer_name: str = Field(default="")
    driver_name: str = Field(default="")
    test_page_content: str = Field(default="")
    status: str = Field(default="SUCCESS")
    message: str = Field(default="")

