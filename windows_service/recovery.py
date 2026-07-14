"""Windows Service crash-recovery configurator for Nextora Print Service.

Configures automatic restart-on-failure via `sc.exe failure` with an
escalating back-off strategy:
  Failure 1 → restart after   5 s
  Failure 2 → restart after  30 s
  Failure 3 → restart after  60 s
  Reset failure counter after 24 h (86 400 s)
"""

import logging
import subprocess
import sys

logger = logging.getLogger("nextora_print_service.windows_service.recovery")

_SERVICE_NAME = "NextoraPrintService"


def configure_recovery(service_name: str = _SERVICE_NAME) -> bool:
    """Configure Windows Service failure-recovery actions via sc.exe.

    Args:
        service_name: The SCM service name (default: NextoraPrintService)

    Returns:
        True if configuration succeeded, False otherwise.
    """
    if sys.platform != "win32":
        logger.debug("configure_recovery: skipped (not Windows)")
        return False

    # sc failure <name> reset=86400 actions=restart/5000/restart/30000/restart/60000
    cmd = [
        "sc", "failure", service_name,
        "reset=", "86400",
        "actions=", "restart/5000/restart/30000/restart/60000",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if result.returncode == 0:
            logger.info("Service recovery configured for '%s'", service_name)
            return True
        else:
            logger.warning(
                "sc failure returned code %d: %s",
                result.returncode,
                result.stderr.strip(),
            )
            return False
    except FileNotFoundError:
        logger.warning("sc.exe not found — cannot configure service recovery")
        return False
    except Exception as exc:
        logger.error("configure_recovery failed: %s", exc)
        return False


def enable_failure_flag(service_name: str = _SERVICE_NAME) -> bool:
    """Enable the 'Restart on failure even after clean exit' flag (flag=1)."""
    if sys.platform != "win32":
        return False
    try:
        result = subprocess.run(
            ["sc", "failureflag", service_name, "1"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return result.returncode == 0
    except Exception as exc:
        logger.debug("enable_failure_flag error: %s", exc)
        return False
