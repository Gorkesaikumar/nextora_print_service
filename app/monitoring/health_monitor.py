"""Health Monitor — continuously checks all application subsystems.

Runs a background thread that polls each component every N seconds.
Publishes HealthStatus events that the RecoveryEngine subscribes to.
"""

from __future__ import annotations

import logging
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("nextora_print_service.monitoring.health_monitor")


class HealthStatus(str, Enum):
    GREEN = "GREEN"      # Healthy — all systems nominal
    YELLOW = "YELLOW"    # Warning — degraded but operational
    RED = "RED"          # Critical — component failure
    UNKNOWN = "UNKNOWN"  # Not yet checked


@dataclass
class ComponentHealth:
    """Health state of a single monitored component."""
    component: str
    status: HealthStatus = HealthStatus.UNKNOWN
    message: str = ""
    last_checked: float = field(default_factory=time.time)
    consecutive_failures: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "component": self.component,
            "status": self.status.value,
            "message": self.message,
            "last_checked": self.last_checked,
            "consecutive_failures": self.consecutive_failures,
            "metadata": self.metadata,
        }


class HealthMonitor:
    """Background health checker for all Nextora Print Engine subsystems.

    Checks:
      - REST API  (GET /health)
      - Queue worker thread liveness
      - Database connectivity
      - Disk space (warn < 500 MB, critical < 100 MB)
      - Memory usage (warn > 80%, critical > 95%)
      - CPU usage  (warn > 80%, critical > 95%)
      - Printer availability (via discovery_service)
    """

    def __init__(
        self,
        api_url: str = "http://127.0.0.1:8989",
        check_interval_seconds: int = 30,
        app_service: Optional[Any] = None,
        on_status_change: Optional[Callable[[ComponentHealth], None]] = None,
    ):
        self.api_url = api_url.rstrip("/")
        self.check_interval = check_interval_seconds
        self.app_service = app_service
        self.on_status_change = on_status_change or (lambda ch: None)

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._components: Dict[str, ComponentHealth] = {
            c: ComponentHealth(component=c)
            for c in ("api", "queue", "database", "memory", "cpu", "disk", "printers")
        }

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the background health monitoring thread."""
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="HealthMonitor", daemon=True
        )
        self._thread.start()
        logger.info("HealthMonitor started (interval=%ds)", self.check_interval)

    def stop(self) -> None:
        """Stop the health monitoring thread."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10)
        logger.info("HealthMonitor stopped")

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # ------------------------------------------------------------------
    # Status queries
    # ------------------------------------------------------------------

    def get_component(self, name: str) -> Optional[ComponentHealth]:
        with self._lock:
            return self._components.get(name)

    def get_all_health(self) -> Dict[str, ComponentHealth]:
        with self._lock:
            return dict(self._components)

    def get_overall_status(self) -> HealthStatus:
        """Aggregate the worst status across all components."""
        with self._lock:
            statuses = [c.status for c in self._components.values()]
        if HealthStatus.RED in statuses:
            return HealthStatus.RED
        if HealthStatus.YELLOW in statuses:
            return HealthStatus.YELLOW
        if all(s == HealthStatus.GREEN for s in statuses):
            return HealthStatus.GREEN
        return HealthStatus.UNKNOWN

    def get_dashboard_summary(self) -> Dict[str, Any]:
        """Return structured summary for the desktop dashboard."""
        overall = self.get_overall_status()
        all_health = self.get_all_health()
        return {
            "overall": overall.value,
            "components": {k: v.to_dict() for k, v in all_health.items()},
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

    # ------------------------------------------------------------------
    # Internal loop
    # ------------------------------------------------------------------

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self._run_checks()
            self._stop_event.wait(self.check_interval)

    def _run_checks(self) -> None:
        self._check_api()
        self._check_queue()
        self._check_database()
        self._check_memory()
        self._check_cpu()
        self._check_disk()
        self._check_printers()

    # ------------------------------------------------------------------
    # Individual checks
    # ------------------------------------------------------------------

    def _update(self, name: str, status: HealthStatus, message: str, metadata: Dict = None) -> None:
        with self._lock:
            prev = self._components.get(name)
            prev_status = prev.status if prev else HealthStatus.UNKNOWN
            ch = ComponentHealth(
                component=name,
                status=status,
                message=message,
                last_checked=time.time(),
                consecutive_failures=(
                    (prev.consecutive_failures + 1) if prev and status != HealthStatus.GREEN else 0
                ),
                metadata=metadata or {},
            )
            self._components[name] = ch

        if prev_status != status:
            logger.info("Health change [%s]: %s → %s — %s", name, prev_status.value, status.value, message)
            try:
                self.on_status_change(ch)
            except Exception as exc:
                logger.debug("on_status_change callback error: %s", exc)

    def _check_api(self) -> None:
        try:
            with urllib.request.urlopen(f"{self.api_url}/health", timeout=5) as resp:
                import json
                data = json.loads(resp.read())
                if data.get("status") in ("ok", "running", "healthy"):
                    self._update("api", HealthStatus.GREEN, "API responding normally", {"response": data})
                else:
                    self._update("api", HealthStatus.YELLOW, f"API returned unexpected status: {data}", {"response": data})
        except Exception as exc:
            self._update("api", HealthStatus.RED, f"API unreachable: {exc}")

    def _check_queue(self) -> None:
        if not self.app_service:
            self._update("queue", HealthStatus.UNKNOWN, "AppService not injected")
            return
        try:
            worker = getattr(self.app_service, "queue_worker", None)
            if worker is None:
                self._update("queue", HealthStatus.YELLOW, "Queue worker not configured")
                return
            thread = getattr(worker, "_thread", None)
            if thread and thread.is_alive():
                self._update("queue", HealthStatus.GREEN, "Queue worker active")
            else:
                self._update("queue", HealthStatus.RED, "Queue worker thread dead")
        except Exception as exc:
            self._update("queue", HealthStatus.RED, f"Queue check error: {exc}")

    def _check_database(self) -> None:
        if not self.app_service:
            self._update("database", HealthStatus.UNKNOWN, "AppService not injected")
            return
        try:
            diag = self.app_service.diagnostics
            summary = diag.get_system_summary(
                port=self.app_service.config.app.service_port,
                localhost_only=self.app_service.config.app.localhost_only,
            )
            if summary.get("database_connected"):
                self._update("database", HealthStatus.GREEN, "Database connected")
            else:
                self._update("database", HealthStatus.RED, "Database connection failed")
        except Exception as exc:
            self._update("database", HealthStatus.RED, f"Database check error: {exc}")

    def _check_memory(self) -> None:
        try:
            import psutil
            mem = psutil.virtual_memory()
            pct = mem.percent
            available_mb = mem.available // (1024 * 1024)
            meta = {"percent_used": pct, "available_mb": available_mb}
            if pct >= 95:
                self._update("memory", HealthStatus.RED, f"Critical memory pressure: {pct:.1f}% used", meta)
            elif pct >= 80:
                self._update("memory", HealthStatus.YELLOW, f"High memory usage: {pct:.1f}% used", meta)
            else:
                self._update("memory", HealthStatus.GREEN, f"Memory OK: {pct:.1f}% used", meta)
        except ImportError:
            self._update("memory", HealthStatus.UNKNOWN, "psutil not installed — memory check skipped")
        except Exception as exc:
            self._update("memory", HealthStatus.YELLOW, f"Memory check error: {exc}")

    def _check_cpu(self) -> None:
        try:
            import psutil
            # interval=1 gives per-second average — keep it short to not block the thread
            cpu_pct = psutil.cpu_percent(interval=1)
            meta = {"cpu_percent": cpu_pct}
            if cpu_pct >= 95:
                self._update("cpu", HealthStatus.RED, f"Critical CPU pressure: {cpu_pct:.1f}%", meta)
            elif cpu_pct >= 80:
                self._update("cpu", HealthStatus.YELLOW, f"High CPU usage: {cpu_pct:.1f}%", meta)
            else:
                self._update("cpu", HealthStatus.GREEN, f"CPU OK: {cpu_pct:.1f}%", meta)
        except ImportError:
            self._update("cpu", HealthStatus.UNKNOWN, "psutil not installed — CPU check skipped")
        except Exception as exc:
            self._update("cpu", HealthStatus.YELLOW, f"CPU check error: {exc}")

    def _check_disk(self) -> None:
        import os
        try:
            import psutil
            path = os.path.abspath(".")
            disk = psutil.disk_usage(path)
            free_mb = disk.free // (1024 * 1024)
            pct_used = disk.percent
            meta = {"free_mb": free_mb, "percent_used": pct_used}
            if free_mb < 100:
                self._update("disk", HealthStatus.RED, f"Critical: only {free_mb} MB free on disk", meta)
            elif free_mb < 500:
                self._update("disk", HealthStatus.YELLOW, f"Low disk space: {free_mb} MB free", meta)
            else:
                self._update("disk", HealthStatus.GREEN, f"Disk OK: {free_mb} MB free", meta)
        except ImportError:
            self._update("disk", HealthStatus.UNKNOWN, "psutil not installed — disk check skipped")
        except Exception as exc:
            self._update("disk", HealthStatus.YELLOW, f"Disk check error: {exc}")

    def _check_printers(self) -> None:
        if not self.app_service:
            self._update("printers", HealthStatus.UNKNOWN, "AppService not injected")
            return
        try:
            disc = getattr(self.app_service, "discovery_service", None)
            if not disc:
                self._update("printers", HealthStatus.UNKNOWN, "Discovery service not configured")
                return
            printers = disc.get_all_printers() or []
            online = [p for p in printers if getattr(p, "is_online", True)]
            offline = [p for p in printers if not getattr(p, "is_online", True)]
            meta = {"total": len(printers), "online": len(online), "offline": len(offline)}
            if not printers:
                self._update("printers", HealthStatus.YELLOW, "No printers discovered", meta)
            elif offline:
                names = ", ".join(getattr(p, "printer_name", "?") for p in offline)
                self._update("printers", HealthStatus.YELLOW, f"Offline: {names}", meta)
            else:
                self._update("printers", HealthStatus.GREEN, f"All {len(online)} printer(s) online", meta)
        except Exception as exc:
            self._update("printers", HealthStatus.YELLOW, f"Printer check error: {exc}")
