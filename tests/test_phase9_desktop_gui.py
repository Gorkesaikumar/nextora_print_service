"""Unit tests for Phase 9 Windows Desktop Management Application (Nextora Print Engine)."""

from unittest.mock import MagicMock
import pytest

from app.gui import NextoraApiClient, NotificationManager, SystemTrayManager
from app.gui.main_window import NextoraDesktopApp
from app.gui.views import (
    AboutView,
    DashboardView,
    DiagnosticsView,
    HistoryView,
    LogViewerView,
    PrinterManagerView,
    QueueMonitorView,
    SettingsView,
)


@pytest.fixture
def mock_api_client():
    client = MagicMock(spec=NextoraApiClient)
    client.get_health.return_value = {"status": "healthy", "version": "2.4.0"}
    client.get_printers.return_value = [
        {"printer_name": "POS_1", "connection_type": "USB", "driver_name": "Generic", "is_online": True}
    ]
    client.get_default_printer.return_value = "POS_1"
    client.get_queue_statistics.return_value = {"queue_size": 2, "completed_jobs": 15}
    client.get_failed_jobs.return_value = [{"job_id": "job-fail-1"}]
    client.get_queue_jobs.return_value = [
        {"job_id": "job-1", "status": "PENDING"},
        {"job_id": "job-2", "status": "PROCESSING"},
    ]
    client.get_queue_status.return_value = {"status": "running"}
    client.get_print_history.return_value = [
        {"job_id": "job-10", "printer": "POS_1", "receipt_type": "SALE", "status": "COMPLETED", "duration_ms": 120, "copies": 1}
    ]
    client.get_logs.return_value = [
        {"level": "INFO", "message": "Engine started", "logger_name": "core"},
        {"level": "ERROR", "message": "Connection lost", "logger_name": "adapter"},
    ]
    client.get_diagnostics.return_value = {
        "printer_status": "Ready",
        "driver_status": "OK",
        "database_status": "OK",
    }
    client.get_settings.return_value = {
        "default_printer": "POS_1",
        "receipt_width_mm": 80,
        "auto_cut_supported": True,
    }
    return client


def test_dashboard_view(mock_api_client):
    view = DashboardView(mock_api_client)
    data = view.refresh_data()
    assert data["app_status"] == "Running"
    assert data["api_status"] == "Online"
    assert data["default_printer"] == "POS_1"
    assert data["connected_printers"] == 1
    assert data["queue_size"] == 2
    assert data["today_jobs"] == 15
    assert data["failed_jobs"] == 1
    assert data["app_version"] == "2.4.0"


def test_printer_manager_view(mock_api_client):
    view = PrinterManagerView(mock_api_client)
    printers = view.refresh_data()
    assert len(printers) == 1
    assert view.default_printer == "POS_1"

    view.change_default_printer("POS_2")
    mock_api_client.set_default_printer.assert_called_with("POS_2")
    assert view.default_printer == "POS_2"


def test_queue_monitor_view(mock_api_client):
    view = QueueMonitorView(mock_api_client)
    st = view.refresh_data()
    assert st["pending_count"] == 1
    assert st["printing_count"] == 1
    assert st["failed_count"] == 1

    view.retry_job("job-fail-1")
    mock_api_client.retry_job.assert_called_with("job-fail-1")

    view.cancel_job("job-1")
    mock_api_client.cancel_job.assert_called_with("job-1")


def test_history_view_search_filter_and_export(mock_api_client):
    view = HistoryView(mock_api_client)
    history = view.refresh_data()
    assert len(history) == 1

    filtered = view.filter_history(query="job-10")
    assert len(filtered) == 1

    empty = view.filter_history(status_filter="FAILED")
    assert len(empty) == 0

    csv_data = view.export_csv(history)
    assert "Date,Printer,Receipt Type" in csv_data
    assert "job-10" not in csv_data  # CSV exports printer, type, duration, status, copies
    assert "POS_1" in csv_data


def test_log_viewer_view(mock_api_client):
    view = LogViewerView(mock_api_client)
    logs = view.refresh_data()
    assert len(logs) == 2

    err_only = view.filter_logs(level_filter="ERROR")
    assert len(err_only) == 1
    assert err_only[0]["message"] == "Connection lost"

    view.clear_logs()
    mock_api_client.clear_logs.assert_called_once()
    assert len(view.logs) == 0


def test_diagnostics_view(mock_api_client):
    view = DiagnosticsView(mock_api_client)
    diag = view.refresh_data()
    assert diag["api_status"] == "OK"
    assert diag["printer_status"] == "Ready"
    assert "python_version" in diag
    assert "windows_version" in diag

    report_json = view.generate_diagnostic_report()
    assert "Nextora Print Engine Diagnostic Report" in report_json


def test_settings_view(mock_api_client):
    view = SettingsView(mock_api_client)
    st = view.refresh_data()
    assert st["app"]["auto_start"] is True
    assert st["printer"]["default_printer"] == "POS_1"

    res = view.save_app_settings({"theme": "Light"})
    assert res["success"] is True
    assert view.app_settings["theme"] == "Light"

    view.save_printer_settings({"receipt_width_mm": 58})
    mock_api_client.save_settings.assert_called()


def test_about_view():
    view = AboutView()
    info = view.get_info()
    assert info["app_name"] == "Nextora Print Engine"
    assert info["version"] == "2.4.0"
    assert info["support"] == "support@nextora.io"


def test_notifications_manager():
    events = []
    mgr = NotificationManager(callback=lambda title, msg: events.append((title, msg)))

    mgr.printer_connected("POS_1")
    mgr.printer_disconnected("POS_1")
    mgr.print_success("job-1", "POS_1")
    mgr.print_failed("job-2", "POS_1", "Out of paper")
    mgr.queue_full(50)
    mgr.update_available("2.5.0")

    assert len(events) == 6
    assert events[0][0] == "Printer Connected"
    assert events[2][0] == "Print Success"
    assert "Out of paper" in events[3][1]


def test_system_tray_manager():
    triggered = []
    tray = SystemTrayManager(
        on_open_dashboard=lambda: triggered.append("dash"),
        on_printer_settings=lambda: triggered.append("settings"),
        on_exit=lambda: triggered.append("exit"),
    )
    assert tray.start() is True
    tray._trigger(tray.on_open_dashboard)
    tray._trigger(tray.on_printer_settings)
    tray._trigger(tray.on_exit)
    tray.stop()
    assert triggered == ["dash", "settings", "exit"]


def test_desktop_app_navigation_and_tray_lifecycle(mock_api_client):
    app = NextoraDesktopApp(headless=True)
    app.api_client = mock_api_client

    # Test navigation across all 8 sections
    sections = [
        "Dashboard",
        "Printer Manager",
        "Queue Monitor",
        "Print History",
        "Logs",
        "Diagnostics",
        "Settings",
        "About",
    ]
    for sec in sections:
        res = app.navigate_to(sec)
        assert app.current_section == sec
        assert isinstance(res, dict)

    # Test minimize to tray and restore
    app.minimize_to_tray()
    assert app.is_minimized_to_tray is True

    app.restore_window()
    assert app.is_minimized_to_tray is False

    # Verify tray actions
    app._tray_print_test()
    mock_api_client.test_printer.assert_called_with("POS_1")
