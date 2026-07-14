"""Comprehensive Unit Tests for Nextora Windows Service & Installer (Phase 12)."""

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ============================================================
# EventLog Tests
# ============================================================

class TestNextoraEventLog:
    """Test Windows Event Log wrapper behaviour."""

    def test_event_log_instantiation_non_windows(self):
        """EventLog should instantiate cleanly even outside Windows."""
        from windows_service.event_log import NextoraEventLog
        evlog = NextoraEventLog()
        assert evlog.source == "Nextora Print Service"

    def test_log_info_fallback(self, caplog):
        """log_info() falls back to Python logging when pywin32 unavailable."""
        from windows_service.event_log import NextoraEventLog
        evlog = NextoraEventLog()
        evlog._available = False
        import logging
        with caplog.at_level(logging.INFO):
            evlog.log_info("Service started successfully")
        assert any("Service started successfully" in r.message for r in caplog.records)

    def test_log_warning_fallback(self, caplog):
        from windows_service.event_log import NextoraEventLog
        evlog = NextoraEventLog()
        evlog._available = False
        import logging
        with caplog.at_level(logging.WARNING):
            evlog.log_warning("Printer offline")
        assert any("Printer offline" in r.message for r in caplog.records)

    def test_log_error_fallback(self, caplog):
        from windows_service.event_log import NextoraEventLog
        evlog = NextoraEventLog()
        evlog._available = False
        import logging
        with caplog.at_level(logging.ERROR):
            evlog.log_error("Service crashed")
        assert any("Service crashed" in r.message for r in caplog.records)

    def test_module_singleton(self):
        from windows_service.event_log import event_log
        assert event_log is not None
        assert hasattr(event_log, "log_info")


# ============================================================
# Recovery Tests
# ============================================================

class TestServiceRecovery:
    """Test crash-recovery configuration helpers."""

    def test_configure_recovery_non_windows(self):
        """configure_recovery should return False gracefully outside Windows."""
        with patch("sys.platform", "linux"):
            from windows_service import recovery
            result = recovery.configure_recovery("NextoraPrintService")
            assert result is False

    @patch("subprocess.run")
    def test_configure_recovery_windows_success(self, mock_run):
        """configure_recovery calls sc.exe with correct arguments."""
        mock_run.return_value = MagicMock(returncode=0)
        with patch("sys.platform", "win32"):
            from windows_service import recovery
            result = recovery.configure_recovery("NextoraPrintService")
        assert mock_run.called
        args = mock_run.call_args[0][0]
        assert "sc" in args
        assert "failure" in args
        assert "NextoraPrintService" in args

    @patch("subprocess.run")
    def test_configure_recovery_returns_false_on_failure(self, mock_run):
        mock_run.return_value = MagicMock(returncode=1, stderr="Access denied", stdout="")
        with patch("sys.platform", "win32"):
            from windows_service import recovery
            result = recovery.configure_recovery("NextoraPrintService")
        assert result is False


# ============================================================
# Watchdog Tests
# ============================================================

class TestServiceWatchdog:
    """Test service health watchdog polling and flag file writing."""

    def test_watchdog_writes_healthy_flag(self, tmp_path):
        """Watchdog writes status flag when service is healthy."""
        from windows_service.watchdog import ServiceWatchdog

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_cm = MagicMock()
            mock_cm.__enter__ = lambda s: s
            mock_cm.__exit__ = MagicMock(return_value=False)
            mock_cm.read.return_value = json.dumps({"status": "ok"}).encode()
            mock_urlopen.return_value = mock_cm

            wd = ServiceWatchdog(
                health_url="http://127.0.0.1:8989/health",
                interval_seconds=999,
                flag_dir=tmp_path,
            )
            wd.flag_dir.mkdir(parents=True, exist_ok=True)
            wd._poll()

        flag_file = tmp_path / "service_status.json"
        assert flag_file.exists()
        status = json.loads(flag_file.read_text())
        assert status["healthy"] is True
        assert status["consecutive_failures"] == 0

    def test_watchdog_writes_unhealthy_flag_on_connection_error(self, tmp_path):
        """Watchdog correctly flags unhealthy when engine is unreachable."""
        from windows_service.watchdog import ServiceWatchdog
        import urllib.error

        with patch("urllib.request.urlopen", side_effect=ConnectionRefusedError("refused")):
            wd = ServiceWatchdog(flag_dir=tmp_path)
            wd.flag_dir.mkdir(parents=True, exist_ok=True)
            wd._poll()
            wd._poll()  # Two consecutive failures

        status = json.loads((tmp_path / "service_status.json").read_text())
        assert status["healthy"] is False
        assert status["consecutive_failures"] == 2

    def test_watchdog_start_stop_lifecycle(self, tmp_path):
        """Watchdog thread starts and stops cleanly."""
        from windows_service.watchdog import ServiceWatchdog

        with patch("urllib.request.urlopen", side_effect=ConnectionRefusedError):
            wd = ServiceWatchdog(interval_seconds=999, flag_dir=tmp_path)
            wd.flag_dir.mkdir(parents=True, exist_ok=True)
            wd.start()
            assert wd._thread is not None and wd._thread.is_alive()
            wd.stop()
            assert not wd._thread.is_alive()

    def test_read_status_missing_file(self, tmp_path):
        """read_status returns None values when flag file does not exist."""
        from windows_service.watchdog import ServiceWatchdog
        status = ServiceWatchdog.read_status(flag_dir=tmp_path)
        assert status["healthy"] is None


# ============================================================
# Post-Install / Uninstall Tests
# ============================================================

class TestPostInstall:
    """Test post-install helper functions."""

    @patch("subprocess.run")
    def test_install_service_runs_sc_create(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        from installer.post_install import install_service
        install_service(r"C:\Program Files\Nextora Print Service", 8989)
        calls = [str(c) for c in mock_run.call_args_list]
        assert any("create" in c for c in calls)

    @patch("subprocess.run")
    def test_configure_firewall_runs_netsh(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        from installer.post_install import configure_firewall
        configure_firewall(8989)
        calls = [str(c) for c in mock_run.call_args_list]
        assert any("netsh" in c for c in calls)

    @patch("subprocess.run")
    def test_uninstall_stops_service(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        from installer.uninstall_helper import stop_and_remove_service
        stop_and_remove_service()
        calls = [str(c) for c in mock_run.call_args_list]
        assert any("stop" in c for c in calls)
        assert any("delete" in c for c in calls)
