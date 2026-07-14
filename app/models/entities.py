"""Database entities and domain models for Nextora Print Service."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from app.utils.compat import BaseModel, Field


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# --- Domain Models / Entities ---

class PrinterProfileModel(BaseModel):
    name: str = Field(..., description="Unique profile identifier")
    display_name: str = Field(..., description="Human readable name")
    printer_type: str = Field(default="windows_raw")
    port_or_path: str = Field(default="")
    paper_width_mm: int = Field(default=80)
    is_default: bool = Field(default=False)
    metadata_json: str = Field(default="{}")
    created_at: str = Field(default_factory=_now_utc_iso)
    updated_at: str = Field(default_factory=_now_utc_iso)


class DiscoveredPrinterModel(BaseModel):
    """Model representing an installed Windows printer discovered on the host system."""
    id: Optional[int] = Field(default=None, description="Primary key id")
    printer_name: str = Field(..., description="Installed Windows printer queue name")
    driver_name: str = Field(default="", description="Windows driver name")
    port_name: str = Field(default="", description="Port or path name (e.g. USB001, IP_...)")
    connection_type: str = Field(default="Unknown", description="USB, Bluetooth, Network, Shared, Virtual, Unknown, Test")
    status: str = Field(default="Available", description="Available, Offline, Paused, Error, Unknown")
    is_default: bool = Field(default=False, description="Whether this is Windows default printer")
    is_online: bool = Field(default=True, description="Whether printer is online and accessible")
    is_shared: bool = Field(default=False, description="Whether printer is shared on LAN")
    is_physical: bool = Field(default=True, description="True for USB, Bluetooth, Network, Shared printers")
    is_virtual: bool = Field(default=False, description="True for virtual/software printers (PDF, XPS, OneNote)")
    is_test: bool = Field(default=False, description="True for test/mock/development printers")
    is_discovered: bool = Field(default=True, description="True if printer was found in current Windows scan")
    printer_capability: str = Field(default="UNKNOWN", description="THERMAL_RECEIPT, STANDARD_DOCUMENT, LABEL, UNKNOWN")
    attributes: int = Field(default=0, description="Raw Windows PRINTER_INFO attribute mask")
    location: str = Field(default="", description="Windows printer location field")
    comment: str = Field(default="", description="Windows printer comment field")
    diagnostic_message: str = Field(default="Printer is online and ready", description="Human readable diagnostic status")
    classification_notes: str = Field(default="", description="Classification engine explanation")
    last_seen: str = Field(default_factory=_now_utc_iso)
    created_at: str = Field(default_factory=_now_utc_iso)
    updated_at: str = Field(default_factory=_now_utc_iso)


class AppSettingModel(BaseModel):
    key: str = Field(...)
    value: str = Field(...)
    description: str = Field(default="")
    updated_at: str = Field(default_factory=_now_utc_iso)


class PrintJobModel(BaseModel):
    job_id: str = Field(...)
    job_type: str = Field(default="receipt")
    printer_name: str = Field(default="")
    status: str = Field(default="created")
    priority: str = Field(default="Medium")
    copies: int = Field(default=1)
    retry_count: int = Field(default=0)
    max_retries: int = Field(default=3)
    error_message: str = Field(default="")
    duration_ms: int = Field(default=0)
    payload_json: str = Field(default="{}")
    created_at: str = Field(default_factory=_now_utc_iso)
    started_at: str = Field(default="")
    finished_at: str = Field(default="")
    scheduled_for: str = Field(default="")
    updated_at: str = Field(default_factory=_now_utc_iso)

    @property
    def printer(self) -> str:
        return self.printer_name

    @property
    def receipt_type(self) -> str:
        return self.job_type

    @property
    def created_time(self) -> str:
        return self.created_at

    @property
    def started_time(self) -> str:
        return self.started_at

    @property
    def finished_time(self) -> str:
        return self.finished_at

    @property
    def duration(self) -> str:
        return f"{self.duration_ms / 1000.0:.1f}s"



class PrintHistoryModel(BaseModel):
    id: Optional[int] = Field(default=None)
    job_id: str = Field(...)
    printer_name: str = Field(default="")
    status: str = Field(default="completed")
    printed_at: str = Field(default_factory=_now_utc_iso)
    duration_ms: int = Field(default=0)
    details_json: str = Field(default="{}")


class ErrorLogModel(BaseModel):
    id: Optional[int] = Field(default=None)
    timestamp: str = Field(default_factory=_now_utc_iso)
    error_type: str = Field(default="GENERAL")
    message: str = Field(...)
    stack_trace: str = Field(default="")
    context_json: str = Field(default="{}")


class ApplicationLogModel(BaseModel):
    id: Optional[int] = Field(default=None)
    timestamp: str = Field(default_factory=_now_utc_iso)
    level: str = Field(default="INFO")
    logger_name: str = Field(default="nextora_print_service")
    message: str = Field(...)
    details_json: str = Field(default="{}")
