"""Nextora Print Engine Desktop Management Application (Phase 9).

Native Windows desktop console communicating strictly over REST APIs (http://127.0.0.1:9100).
Never accesses the backend database or printer hardware directly.
"""

from app.gui.api_client import NextoraApiClient
from app.gui.notifications import NotificationManager
from app.gui.tray import SystemTrayManager

__all__ = [
    "NextoraApiClient",
    "NotificationManager",
    "SystemTrayManager",
]
