"""Comprehensive Unit Tests for Phase 13 — Monitoring, Diagnostics & Self-Healing."""

import json
import time
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ============================================================
# HealthMonitor Tests
# ============================================================

class TestHealthMonitor:

    def _make_monitor(self, api_status="ok"):
        from app.monitoring.health_monitor import HealthMonitor, HealthStatus
        mon = HealthMonitor(api_url="http://127.0.0.1:8989", check_interval_seconds=999)

        # Inject a mock AppService
        mock_service = MagicMock()
        mock_service.diagnostics.get_system_summary.return_value = {
            "database_connected": True, "status": "running", "uptime_seconds": 42
        }
        mock_service.config.app.service_port = 8989
        mock_service.config.app.localhost_only = True
        mock_worker = MagicMock()
        mock_worker._thread = MagicMock()
        mock_worker._thread.is_alive.return_value = True
        mock_service.queue_worker = mock_worker
        mock_service.discovery_service = None
        mon.app_service = mock_service
        return mon, HealthStatus

    def test_initial_status_unknown(self):
        mon, HS = self._make_monitor()
        overall = mon.get_overall_status()
        assert overall == HS.UNKNOWN

    def test_api_check_green(self):
        from app.monitoring.health_monitor import HealthMonitor, HealthStatus
        mon, HS = self._make_monitor()
        with patch("urllib.request.urlopen") as mock_url:
            cm = MagicMock()
            cm.__enter__ = lambda s: s
            cm.__exit__ = MagicMock(return_value=False)
            cm.read.return_value = json.dumps({"status": "ok"}).encode()
            mock_url.return_value = cm
            mon._check_api()
        assert mon.get_component("api").status == HS.GREEN

    def test_api_check_red_on_connection_error(self):
        from app.monitoring.health_monitor import HealthMonitor, HealthStatus
        mon, HS = self._make_monitor()
        with patch("urllib.request.urlopen", side_effect=ConnectionRefusedError("refused")):
            mon._check_api()
        assert mon.get_component("api").status == HS.RED
        assert mon.get_component("api").consecutive_failures == 1

    def test_queue_check_green_when_worker_alive(self):
        from app.monitoring.health_monitor import HealthStatus
        mon, HS = self._make_monitor()
        mon._check_queue()
        assert mon.get_component("queue").status == HS.GREEN

    def test_queue_check_red_when_worker_dead(self):
        from app.monitoring.health_monitor import HealthStatus
        mon, HS = self._make_monitor()
        mon.app_service.queue_worker._thread.is_alive.return_value = False
        mon._check_queue()
        assert mon.get_component("queue").status == HS.RED

    def test_database_check_green(self):
        from app.monitoring.health_monitor import HealthStatus
        mon, HS = self._make_monitor()
        mon._check_database()
        assert mon.get_component("database").status == HS.GREEN

    def test_database_check_red_on_failure(self):
        from app.monitoring.health_monitor import HealthStatus
        mon, HS = self._make_monitor()
        mon.app_service.diagnostics.get_system_summary.return_value = {"database_connected": False}
        mon._check_database()
        assert mon.get_component("database").status == HS.RED

    def test_status_change_callback_fired(self):
        from app.monitoring.health_monitor import HealthMonitor, HealthStatus
        changes = []
        mon = HealthMonitor(api_url="http://127.0.0.1:8989", on_status_change=changes.append)
        mon.app_service = None
        with patch("urllib.request.urlopen", side_effect=ConnectionRefusedError):
            mon._check_api()
        assert len(changes) == 1
        assert changes[0].status == HealthStatus.RED

    def test_monitor_start_stop(self):
        from app.monitoring.health_monitor import HealthMonitor
        mon = HealthMonitor(check_interval_seconds=999)
        mon.app_service = None
        with patch.object(mon, "_run_checks"):
            mon.start()
            assert mon.is_running()
            mon.stop()
            assert not mon.is_running()

    def test_dashboard_summary_shape(self):
        mon, HS = self._make_monitor()
        summary = mon.get_dashboard_summary()
        assert "overall" in summary
        assert "components" in summary
        assert "timestamp" in summary


