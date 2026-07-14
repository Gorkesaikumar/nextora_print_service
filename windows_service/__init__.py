"""Nextora Print Service — Windows Service package.

Provides:
- service.py     — pywin32 Windows Service host
- event_log.py   — Windows Event Log integration
- recovery.py    — Crash recovery configuration (sc.exe failure)
- watchdog.py    — Health polling watchdog writing status flags
"""

from windows_service.event_log import NextoraEventLog, event_log
from windows_service.recovery import configure_recovery, enable_failure_flag
from windows_service.watchdog import ServiceWatchdog

__all__ = [
    "NextoraEventLog",
    "event_log",
    "configure_recovery",
    "enable_failure_flag",
    "ServiceWatchdog",
]
