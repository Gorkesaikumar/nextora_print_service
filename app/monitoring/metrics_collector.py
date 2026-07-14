"""Metrics Collector — gathers CPU, RAM, disk, network, and print throughput metrics."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional

logger = logging.getLogger("nextora_print_service.monitoring.metrics_collector")

_WINDOW = 60  # seconds for rolling averages


@dataclass
class SystemMetrics:
    """Snapshot of all system-level metrics."""
    timestamp: float = field(default_factory=time.time)
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_available_mb: float = 0.0
    disk_free_mb: float = 0.0
    disk_percent: float = 0.0
    jobs_per_minute: float = 0.0
    avg_print_ms: float = 0.0
    avg_queue_ms: float = 0.0
    total_jobs_completed: int = 0
    total_jobs_failed: int = 0
    queue_length: int = 0
    active_workers: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.timestamp)),
            "cpu_percent": round(self.cpu_percent, 1),
            "memory_percent": round(self.memory_percent, 1),
            "memory_available_mb": round(self.memory_available_mb, 1),
            "disk_free_mb": round(self.disk_free_mb, 1),
            "disk_percent": round(self.disk_percent, 1),
            "jobs_per_minute": round(self.jobs_per_minute, 2),
            "avg_print_ms": round(self.avg_print_ms, 1),
            "avg_queue_ms": round(self.avg_queue_ms, 1),
            "total_jobs_completed": self.total_jobs_completed,
            "total_jobs_failed": self.total_jobs_failed,
            "queue_length": self.queue_length,
            "active_workers": self.active_workers,
        }


class MetricsCollector:
    """Collects and maintains rolling-window metrics for the Print Engine.

    Thread-safe. Runs an optional background thread for auto-collection.
    Can also be called manually via `collect()`.
    """

    def __init__(
        self,
        app_service: Optional[Any] = None,
        collection_interval_seconds: int = 15,
    ):
        self.app_service = app_service
        self.interval = collection_interval_seconds

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        # Rolling history for trend analysis
        self._history: Deque[SystemMetrics] = deque(maxlen=120)  # 30 min @ 15s

        # Job completion timestamps for JPM calculation
        self._job_completions: Deque[float] = deque(maxlen=1000)
        self._print_durations: Deque[float] = deque(maxlen=500)
        self._queue_durations: Deque[float] = deque(maxlen=500)

        self._current: SystemMetrics = SystemMetrics()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="MetricsCollector", daemon=True
        )
        self._thread.start()
        logger.info("MetricsCollector started (interval=%ds)", self.interval)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    # ------------------------------------------------------------------
    # Public data access
    # ------------------------------------------------------------------

    def get_current(self) -> SystemMetrics:
        with self._lock:
            return self._current

    def get_history(self, count: int = 60) -> List[Dict[str, Any]]:
        with self._lock:
            items = list(self._history)[-count:]
        return [m.to_dict() for m in items]

    def record_job_completed(self, print_ms: float = 0.0, queue_ms: float = 0.0) -> None:
        """Record a completed print job for throughput metrics."""
        with self._lock:
            self._job_completions.append(time.time())
            if print_ms > 0:
                self._print_durations.append(print_ms)
            if queue_ms > 0:
                self._queue_durations.append(queue_ms)

    def record_job_failed(self) -> None:
        with self._lock:
            self._current.total_jobs_failed += 1

    # ------------------------------------------------------------------
    # Collection
    # ------------------------------------------------------------------

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self.collect()
            self._stop_event.wait(self.interval)

    def collect(self) -> SystemMetrics:
        """Collect a fresh metrics snapshot and store it in history."""
        m = SystemMetrics()
        m.timestamp = time.time()

        # --- System resources ---
        try:
            import psutil
            m.cpu_percent = psutil.cpu_percent(interval=0.5)
            mem = psutil.virtual_memory()
            m.memory_percent = mem.percent
            m.memory_available_mb = mem.available / (1024 * 1024)
            disk = psutil.disk_usage(".")
            m.disk_free_mb = disk.free / (1024 * 1024)
            m.disk_percent = disk.percent
        except ImportError:
            pass
        except Exception as exc:
            logger.debug("psutil metrics error: %s", exc)

        with self._lock:
            # --- Jobs per minute (rolling 60s window) ---
            cutoff = time.time() - 60
            recent = [t for t in self._job_completions if t >= cutoff]
            m.jobs_per_minute = len(recent)

            # --- Average durations ---
            if self._print_durations:
                m.avg_print_ms = sum(self._print_durations) / len(self._print_durations)
            if self._queue_durations:
                m.avg_queue_ms = sum(self._queue_durations) / len(self._queue_durations)

            m.total_jobs_completed = len(self._job_completions)
            m.total_jobs_failed = self._current.total_jobs_failed

        # --- Queue length ---
        if self.app_service:
            try:
                jm = getattr(self.app_service, "job_manager", None)
                if jm:
                    jobs = jm.list_jobs()
                    m.queue_length = len([j for j in jobs if getattr(j, "status", "") in ("PENDING", "QUEUED")])
                worker = getattr(self.app_service, "queue_worker", None)
                if worker:
                    m.active_workers = getattr(worker, "worker_count", 1) if getattr(getattr(worker, "_thread", None), "is_alive", lambda: False)() else 0
            except Exception as exc:
                logger.debug("Queue metrics error: %s", exc)

        with self._lock:
            self._current = m
            self._history.append(m)

        return m
