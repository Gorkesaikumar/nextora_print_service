"""Nextora Print Engine Desktop Application Main Window Controller.

Manages navigation across the 8 sections, system tray integration, startup hooks,
and communicates ONLY via REST APIs.
"""

import logging
import os
import sys
from typing import Any, Dict, Optional

from app.gui.api_client import NextoraApiClient
from app.gui.notifications import NotificationManager
from app.gui.tray import SystemTrayManager
from app.gui.views.about_view import AboutView
from app.gui.views.dashboard_view import DashboardView
from app.gui.views.diagnostics_view import DiagnosticsView
from app.gui.views.history_view import HistoryView
from app.gui.views.log_viewer_view import LogViewerView
from app.gui.views.printer_manager_view import PrinterManagerView
from app.gui.views.queue_monitor_view import QueueMonitorView
from app.gui.views.routing_view import RoutingView
from app.gui.views.settings_view import SettingsView
from app.gui.views.updater_view import UpdaterView

logger = logging.getLogger("nextora_print_service.gui.main_window")


class NextoraDesktopApp:
    """Official Windows Desktop Management Console for Nextora Print Engine."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:9100",
        headless: bool = False,
    ):
        self.api_client = NextoraApiClient(base_url=base_url)
        self.headless = headless or os.environ.get("HEADLESS_TEST") == "1"
        self.current_section = "Dashboard"
        self.is_minimized_to_tray = False
        self.root = None

        # Initialize Views
        self.dashboard_view = DashboardView(self.api_client)
        self.printer_manager_view = PrinterManagerView(self.api_client)
        self.queue_monitor_view = QueueMonitorView(self.api_client)
        self.routing_view = RoutingView(self.api_client)
        self.history_view = HistoryView(self.api_client)
        self.log_viewer_view = LogViewerView(self.api_client)
        self.diagnostics_view = DiagnosticsView(self.api_client)
        self.settings_view = SettingsView(self.api_client)
        self.updater_view = UpdaterView(self.api_client)
        self.about_view = AboutView()

        # Initialize System Tray & Notifications
        self.tray = SystemTrayManager(
            on_open_dashboard=lambda: self.navigate_to("Dashboard"),
            on_printer_settings=lambda: self.navigate_to("Settings"),
            on_print_test_page=self._tray_print_test,
            on_restart_engine=self._tray_restart_engine,
            on_view_queue=lambda: self.navigate_to("Queue Monitor"),
            on_view_logs=lambda: self.navigate_to("Logs"),
            on_about=lambda: self.navigate_to("About"),
            on_exit=self.exit_app,
        )
        self.notifications = NotificationManager(tray_icon=self.tray.icon)

        # Apply startup settings
        self._check_auto_start()

    def navigate_to(self, section: str) -> Dict[str, Any]:
        """Navigate to one of the sections and refresh its data."""
        self.current_section = section
        if self.is_minimized_to_tray:
            self.restore_window()

        logger.info("Navigation -> %s", section)

        if section == "Dashboard":
            return self.dashboard_view.refresh_data()
        elif section == "Printer Manager":
            self.printer_manager_view.refresh_data()
            return {"section": section, "printers": self.printer_manager_view.printers}
        elif section == "Queue Monitor":
            return self.queue_monitor_view.refresh_data()
        elif section in ("Restaurant Routing", "Routing"):
            return self.routing_view.refresh_data()
        elif section == "Print History":
            self.history_view.refresh_data()
            return {"section": section, "history_count": len(self.history_view.history)}
        elif section == "Logs":
            self.log_viewer_view.refresh_data()
            return {"section": section, "logs_count": len(self.log_viewer_view.logs)}
        elif section == "Diagnostics":
            return self.diagnostics_view.refresh_data()
        elif section == "Settings":
            return self.settings_view.refresh_data()
        elif section == "Updates":
            return self.updater_view.refresh_data()
        elif section == "About":
            return self.about_view.get_info()

        return {"section": section}

    def minimize_to_tray(self) -> None:
        """Minimize application window to Windows system tray."""
        self.is_minimized_to_tray = True
        logger.info("Application minimized to system tray")
        if self.root:
            try:
                self.root.withdraw()
            except Exception:
                pass

    def restore_window(self) -> None:
        """Restore application window from Windows system tray."""
        self.is_minimized_to_tray = False
        if self.root:
            try:
                self.root.deiconify()
                self.root.lift()
            except Exception:
                pass

    def _tray_print_test(self) -> None:
        def_printer = self.api_client.get_default_printer()
        if def_printer:
            res = self.api_client.test_printer(def_printer)
            if res.get("success"):
                self.notifications.print_success("TEST-JOB", def_printer)
            else:
                self.notifications.print_failed("TEST-JOB", def_printer, str(res.get("error", "Unknown")))

    def _tray_restart_engine(self) -> None:
        logger.info("Restart engine requested from tray")
        self.notifications.notify("Engine Restart", "Nextora Print Engine service restarting...")

    def _check_auto_start(self) -> bool:
        """Manage Windows Registry startup hook if auto-start is enabled."""
        if sys.platform != "win32":
            return False
        try:
            import winreg

            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            app_name = "NextoraPrintEngine"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as k:
                winreg.QueryValueEx(k, app_name)
            return True
        except Exception:
            return False

    def setup_auto_start(self, enable: bool = True) -> bool:
        """Register or unregister NextoraPrintEngine in Windows startup registry."""
        if sys.platform != "win32":
            return False
        try:
            import winreg

            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            app_name = "NextoraPrintEngine"
            exe_path = sys.executable
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
                if enable:
                    winreg.SetValueEx(k, app_name, 0, winreg.REG_SZ, exe_path)
                else:
                    try:
                        winreg.DeleteValue(k, app_name)
                    except FileNotFoundError:
                        pass
            return True
        except Exception as e:
            logger.debug("Failed to configure auto start registry key: %s", e)
            return False

    def start(self) -> None:
        """Launch desktop application and tray icon."""
        self.tray.start()
        self.notifications.notify("Nextora Print Engine", "Desktop console started.")

        if self.headless:
            logger.info("Running desktop app in headless mode")
            return

        try:
            import customtkinter as ctk

            ctk.set_appearance_mode("Dark")
            ctk.set_default_color_theme("blue")
            self.root = ctk.CTk()
            self.root.title("Nextora Print Engine")
            self.root.geometry("1024x700")
            self.root.protocol("WM_DELETE_WINDOW", self.minimize_to_tray)
            self.root.mainloop()
        except ImportError:
            logger.debug("CustomTkinter not found, running headless/tray mode")

    def exit_app(self) -> None:
        """Terminate system tray and close application completely."""
        self.tray.stop()
        if self.root:
            try:
                self.root.quit()
            except Exception:
                pass
