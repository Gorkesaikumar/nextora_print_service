"""API request/response Pydantic schemas for Nextora Print Service."""

from typing import Any, Dict, Optional
from app.utils.compat import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="Health status indicator")
    service: str = Field(default="Nextora Print Service")
    timestamp: str = Field(...)


class VersionResponse(BaseModel):
    version: str = Field(default="1.0.0")
    service: str = Field(default="Nextora Print Service")
    api_version: str = Field(default="v1")


class SystemStatusResponse(BaseModel):
    status: str = Field(default="running")
    database_connected: bool = Field(default=True)
    uptime_seconds: float = Field(default=0.0)
    service_name: str = Field(default="Nextora Print Service")
    port: int = Field(default=8989)
    localhost_only: bool = Field(default=True)
    details: Dict[str, Any] = Field(default_factory=dict)