# ============================================================
# MetricsCollector Tests
# ============================================================

class TestMetricsCollector:

    def test_initial_metrics_zero(self):
        from app.monitoring.metrics_collector import MetricsCollector
        mc = MetricsCollector()
        m = mc.get_current()
        assert m.jobs_per_minute == 0.0
        assert m.total_jobs_failed == 0

    def test_record_job_completion_increments_jpm(self):
        from app.monitoring.metrics_collector import MetricsCollector
        mc = MetricsCollector()
        for _ in range(5):
            mc.record_job_completed(print_ms=120, queue_ms=50)
        mc.collect()
        m = mc.get_current()
        assert m.jobs_per_minute == 5

    def test_record_job_failed(self):
        from app.monitoring.metrics_collector import MetricsCollector
        mc = MetricsCollector()
        mc.record_job_failed()
        mc.record_job_failed()
        assert mc.get_current().total_jobs_failed == 2

    def test_history_grows(self):
        from app.monitoring.metrics_collector import MetricsCollector
        mc = MetricsCollector()
        for _ in range(5):
            mc.collect()
        assert len(mc.get_history(count=10)) == 5

    def test_to_dict_shape(self):
        from app.monitoring.metrics_collector import MetricsCollector
        mc = MetricsCollector()
        mc.collect()
        d = mc.get_current().to_dict()
        assert "cpu_percent" in d
        assert "jobs_per_minute" in d
        assert "timestamp" in d


# ============================================================
# PrinterMonitor Tests
# ============================================================

class TestPrinterMonitor:

    def test_decode_win32_online(self):
        from app.monitoring.printer_monitor import _decode_win32_status, PrinterState
        assert _decode_win32_status(0) == PrinterState.ONLINE

    def test_decode_win32_offline(self):
        from app.monitoring.printer_monitor import _decode_win32_status, PrinterState, _WIN32_STATUS_OFFLINE
        assert _decode_win32_status(_WIN32_STATUS_OFFLINE) == PrinterState.OFFLINE

    def test_decode_win32_paper_out(self):
        from app.monitoring.printer_monitor import _decode_win32_status, PrinterState, _WIN32_STATUS_PAPER_OUT
        assert _decode_win32_status(_WIN32_STATUS_PAPER_OUT) == PrinterState.PAPER_OUT

    def test_decode_win32_door_open(self):
        from app.monitoring.printer_monitor import _decode_win32_status, PrinterState, _WIN32_STATUS_DOOR_OPEN
        assert _decode_win32_status(_WIN32_STATUS_DOOR_OPEN) == PrinterState.DOOR_OPEN

    def test_state_change_callback(self):
        from app.monitoring.printer_monitor import PrinterMonitor, PrinterState
        changes = []
        pm = PrinterMonitor(on_state_change=changes.append)
        pm._record("Printer_A", PrinterState.ONLINE, "Test")
        pm._record("Printer_A", PrinterState.OFFLINE, "Paper out")
        assert len(changes) == 2  # UNKNOWN→ONLINE, ONLINE→OFFLINE
        assert changes[1].state == PrinterState.OFFLINE

    def test_get_offline_printers(self):
        from app.monitoring.printer_monitor import PrinterMonitor, PrinterState
        pm = PrinterMonitor()
        pm._record("Kitchen", PrinterState.ONLINE, "ok")
        pm._record("Bar", PrinterState.OFFLINE, "disconnected")
        offline = pm.get_offline_printers()
        assert len(offline) == 1
        assert offline[0].printer_name == "Bar"

    def test_to_dict_shape(self):
        from app.monitoring.printer_monitor import PrinterMonitor, PrinterState
        pm = PrinterMonitor()
        pm._record("P1", PrinterState.ONLINE, "ok")
        d = pm.to_dict()
        assert "printers" in d
        assert d["total"] == 1
        assert d["online"] == 1


# ============================================================
# RecoveryEngine Tests
# ============================================================

