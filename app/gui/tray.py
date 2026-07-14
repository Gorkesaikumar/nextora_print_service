"""Nextora Print Engine Desktop Application System Tray Manager."""

import logging
import threading
from typing import Callable, Optional

logger = logging.getLogger("nextora_print_service.gui.tray")


class SystemTrayManager:
    """System Tray icon and right-click menu manager."""

    def __init__(
        self,
        on_open_dashboard: Optional[Callable[[], None]] = None,
        on_printer_settings: Optional[Callable[[], None]] = None,
        on_print_test_page: Optional[Callable[[], None]] = None,
        on_restart_engine: Optional[Callable[[], None]] = None,
        on_view_queue: Optional[Callable[[], None]] = None,
        on_view_logs: Optional[Callable[[], None]] = None,
        on_about: Optional[Callable[[], None]] = None,
        on_exit: Optional[Callable[[], None]] = None,
    ):
        self.on_open_dashboard = on_open_dashboard
        self.on_printer_settings = on_printer_settings
        self.on_print_test_page = on_print_test_page
        self.on_restart_engine = on_restart_engine
        self.on_view_queue = on_view_queue
        self.on_view_logs = on_view_logs
        self.on_about = on_about
        self.on_exit = on_exit
        self.icon = None
        self._thread = None
        self._running = False

    def create_tray_image(self):
        """Create a default Nextora tray icon image using Pillow."""
        try:
            from PIL import Image, ImageDraw

            img = Image.new("RGB", (64, 64), color=(30, 41, 59))
            draw = ImageDraw.Draw(img)
            draw.rectangle([14, 14, 50, 50], fill=(59, 130, 246))
            draw.rectangle([22, 22, 42, 42], fill=(255, 255, 255))
            return img
        except ImportError:
            return None

    def start(self) -> bool:
        """Start system tray icon in background thread."""
        if self._running:
            return True
        try:
            import pystray
            from pystray import MenuItem as item

            image = self.create_tray_image()
            if image is None:
                logger.debug("Pillow not available, skipping native pystray icon creation")
                self._running = True
                return True

            menu = pystray.Menu(
                item("Open Dashboard", lambda icon, item: self._trigger(self.on_open_dashboard)),
                item("Printer Settings", lambda icon, item: self._trigger(self.on_printer_settings)),
                item("Print Test Page", lambda icon, item: self._trigger(self.on_print_test_page)),
                item("Restart Engine", lambda icon, item: self._trigger(self.on_restart_engine)),
                item("View Queue", lambda icon, item: self._trigger(self.on_view_queue)),
                item("View Logs", lambda icon, item: self._trigger(self.on_view_logs)),
                item("About", lambda icon, item: self._trigger(self.on_about)),
                pystray.Menu.SEPARATOR,
                item("Exit", lambda icon, item: self._trigger(self.on_exit)),
            )

            self.icon = pystray.Icon("NextoraPrintEngine", image, "Nextora Print Engine", menu)
            self._running = True

            self._thread = threading.Thread(target=self._run_icon, daemon=True)
            self._thread.start()
            logger.info("System Tray Manager started")
            return True
        except ImportError:
            logger.debug("pystray not installed, operating without native system tray")
            self._running = True
            return True
        except Exception as e:
            logger.warning("Failed to start system tray icon: %s", e)
            self._running = True
            return True

    def _run_icon(self):
        if self.icon:
            try:
                self.icon.run()
            except Exception as e:
                logger.debug("System tray run loop exited: %s", e)

    def _trigger(self, func: Optional[Callable[[], None]]):
        if func:
            try:
                func()
            except Exception as e:
                logger.error("Error in tray menu action: %s", e)

    def notify(self, message: str, title: str = "Nextora Print Engine") -> None:
        """Show system tray balloon message."""
        if self.icon and hasattr(self.icon, "notify"):
            try:
                self.icon.notify(message, title)
            except Exception:
                pass

    def stop(self) -> None:
        """Stop system tray icon."""
        self._running = False
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass
            self.icon = None
