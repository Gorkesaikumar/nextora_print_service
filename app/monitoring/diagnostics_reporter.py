"""Diagnostics Reporter — generates structured diagnostic reports.

Supports JSON, CSV, and ZIP export formats.
Sanitises output to never expose credentials or API keys.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import platform
import sys
import time
import zipfile
from typing import Any, Dict, List, Optional

logger = logging.getLogger("nextora_print_service.monitoring.diagnostics_reporter")

# Fields that must never appear in exported reports
_REDACTED_FIELDS = frozenset({
    "password", "api_key", "secret", "token", "auth",
    "credentials", "private_key", "access_key", "db_password",
})


def _redact(data: Any, depth: int = 0) -> Any:
    """Recursively redact sensitive fields from dicts."""
    if depth > 10:
        return data
    if isinstance(data, dict):
        return {
            k: "[REDACTED]" if k.lower() in _REDACTED_FIELDS else _redact(v, depth + 1)
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [_redact(item, depth + 1) for item in data]
    return data


class DiagnosticsReporter:
    """Generates comprehensive diagnostic reports for operators and support.

    Never exposes sensitive credentials.
    """

    def __init__(
        self,
        app_service: Optional[Any] = None,
        health_monitor: Optional[Any] = None,
        metrics_collector: Optional[Any] = None,
        printer_monitor: Optional[Any] = None,
        recovery_engine: Optional[Any] = None,
    ):
        self.app_service = app_service
        self.health_monitor = health_monitor
        self.metrics_collector = metrics_collector
        self.printer_monitor = printer_monitor
        self.recovery_engine = recovery_engine

    # ------------------------------------------------------------------
    # Full report
    # ------------------------------------------------------------------

    def generate_report(self) -> Dict[str, Any]:
        """Generate a complete diagnostic report dict. Credentials are redacted."""
        report = {
            "report_generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "system": self._collect_system_info(),
            "application": self._collect_app_info(),
            "health": self._collect_health(),
            "metrics": self._collect_metrics(),
            "printers": self._collect_printer_status(),
            "queue": self._collect_queue_status(),
            "recovery_history": self._collect_recovery_history(),
            "configuration": self._collect_config(),
            "windows_service": self._collect_service_status(),
        }
        return _redact(report)

    # ------------------------------------------------------------------
    # Export formats
    # ------------------------------------------------------------------

    def export_json(self) -> str:
        """Return the full diagnostic report as a JSON string."""
        return json.dumps(self.generate_report(), indent=2, default=str)

    def export_csv(self) -> str:
        """Return a CSV summary of key metrics."""
        report = self.generate_report()
        rows: List[Dict[str, Any]] = []

        # Flatten system + metrics into a single row
        row: Dict[str, Any] = {"report_generated": report.get("report_generated", "")}
        row.update(report.get("system", {}))
        metrics = report.get("metrics", {})
        if isinstance(metrics, dict):
            row.update(metrics)
        rows.append(row)

        # Add one row per printer
        printers = report.get("printers", {}).get("printers", [])
        for p in printers:
            rows.append({"type": "printer", **p})

        # Add one row per recovery event
        for r in report.get("recovery_history", []):
            rows.append({"type": "recovery", **r})

        buf = io.StringIO()
        if rows:
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return buf.getvalue()

    def export_zip(self) -> bytes:
        """Return a ZIP archive containing report.json, metrics.csv, and recent logs."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("report.json", self.export_json())
            zf.writestr("metrics.csv", self.export_csv())
            self._add_logs_to_zip(zf)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Section collectors
    # ------------------------------------------------------------------

    def _collect_system_info(self) -> Dict[str, Any]:
        info: Dict[str, Any] = {
            "os": platform.system(),
            "os_version": platform.version(),
            "os_release": platform.release(),
            "machine": platform.machine(),
            "python_version": sys.version,
            "hostname": platform.node(),
        }
        try:
            import psutil
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage(".")
            info["ram_total_mb"] = round(mem.total / (1024 * 1024), 1)
            info["disk_total_mb"] = round(disk.total / (1024 * 1024), 1)
            info["cpu_count"] = psutil.cpu_count()
        except ImportError:
            pass
        return info

    def _collect_app_info(self) -> Dict[str, Any]:
        info: Dict[str, Any] = {
            "version": "1.0.0",
            "uptime_seconds": None,
            "service_name": None,
            "service_port": None,
        }
        if self.app_service:
            try:
                info["uptime_seconds"] = self.app_service.diagnostics.get_uptime_seconds()
                info["service_name"] = self.app_service.config.app.service_name
                info["service_port"] = self.app_service.config.app.service_port
            except Exception:
                pass
        return info

    def _collect_health(self) -> Dict[str, Any]:
        if not self.health_monitor:
            return {"status": "monitor_not_available"}
        try:
            return self.health_monitor.get_dashboard_summary()
        except Exception as exc:
            return {"error": str(exc)}

    def _collect_metrics(self) -> Dict[str, Any]:
        if not self.metrics_collector:
            return {}
        try:
            return self.metrics_collector.get_current().to_dict()
        except Exception as exc:
            return {"error": str(exc)}

    def _collect_printer_status(self) -> Dict[str, Any]:
        if not self.printer_monitor:
            return {}
        try:
            return self.printer_monitor.to_dict()
        except Exception as exc:
            return {"error": str(exc)}

    def _collect_queue_status(self) -> Dict[str, Any]:
        if not self.app_service:
            return {}
        try:
            jm = getattr(self.app_service, "job_manager", None)
            if not jm:
                return {"available": False}
            jobs = jm.list_jobs()
            by_status: Dict[str, int] = {}
            for j in jobs:
                s = getattr(j, "status", "UNKNOWN")
                by_status[s] = by_status.get(s, 0) + 1
            return {
                "total_jobs": len(jobs),
                "by_status": by_status,
                "worker_active": (
                    getattr(getattr(self.app_service, "queue_worker", None), "_thread", None)
                    is not None
                    and getattr(
                        getattr(self.app_service, "queue_worker", None), "_thread", None
                    ).is_alive()
                ),
            }
        except Exception as exc:
            return {"error": str(exc)}

    def _collect_recovery_history(self) -> List[Dict[str, Any]]:
        if not self.recovery_engine:
            return []
        try:
            return self.recovery_engine.get_history(limit=20)
        except Exception as exc:
            return [{"error": str(exc)}]

    def _collect_config(self) -> Dict[str, Any]:
        """Return configuration — credentials are redacted by _redact()."""
        if not self.app_service:
            return {}
        try:
            cfg = self.app_service.config
            return {
                "service_port": cfg.app.service_port,
                "localhost_only": cfg.app.localhost_only,
                "log_level": cfg.logging.level,
                "auto_detect_usb": cfg.printer.auto_detect_usb,
                "default_paper_width_mm": cfg.printer.default_paper_width_mm,
            }
        except Exception as exc:
            return {"error": str(exc)}

    def _collect_service_status(self) -> Dict[str, Any]:
        import subprocess, sys as _sys
        if _sys.platform != "win32":
            return {"platform": "non-windows"}
        try:
            result = subprocess.run(
                ["sc", "query", "NextoraPrintService"],
                capture_output=True, text=True, timeout=10,
            )
            lines = result.stdout.strip().split("\n")
            state_line = next((l for l in lines if "STATE" in l), "")
            return {"raw": result.stdout.strip(), "state_line": state_line.strip()}
        except Exception as exc:
            return {"error": str(exc)}

    def _add_logs_to_zip(self, zf: zipfile.ZipFile) -> None:
        """Add the most recent log file to the ZIP, if accessible."""
        log_paths = [
            os.path.join("logs", "nextora_print_service.log"),
            os.path.join(
                os.environ.get("APPDATA", "."),
                "Nextora", "PrintService", "logs", "nextora_print_service.log",
            ),
        ]
        for path in log_paths:
            try:
                if os.path.exists(path):
                    with open(path, encoding="utf-8", errors="replace") as f:
                        # Include only the last 2000 lines to keep the ZIP small
                        lines = f.readlines()[-2000:]
                    zf.writestr("nextora_print_service.log", "".join(lines))
                    break
            except Exception as exc:
                logger.debug("Could not add log to ZIP: %s", exc)
