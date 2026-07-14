"""Windows RAW adapter compatibility module."""

from app.adapters.windows_spooler_adapter import WindowsSpoolerAdapter

WindowsRawAdapter = WindowsSpoolerAdapter

__all__ = ["WindowsSpoolerAdapter", "WindowsRawAdapter"]
