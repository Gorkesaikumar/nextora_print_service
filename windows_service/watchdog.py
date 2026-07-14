"""Service watchdog for Nextora Print Service.

Polls the FastAPI /health endpoint on a configurable interval.
When the engine is detected as unhealthy it writes a status flag file
that the Desktop Manager watches, enabling cross-process notification
without a network dependency.
"""

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

logger = logging.getLogger("nextora_print_service.windows_service.watchdog")

# Flag file consumed by Desktop Manager (NextoraPrintManager.exe)
_DEFAULT_FLAG_DIR = Path(os.environ.get("APPDATA", ".")) / "Nextora" / "PrintService"
_FLAG_FILE = _DEFAULT_FLAG_DIR / "service_status.json"


class ServiceWatchdog:
    """Lightweight health-poller that survives engine restarts.

    Writes `service_status.json` into %APPDATA%/Nextora/PrintService/ so the
    Desktop Manager can display live service state without a direct connection.
    """

    def __init__(
        self,
        health_url: str = "http://127.0.0.1:8989/health",
        interval_seconds: int = 30,
        flag_dir: Path = _DEFAULT_FLAG_DIR,
    ):
        self.health_url = health_url
        self.interval_seconds = interval_seconds
        self.flag_dir = Path(flag_dir)
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._consecutive_failures = 0
        self._last_status: dict = {}

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the watchdog background thread."""
        self.flag_dir.mkdir(parents=True, exist_ok=True)
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="NextoraWatchdog",
            daemon=True,
        )
        self._thread.start()
        logger.info("Watchdog started (interval=%ds, url=%s)", self.interval_seconds, self.health_url)

    def stop(self) -> None:
        """Signal the watchdog to stop."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        logger.info("Watchdog stopped")

    # ------------------------------------------------------------------
    # Poll loop
    # ------------------------------------------------------------------

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self._poll()
            self._stop_event.wait(self.interval_seconds)

    def _poll(self) -> None:
        try:
            with urllib.request.urlopen(self.health_url, timeout=5) as resp:
                data = json.loads(resp.read().decode())
                is_healthy = data.get("status") == "ok"
        except Exception as exc:
            logger.debug("Health poll failed: %s", exc)
            is_healthy = False
            data = {"status": "unreachable", "error": str(exc)}

        if is_healthy:
            self._consecutive_failures = 0
        else:
            self._consecutive_failures += 1
            logger.warning(
                "Service health check FAILED (consecutive=%d): %s",
                self._consecutive_failures,
                data.get("error", "unknown"),
            )

        self._write_status_flag(is_healthy, data)

    def _write_status_flag(self, is_healthy: bool, detail: dict) -> None:
        status = {
            "healthy": is_healthy,
            "consecutive_failures": self._consecutive_failures,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "detail": detail,
        }
        try:
            tmp = self.flag_dir / "service_status.tmp"
            flag = self.flag_dir / "service_status.json"
            tmp.write_text(json.dumps(status, indent=2), encoding="utf-8")
            tmp.replace(flag)  # Atomic replace avoids partial-read by Desktop Manager
        except Exception as exc:
            logger.debug("Could not write status flag: %s", exc)
        self._last_status = status

    # ------------------------------------------------------------------
    # Helpers for Desktop Manager to read flag
    # ------------------------------------------------------------------

    @staticmethod
    def read_status(flag_dir: Path = _DEFAULT_FLAG_DIR) -> dict:
        """Read the latest service status from the flag file (non-blocking)."""
        flag = Path(flag_dir) / "service_status.json"
        try:
            return json.loads(flag.read_text(encoding="utf-8"))
        except Exception:
            return {"healthy": None, "timestamp": None}
