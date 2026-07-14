"""Nextora Print Engine Desktop Application Notification Manager."""

import logging
from typing import Callable, List, Optional

logger = logging.getLogger("nextora_print_service.gui.notifications")


class NotificationManager:
    """Manages system desktop notifications for Nextora Print Engine events."""

    def __init__(self, tray_icon: Optional[Any] = None, callback: Optional[Callable[[str, str], None]] = None):
        self.tray_icon = tray_icon
        self.callback = callback
        self.history: List[dict] = []

    def notify(self, title: str, message: str) -> None:
        """Display a Windows desktop notification."""
        self.history.append({"title": title, "message": message})
        logger.info("Notification [%s]: %s", title, message)

        if self.callback:
            try:
                self.callback(title, message)
            except Exception as e:
                logger.debug("Notification callback failed: %s", e)

        if self.tray_icon and hasattr(self.tray_icon, "notify"):
            try:
                self.tray_icon.notify(message, title)
            except Exception as e:
                logger.debug("Tray notification failed: %s", e)

    def printer_connected(self, printer_name: str) -> None:
        self.notify("Printer Connected", f"Printer '{printer_name}' is online and ready.")

    def printer_disconnected(self, printer_name: str) -> None:
        self.notify("Printer Disconnected", f"Printer '{printer_name}' went offline.")

    def print_success(self, job_id: str, printer_name: str) -> None:
        self.notify("Print Success", f"Print job {job_id} sent to '{printer_name}'.")

    def print_failed(self, job_id: str, printer_name: str, error: str) -> None:
        self.notify("Print Failed", f"Job {job_id} failed on '{printer_name}': {error}")

    def queue_full(self, count: int) -> None:
        self.notify("Queue Full", f"Print queue has reached high capacity ({count} jobs).")

    def update_available(self, version: str) -> None:
        self.notify("Update Available", f"Nextora Print Engine v{version} is available for download.")
