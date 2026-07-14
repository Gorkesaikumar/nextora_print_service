"""Desktop GUI Views for Nextora Print Engine."""

from app.gui.views.dashboard_view import DashboardView
from app.gui.views.printer_manager_view import PrinterManagerView
from app.gui.views.queue_monitor_view import QueueMonitorView
from app.gui.views.history_view import HistoryView
from app.gui.views.log_viewer_view import LogViewerView
from app.gui.views.diagnostics_view import DiagnosticsView
from app.gui.views.settings_view import SettingsView
from app.gui.views.about_view import AboutView

__all__ = [
    "DashboardView",
    "PrinterManagerView",
    "QueueMonitorView",
    "HistoryView",
    "LogViewerView",
    "DiagnosticsView",
    "SettingsView",
    "AboutView",
]
