"""Configuration management for Nextora Print Service.

Loads and validates configuration from config.json and environment variables.
Supports Application Settings, Logging Settings, and Printer Settings Placeholders.
"""

import json
import os
from typing import Any, Dict, Optional
from app.utils.compat import BaseModel, Field


class LoggingSettings(BaseModel):
    """Configuration settings for application logging."""
    level: str = Field(default="INFO", description="Log level: INFO, WARNING, ERROR, DEBUG")
    log_dir: str = Field(default="logs", description="Directory where log files are stored")
    max_bytes: int = Field(default=10485760, description="Max log file size before rotation (10MB)")
    backup_count: int = Field(default=5, description="Number of rotated log files to retain")


class AppSettings(BaseModel):
    """Core application settings."""
    service_name: str = Field(default="Nextora Print Service", description="Application name")
    service_port: int = Field(default=8989, description="REST API port")
    host: str = Field(default="127.0.0.1", description="Bind host address")
    localhost_only: bool = Field(default=True, description="Strictly restrict requests to localhost")
    start_with_windows: bool = Field(default=False, description="Autostart service on Windows logon")


class PrinterSettingsPlaceholder(BaseModel):
    """Placeholder configuration for hardware printer adapters (ESC/POS, RAW, LAN)."""
    default_printer: Optional[str] = Field(default=None, description="Default assigned printer profile name")
    auto_detect_usb: bool = Field(default=True, description="Enable automatic discovery of USB ESC/POS printers")
    default_paper_width_mm: int = Field(default=80, description="Default paper width (80mm or 58mm)")
    hardware_poll_interval_sec: int = Field(default=30, description="Interval for hardware diagnostic polling")


class DatabaseSettings(BaseModel):
    """Configuration settings for database storage."""
    path: Optional[str] = Field(default=None, description="SQLite database file path")
    url: Optional[str] = Field(default=None, description="Database URL")


class ServiceConfiguration(BaseModel):
    """Root configuration object encapsulating App, Logging, and Printer settings."""
    app: AppSettings = Field(default_factory=AppSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    printer: PrinterSettingsPlaceholder = Field(default_factory=PrinterSettingsPlaceholder)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)


class ConfigurationLoader:

    """Loads configuration from config.json with environment variable overrides."""

    @classmethod
    def load(cls, config_path: str = "config.json") -> ServiceConfiguration:
        config_data: Dict[str, Any] = {}
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config_data = json.load(f)
            except Exception as exc:
                print(f"[WARNING] Failed to parse {config_path}: {exc}. Using default configuration.")

        app_dict = config_data.get("app", {})
        logging_dict = config_data.get("logging", {})
        printer_dict = config_data.get("printer", {})
        database_dict = config_data.get("database", {})

        # Environment variable overrides
        if os.getenv("NEXTORA_PORT"):
            app_dict["service_port"] = int(os.environ["NEXTORA_PORT"])
        if os.getenv("NEXTORA_LOG_LEVEL"):
            logging_dict["level"] = os.environ["NEXTORA_LOG_LEVEL"]

        return ServiceConfiguration(
            app=AppSettings(**app_dict),
            logging=LoggingSettings(**logging_dict),
            printer=PrinterSettingsPlaceholder(**printer_dict),
            database=DatabaseSettings(**database_dict),
        )

