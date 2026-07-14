"""Centralized logging configuration for Nextora Print Service.

Configures console and rotating file handlers supporting INFO, WARNING, ERROR, and DEBUG levels.
Stores logs inside the logs/ directory.
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from app.config.settings import LoggingSettings


def setup_logging(logging_settings: LoggingSettings) -> logging.Logger:
    """Initialize centralized logging handlers and formatters."""
    log_dir = logging_settings.log_dir
    os.makedirs(log_dir, exist_ok=True)

    level_name = logging_settings.level.upper()
    log_level = getattr(logging, level_name, logging.INFO)

    logger = logging.getLogger("nextora_print_service")
    logger.setLevel(log_level)

    # Avoid duplicate handlers if setup_logging is called multiple times
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] [%(name)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # General rotating log file handler
    main_log_file = os.path.join(log_dir, "print_service.log")
    file_handler = RotatingFileHandler(
        main_log_file,
        maxBytes=logging_settings.max_bytes,
        backupCount=logging_settings.backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # Dedicated error log handler
    error_log_file = os.path.join(log_dir, "print_service_error.log")
    error_handler = RotatingFileHandler(
        error_log_file,
        maxBytes=logging_settings.max_bytes,
        backupCount=logging_settings.backup_count,
        encoding="utf-8",
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    logger.addHandler(error_handler)

    logger.info("Logging initialized at level %s inside %s/", level_name, log_dir)
    return logger
