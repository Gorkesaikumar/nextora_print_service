"""Recovery Engine — automatic self-healing for Nextora Print Engine.

Listens for HealthMonitor events and attempts structured recovery actions.
Each recovery action is logged with timestamp, component, action taken,
and whether it succeeded.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from app.monitoring.health_monitor import ComponentHealth, HealthStatus

logger = logging.getLogger("nextora_print_service.monitoring.recovery_engine")


class RecoveryAction(str, Enum):
    RESTART_WORKER = "RESTART_WORKER"
    RESTART_QUEUE = "RESTART_QUEUE"
    RECONNECT_DATABASE = "RECONNECT_DATABASE"
    RECONNECT_PRINTER = "RECONNECT_PRINTER"
    CLEAR_QUEUE_LOCK = "CLEAR_QUEUE_LOCK"
    LOG_AND_ALERT = "LOG_AND_ALERT"
    NO_ACTION = "NO_ACTION"


@dataclass
class RecoveryResult:
    """Record of a single recovery attempt."""
    timestamp: float = field(default_factory=time.time)
    component: str = ""
    action: RecoveryAction = RecoveryAction.NO_ACTION
    success: bool = False
    message: str = ""
    duration_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.timestamp)),
            "component": self.component,
            "action": self.action.value,
            "success": self.success,
            "message": self.message,
            "duration_ms": round(self.duration_ms, 1),
        }


class RecoveryEngine:
    """Self-healing engine that reacts to component health changes.

    Maintains a cooldown per component to avoid recovery storm loops.
    Records all recovery attempts for audit and export.
    """

    # Minimum seconds between recovery attempts for the same component
    _COOLDOWN: Dict[str, int] = {
        "api": 60,
        "queue": 30,
        "database": 20,
        "memory": 120,
        "cpu": 120,
        "disk": 300,
        "printers": 60,
    }

    def __init__(
        self,
        app_service: Optional[Any] = None,
        on_recovery: Optional[Callable[[RecoveryResult], None]] = None,
    ):
        self.app_service = app_service
        self.on_recovery = on_recovery or (lambda r: None)

        self._lock = threading.Lock()
        self._last_recovery: Dict[str, float] = {}
        self._history: List[RecoveryResult] = []

    # ------------------------------------------------------------------
    # Entry point (called by HealthMonitor via on_status_change callback)
    # ------------------------------------------------------------------

    def handle_health_change(self, ch: ComponentHealth) -> None:
        """Evaluate a component health event and trigger recovery if warranted."""
        if ch.status == HealthStatus.GREEN:
            return  # Recovered externally or transient

        if not self._cooldown_expired(ch.component):
            logger.debug(
                "Recovery cooldown active for '%s' — skipping", ch.component
            )
            return

        logger.warning(
            "Recovery triggered: component=%s status=%s message=%s",
            ch.component, ch.status.value, ch.message,
        )
        self._mark_attempt(ch.component)

        # Dispatch in a background thread so we don't block the health monitor
        t = threading.Thread(
            target=self._dispatch,
            args=(ch,),
            name=f"Recovery-{ch.component}",
            daemon=True,
        )
        t.start()

    # ------------------------------------------------------------------
    # History
    # ------------------------------------------------------------------

    def get_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return [r.to_dict() for r in self._history[-limit:]]

    def get_last_result(self, component: str) -> Optional[RecoveryResult]:
        with self._lock:
            for r in reversed(self._history):
                if r.component == component:
                    return r
        return None

    # ------------------------------------------------------------------
    # Dispatch table
    # ------------------------------------------------------------------

    def _dispatch(self, ch: ComponentHealth) -> None:
        action_map = {
            "queue": self._recover_queue,
            "database": self._recover_database,
            "printers": self._recover_printers,
            "api": self._recover_api,
            "memory": self._recover_memory_pressure,
            "cpu": self._recover_cpu_pressure,
            "disk": self._recover_disk_pressure,
        }
        handler = action_map.get(ch.component, self._log_and_alert)
        handler(ch)

    # ------------------------------------------------------------------
    # Individual recovery procedures
    # ------------------------------------------------------------------

    def _recover_queue(self, ch: ComponentHealth) -> None:
        start = time.time()
        try:
            if not self.app_service:
                self._record(ch.component, RecoveryAction.RESTART_WORKER, False, "AppService unavailable")
                return

            worker = getattr(self.app_service, "queue_worker", None)
            if not worker:
                self._record(ch.component, RecoveryAction.RESTART_WORKER, False, "No queue worker")
                return

            thread = getattr(worker, "_thread", None)
            if thread and thread.is_alive():
                self._record(ch.component, RecoveryAction.RESTART_WORKER, True, "Worker still alive — no action needed")
                return

            # Restart the worker thread
            if hasattr(worker, "start"):
                worker.start()
                time.sleep(1)
                thread_after = getattr(worker, "_thread", None)
                ok = thread_after is not None and thread_after.is_alive()
                self._record(
                    ch.component, RecoveryAction.RESTART_WORKER, ok,
                    "Worker restarted successfully" if ok else "Worker restart failed",
                    (time.time() - start) * 1000,
                )
            else:
                self._record(ch.component, RecoveryAction.RESTART_WORKER, False, "Worker has no start() method")
        except Exception as exc:
            self._record(ch.component, RecoveryAction.RESTART_WORKER, False, f"Exception: {exc}", (time.time() - start) * 1000)

    def _recover_database(self, ch: ComponentHealth) -> None:
        start = time.time()
        try:
            if not self.app_service:
                self._record(ch.component, RecoveryAction.RECONNECT_DATABASE, False, "AppService unavailable")
                return

            db_mgr = getattr(self.app_service.diagnostics, "db_mgr", None)
            if not db_mgr:
                self._record(ch.component, RecoveryAction.RECONNECT_DATABASE, False, "No db_mgr")
                return

            # Attempt reconnect by reinitialising tables
            if hasattr(db_mgr, "initialize"):
                db_mgr.initialize()
            ok = db_mgr.check_connection()
            self._record(
                ch.component, RecoveryAction.RECONNECT_DATABASE, ok,
                "Database reconnected" if ok else "Database reconnect failed",
                (time.time() - start) * 1000,
            )
        except Exception as exc:
            self._record(ch.component, RecoveryAction.RECONNECT_DATABASE, False, f"Exception: {exc}", (time.time() - start) * 1000)

    def _recover_printers(self, ch: ComponentHealth) -> None:
        start = time.time()
        try:
            if not self.app_service:
                self._record(ch.component, RecoveryAction.RECONNECT_PRINTER, False, "AppService unavailable")
                return

            disc = getattr(self.app_service, "discovery_service", None)
            if disc and hasattr(disc, "scan"):
                disc.scan()
                self._record(
                    ch.component, RecoveryAction.RECONNECT_PRINTER, True,
                    "Re-scan triggered for offline printers",
                    (time.time() - start) * 1000,
                )
            else:
                self._record(ch.component, RecoveryAction.RECONNECT_PRINTER, False, "Discovery service unavailable")
        except Exception as exc:
            self._record(ch.component, RecoveryAction.RECONNECT_PRINTER, False, f"Exception: {exc}", (time.time() - start) * 1000)

    def _recover_api(self, ch: ComponentHealth) -> None:
        # API is in the same process — if it is RED it means uvicorn loop died
        # The Windows Service watchdog handles process-level restart via SCM
        # Here we log and alert only
        self._record(
            ch.component, RecoveryAction.LOG_AND_ALERT, True,
            "API health failure logged — Windows Service watchdog will restart if needed",
        )

    def _recover_memory_pressure(self, ch: ComponentHealth) -> None:
        import gc
        gc.collect()
        self._record(ch.component, RecoveryAction.LOG_AND_ALERT, True, "GC triggered for memory pressure")

    def _recover_cpu_pressure(self, ch: ComponentHealth) -> None:
        self._record(ch.component, RecoveryAction.LOG_AND_ALERT, True, "High CPU logged — no automatic CPU action")

    def _recover_disk_pressure(self, ch: ComponentHealth) -> None:
        import os, glob
        deleted = 0
        try:
            for f in glob.glob("logs/*.log.*"):  # Rotated log files
                os.remove(f)
                deleted += 1
        except Exception:
            pass
        self._record(ch.component, RecoveryAction.LOG_AND_ALERT, True, f"Disk pressure: removed {deleted} old rotated logs")

    def _log_and_alert(self, ch: ComponentHealth) -> None:
        self._record(ch.component, RecoveryAction.LOG_AND_ALERT, True, f"Alert: {ch.message}")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _cooldown_expired(self, component: str) -> bool:
        cooldown = self._COOLDOWN.get(component, 60)
        with self._lock:
            last = self._last_recovery.get(component, 0)
        return (time.time() - last) >= cooldown

    def _mark_attempt(self, component: str) -> None:
        with self._lock:
            self._last_recovery[component] = time.time()

    def _record(
        self,
        component: str,
        action: RecoveryAction,
        success: bool,
        message: str,
        duration_ms: float = 0.0,
    ) -> None:
        result = RecoveryResult(
            timestamp=time.time(),
            component=component,
            action=action,
            success=success,
            message=message,
            duration_ms=duration_ms,
        )
        log_fn = logger.info if success else logger.warning
        log_fn(
            "Recovery [%s] %s → %s (%s) %.0fms",
            component, action.value, "OK" if success else "FAIL", message, duration_ms,
        )
        with self._lock:
            self._history.append(result)
            if len(self._history) > 500:
                self._history = self._history[-500:]
        try:
            self.on_recovery(result)
        except Exception as exc:
            logger.debug("on_recovery callback error: %s", exc)
