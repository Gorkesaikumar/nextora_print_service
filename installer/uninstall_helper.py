"""Uninstall helper for Nextora Print Service.

Called by the Inno Setup uninstaller [UninstallRun] section.
Cleanly reverses all system-level changes made by post_install.py.

Usage:
    python uninstall_helper.py [--keep-config] [--keep-logs] [--install-dir DIR]
"""

import argparse
import logging
import os
import subprocess
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("nextora_uninstall")

_SERVICE_NAME = "NextoraPrintService"
_APP_REG_KEY = r"SOFTWARE\Nextora\PrintService"
_RUN_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_FIREWALL_RULE = "Nextora Print Service"
_DEFAULT_INSTALL_DIR = r"C:\Program Files\Nextora Print Service"
_APPDATA_DIR = Path(os.environ.get("APPDATA", ".")) / "Nextora" / "PrintService"


def _run(cmd: list, *, description: str) -> bool:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            logger.info("✓  %s", description)
        else:
            logger.debug("(skipped) %s: %s", description, result.stderr.strip())
        return result.returncode == 0
    except Exception as exc:
        logger.debug("(error) %s: %s", description, exc)
        return False


def stop_and_remove_service() -> None:
    _run(["sc", "stop", _SERVICE_NAME], description="Stop service")
    _run(["sc", "delete", _SERVICE_NAME], description="Delete service from SCM")


def remove_firewall_rule() -> None:
    _run(
        ["netsh", "advfirewall", "firewall", "delete", "rule", f"name={_FIREWALL_RULE}"],
        description="Remove firewall rule",
    )


def remove_registry(keep_config: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        import winreg

        # Remove HKLM\SOFTWARE\Nextora\PrintService
        try:
            winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, _APP_REG_KEY)
            logger.info("✓  HKLM registry key removed")
        except FileNotFoundError:
            pass

        # Remove HKCU Run auto-start entry
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_REG_KEY, 0, winreg.KEY_SET_VALUE) as k:
                try:
                    winreg.DeleteValue(k, "NextoraPrintManager")
                    logger.info("✓  Desktop Manager auto-start removed from HKCU Run")
                except FileNotFoundError:
                    pass
        except Exception:
            pass

        # Remove Event Log source
        evlog_key = (
            r"SYSTEM\CurrentControlSet\Services\EventLog\Application"
            r"\Nextora Print Service"
        )
        try:
            winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, evlog_key)
            logger.info("✓  Windows Event Log source removed")
        except FileNotFoundError:
            pass
    except Exception as exc:
        logger.debug("Registry cleanup error: %s", exc)


def remove_appdata_files(keep_config: bool, keep_logs: bool) -> None:
    """Remove application data from %APPDATA%\\Nextora\\PrintService\\"""
    if not _APPDATA_DIR.exists():
        return

    for item in _APPDATA_DIR.iterdir():
        try:
            name = item.name.lower()
            if keep_config and name in ("config.json", "printer_profiles.db"):
                logger.info("✓  Keeping user file: %s", item.name)
                continue
            if keep_logs and name == "logs":
                logger.info("✓  Keeping logs directory")
                continue
            if item.is_dir():
                import shutil
                shutil.rmtree(item, ignore_errors=True)
            else:
                item.unlink(missing_ok=True)
        except Exception as exc:
            logger.debug("Could not remove %s: %s", item, exc)

    # Remove APPDATA dir if now empty and we are not keeping anything
    if not keep_config and not keep_logs:
        try:
            _APPDATA_DIR.rmdir()
        except OSError:
            pass  # Not empty — that is fine


def main():
    parser = argparse.ArgumentParser(description="Nextora Print Service uninstaller")
    parser.add_argument("--keep-config", action="store_true", help="Preserve config.json and database")
    parser.add_argument("--keep-logs", action="store_true", help="Preserve log files")
    parser.add_argument("--install-dir", default=_DEFAULT_INSTALL_DIR)
    args = parser.parse_args()

    logger.info("=== Nextora Print Service Uninstaller ===")
    logger.info("Keep config  : %s", args.keep_config)
    logger.info("Keep logs    : %s", args.keep_logs)

    stop_and_remove_service()
    remove_firewall_rule()
    remove_registry(keep_config=args.keep_config)
    remove_appdata_files(keep_config=args.keep_config, keep_logs=args.keep_logs)

    logger.info("=== Uninstall complete ===")


if __name__ == "__main__":
    main()
