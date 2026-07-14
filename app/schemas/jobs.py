"""Pydantic schemas for Print Jobs REST API."""

from typing import Any, Dict, Optional
from app.utils.compat import BaseModel, Field


class PrintJobSubmitRequest(BaseModel):
    """Schema for submitting a new print job."""
    printer_name: str = Field(...)
    job_type: str = Field(default="receipt")
    payload: Dict[str, Any] = Field(default_factory=dict)


class PrintJobResponse(BaseModel):
    """Schema representing a print job status response."""
    job_id: str = Field(...)
    printer_name: str = Field(...)
    job_type: str = Field(...)
    status: str = Field(...)
    created_at: str = Field(...)
    updated_at: str = Field(...)


class PrintJobCancelResponse(BaseModel):
    """Schema representing a job cancellation response."""
    job_id: str = Field(...)
    cancelled: bool = Field(...)
    message: str = Field(...)