class TestRecoveryEngine:

    def _make_engine(self):
        from app.monitoring.recovery_engine import RecoveryEngine
        results = []
        eng = RecoveryEngine(on_recovery=results.append)
        return eng, results

    def test_cooldown_initially_expired(self):
        eng, _ = self._make_engine()
        assert eng._cooldown_expired("queue")

    def test_cooldown_not_expired_after_attempt(self):
        eng, _ = self._make_engine()
        eng._mark_attempt("queue")
        assert not eng._cooldown_expired("queue")

    def test_green_status_does_not_trigger_recovery(self):
        from app.monitoring.health_monitor import ComponentHealth, HealthStatus
        eng, results = self._make_engine()
        ch = ComponentHealth(component="queue", status=HealthStatus.GREEN, message="ok")
        eng.handle_health_change(ch)
        time.sleep(0.1)
        assert len(results) == 0

    def test_red_queue_triggers_restart_worker(self):
        from app.monitoring.health_monitor import ComponentHealth, HealthStatus
        from app.monitoring.recovery_engine import RecoveryAction
        eng, results = self._make_engine()

        mock_service = MagicMock()
        mock_worker = MagicMock()
        mock_thread = MagicMock()
        mock_thread.is_alive.return_value = True
        mock_worker._thread = mock_thread
        mock_service.queue_worker = mock_worker
        eng.app_service = mock_service

        ch = ComponentHealth(component="queue", status=HealthStatus.RED, message="dead")
        eng._recover_queue(ch)
        assert any(r.action == RecoveryAction.RESTART_WORKER for r in results)

    def test_gc_called_on_memory_pressure(self):
        from app.monitoring.health_monitor import ComponentHealth, HealthStatus
        eng, results = self._make_engine()
        ch = ComponentHealth(component="memory", status=HealthStatus.RED, message="95%")
        with patch("gc.collect") as mock_gc:
            eng._recover_memory_pressure(ch)
            mock_gc.assert_called_once()

    def test_history_returned(self):
        from app.monitoring.health_monitor import ComponentHealth, HealthStatus
        eng, _ = self._make_engine()
        ch = ComponentHealth(component="memory", status=HealthStatus.YELLOW, message="80%")
        eng._recover_memory_pressure(ch)
        history = eng.get_history(limit=10)
        assert len(history) >= 1
        assert history[0]["component"] == "memory"


# ============================================================
# DiagnosticsReporter Tests
# ============================================================

class TestDiagnosticsReporter:

    def _make_reporter(self):
        from app.monitoring.diagnostics_reporter import DiagnosticsReporter
        return DiagnosticsReporter()  # No services — tests standalone

    def test_report_shape(self):
        reporter = self._make_reporter()
        report = reporter.generate_report()
        assert "system" in report
        assert "application" in report
        assert "health" in report
        assert "printers" in report
        assert "queue" in report
        assert "report_generated" in report

    def test_redact_strips_credentials(self):
        from app.monitoring.diagnostics_reporter import _redact
        data = {"api_key": "secret123", "name": "Printer", "password": "admin"}
        redacted = _redact(data)
        assert redacted["api_key"] == "[REDACTED]"
        assert redacted["password"] == "[REDACTED]"
        assert redacted["name"] == "Printer"

    def test_redact_nested(self):
        from app.monitoring.diagnostics_reporter import _redact
        data = {"config": {"db_password": "pass123", "host": "localhost"}}
        redacted = _redact(data)
        assert redacted["config"]["db_password"] == "[REDACTED]"
        assert redacted["config"]["host"] == "localhost"

    def test_export_json_valid(self):
        reporter = self._make_reporter()
        json_str = reporter.export_json()
        parsed = json.loads(json_str)
        assert "system" in parsed

    def test_export_csv_produces_output(self):
        reporter = self._make_reporter()
        csv_str = reporter.export_csv()
        assert len(csv_str) > 0

    def test_export_zip_is_valid_zip(self):
        import zipfile, io
        reporter = self._make_reporter()
        zip_bytes = reporter.export_zip()
        assert len(zip_bytes) > 0
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            names = zf.namelist()
        assert "report.json" in names
        assert "metrics.csv" in names

    def test_system_info_contains_os(self):
        reporter = self._make_reporter()
        report = reporter.generate_report()
        assert "os" in report["system"]
        assert "python_version" in report["system"]
