"""Nextora Print Service — Windows Service Host.

Wraps the FastAPI/Uvicorn application in a pywin32 Windows Service so that
it runs without a logged-in user, starts automatically at boot, and restarts
automatically after crashes.

Usage (run as Administrator):
    # Install
    python -m windows_service.service install
    python -m windows_service.service start
    # Uninstall
    python -m windows_service.service remove
    # Debug (foreground)
    python -m windows_service.service debug
"""

import logging
import os
import sys
import threading

logger = logging.getLogger("nextora_print_service.windows_service")


# ---------------------------------------------------------------------------
# Graceful fallback for non-Windows / CI environments
# ---------------------------------------------------------------------------

_WIN32_AVAILABLE = sys.platform == "win32"
try:
    import win32service
    import win32serviceutil
    import win32event
    import servicemanager
    _WIN32_AVAILABLE = True
except ImportError:
    _WIN32_AVAILABLE = False

from windows_service.event_log import NextoraEventLog
from windows_service.watchdog import ServiceWatchdog


_SERVICE_NAME = "NextoraPrintService"
_SERVICE_DISPLAY = "Nextora Print Service"
_SERVICE_DESCRIPTION = "Nextora Restaurant POS Print Engine — manages receipt & kitchen printing."
_CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")


def _run_uvicorn(stop_event: threading.Event) -> None:
    """Target function for the Uvicorn worker thread."""
    import json

    # Load port from config
    port = 8989
    try:
        with open(_CONFIG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
            port = cfg.get("app", {}).get("service_port", 8989)
    except Exception:
        pass

    try:
        import uvicorn
        from main import app  # noqa: F401 — triggers create_app()

        config = uvicorn.Config(
            app="main:app",
            host="127.0.0.1",
            port=port,
            log_level="info",
            loop="asyncio",
        )
        server = uvicorn.Server(config)

        # Patch server exit so it honours our stop_event
        original_should_exit = server.should_exit

        def _should_exit():
            return stop_event.is_set() or original_should_exit

        server.should_exit = _should_exit  # type: ignore[assignment]
        server.run()
    except Exception as exc:
        logger.error("Uvicorn crashed: %s", exc, exc_info=True)
        # Signal the service to trigger SCM failure → auto-restart
        stop_event.set()


# ---------------------------------------------------------------------------
# pywin32 Windows Service class
# ---------------------------------------------------------------------------

if _WIN32_AVAILABLE:

    class NextoraPrintWindowsService(win32serviceutil.ServiceFramework):
        """pywin32 Windows Service wrapper for Nextora Print Engine."""

        _svc_name_ = _SERVICE_NAME
        _svc_display_name_ = _SERVICE_DISPLAY
        _svc_description_ = _SERVICE_DESCRIPTION
        _svc_start_type_ = win32service.SERVICE_AUTO_START

        def __init__(self, args):
            super().__init__(args)
            # pywin32 creates self.hWaitStop as a Win32 manual-reset event
            # that SCM signals when stop is requested. We also keep a threading
            # Event so _run_uvicorn can check it without importing win32event.
            self._stop_event = threading.Event()
            self._evtlog = NextoraEventLog()
            self._watchdog = ServiceWatchdog()
            self._thread: threading.Thread | None = None

        def SvcStop(self):
            """Called by SCM when the service is stopped."""
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            logger.info("Stop signal received")
            self._evtlog.log_info("Nextora Print Service stopping...")
            self._stop_event.set()
            self._watchdog.stop()
            # Signal the Win32 wait handle so SvcDoRun unblocks immediately
            win32event.SetEvent(self.hWaitStop)

        def SvcDoRun(self):
            """Main service entry point — runs until SvcStop is called."""
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, ""),
            )
            self._evtlog.log_info("Nextora Print Service started")
            logger.info("Windows service started")

            # Start watchdog
            self._watchdog.start()

            # Run Uvicorn in a daemon thread
            self._thread = threading.Thread(
                target=_run_uvicorn,
                args=(self._stop_event,),
                name="UvicornWorker",
                daemon=True,
            )
            self._thread.start()

            # Block on the SCM-provided stop handle (hWaitStop).
            # SvcStop sets it via win32event.SetEvent(self.hWaitStop).
            while not self._stop_event.is_set():
                rc = win32event.WaitForSingleObject(self.hWaitStop, 5000)
                if rc == win32event.WAIT_OBJECT_0:
                    break  # Stop signalled

            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=10)

            self._evtlog.log_info("Nextora Print Service stopped cleanly")


# ---------------------------------------------------------------------------
# Standalone entry-point
# ---------------------------------------------------------------------------

def main():
    """Entry point for `python -m windows_service.service <command>`."""
    if not _WIN32_AVAILABLE:
        print("ERROR: This command requires Windows and pywin32.", file=sys.stderr)
        sys.exit(1)

    if len(sys.argv) == 1:
        # Started directly by SCM (no args) — hand off to servicemanager
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(NextoraPrintWindowsService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        win32serviceutil.HandleCommandLine(NextoraPrintWindowsService)


if __name__ == "__main__":
    main()
