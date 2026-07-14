"""Windows Event Log integration for Nextora Print Service.

Writes structured Info / Warning / Error entries under the
'Nextora Print Service' source in the Windows Application event log.
"""

import logging
import sys

logger = logging.getLogger("nextora_print_service.windows_service.event_log")

_SOURCE = "Nextora Print Service"
_EVENT_ID_INFO = 1000
_EVENT_ID_WARNING = 2000
_EVENT_ID_ERROR = 3000

# Category IDs (optional — purely cosmetic in Event Viewer)
_CATEGORY_SERVICE = 1
_CATEGORY_PRINTER = 2
_CATEGORY_QUEUE = 3


class NextoraEventLog:
    """Thread-safe Windows Event Log writer.

    Falls back to Python logging when running outside Windows or when
    pywin32 is not available (e.g. during pytest on Linux CI).
    """

    def __init__(self, source: str = _SOURCE):
        self.source = source
        self._available = False
        if sys.platform == "win32":
            try:
                import win32evtlog  # noqa: F401
                import win32evtlogutil  # noqa: F401
                self._available = True
            except ImportError:
                logger.debug("pywin32 not available — falling back to Python logging")

    # ------------------------------------------------------------------
    # Registration helpers (call once during service install / post-install)
    # ------------------------------------------------------------------

    def register_source(self) -> bool:
        """Register this application as an Event Log source in the registry."""
        if not self._available:
            return False
        try:
            import win32evtlogutil
            win32evtlogutil.AddSourceToRegistry(
                appName=self.source,
                msgDLL=r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\EventLogMessages.dll",
                eventLogType="Application",
            )
            logger.info("Windows Event Log source '%s' registered", self.source)
            return True
        except Exception as exc:
            logger.debug("Could not register Event Log source: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Public log methods
    # ------------------------------------------------------------------

    def log_info(self, message: str, event_id: int = _EVENT_ID_INFO) -> None:
        """Write an EVENTLOG_INFORMATION_TYPE entry."""
        self._write(message, event_type="INFORMATION", event_id=event_id)

    def log_warning(self, message: str, event_id: int = _EVENT_ID_WARNING) -> None:
        """Write an EVENTLOG_WARNING_TYPE entry."""
        self._write(message, event_type="WARNING", event_id=event_id)

    def log_error(self, message: str, event_id: int = _EVENT_ID_ERROR) -> None:
        """Write an EVENTLOG_ERROR_TYPE entry."""
        self._write(message, event_type="ERROR", event_id=event_id)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _write(self, message: str, event_type: str, event_id: int) -> None:
        if self._available:
            try:
                import win32con
                import win32evtlogutil

                type_map = {
                    "INFORMATION": win32con.EVENTLOG_INFORMATION_TYPE,
                    "WARNING": win32con.EVENTLOG_WARNING_TYPE,
                    "ERROR": win32con.EVENTLOG_ERROR_TYPE,
                }
                win32evtlogutil.ReportEvent(
                    appName=self.source,
                    eventID=event_id,
                    eventType=type_map.get(event_type, win32con.EVENTLOG_INFORMATION_TYPE),
                    strings=[message],
                    data=None,
                )
            except Exception as exc:
                logger.debug("Event log write failed (%s): %s", event_type, exc)

        # Always mirror to Python logger
        {
            "INFORMATION": logger.info,
            "WARNING": logger.warning,
            "ERROR": logger.error,
        }.get(event_type, logger.info)(
            "[EventLog:%s] %s", event_type, message
        )


# Module-level singleton
event_log = NextoraEventLog()
