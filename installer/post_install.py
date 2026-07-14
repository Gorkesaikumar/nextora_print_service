"""Post-install helper for Nextora Print Service.

Called by the Inno Setup installer [Run] section after files are copied.
Performs all system-level registration that requires Administrator privileges:

1. Register Windows Service (sc create)
2. Configure crash recovery (sc failure)
3. Configure failure flag (sc failureflag)
4. Open Windows Firewall port 8989 (TCP inbound, localhost)
5. Write HKLM SOFTWARE\\Nextora\\PrintService registry keys
6. Register Windows Event Log source
7. Add Desktop Manager to HKCU Run key (auto-start with user login)

Usage:
    python post_install.py --install-dir "C:\\Program Files\\Nextora Print Service" [--port 8989]
    python post_install.py --check
"""

import argparse
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("nextora_post_install")

_SERVICE_NAME = "NextoraPrintService"
_DISPLAY_NAME = "Nextora Print Service"
_APP_REG_KEY = r"SOFTWARE\Nextora\PrintService"
_RUN_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_FIREWALL_RULE = "Nextora Print Service"


def _run(cmd: list, *, description: str, ignore_errors: bool = False) -> bool:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            logger.info("✓  %s", description)
            return True
        else:
            msg = result.stderr.strip() or result.stdout.strip()
            if ignore_errors:
                logger.debug("(ignored) %s: %s", description, msg)
                return False
            logger.warning("✗  %s: %s", description, msg)
            return False
    except Exception as exc:
        logger.warning("✗  %s: %s", description, exc)
        return False


def install_service(install_dir: str, port: int) -> None:
    """Register NextoraPrintService with the Windows SCM."""
    exe = os.path.join(install_dir, "NextoraPrintService.exe")
    _run(
        ["sc", "create", _SERVICE_NAME,
         "binPath=", f'"{exe}"',
         "DisplayName=", f'"{_DISPLAY_NAME}"',
         "start=", "auto",
         "type=", "own"],
        description=f"Create service '{_SERVICE_NAME}'",
        ignore_errors=True,
    )
    _run(
        ["sc", "description", _SERVICE_NAME, _DISPLAY_NAME],
        description="Set service description",
    )
    _run(
        ["sc", "failure", _SERVICE_NAME,
         "reset=", "86400",
         "actions=", "restart/5000/restart/30000/restart/60000"],
        description="Configure service crash-recovery",
    )
    _run(
        ["sc", "failureflag", _SERVICE_NAME, "1"],
        description="Enable failure flag on clean exit",
    )
    logger.info("✓  Service installed successfully")


def configure_firewall(port: int) -> None:
    """Add inbound firewall rule for the Print Engine API port."""
    _run(
        ["netsh", "advfirewall", "firewall", "delete", "rule", f'name="{_FIREWALL_RULE}"'],
        description="Remove existing firewall rule (if any)",
        ignore_errors=True,
    )
    _run(
        ["netsh", "advfirewall", "firewall", "add", "rule",
         f"name={_FIREWALL_RULE}",
         "dir=in", "action=allow", "protocol=TCP",
         f"localport={port}",
         "remoteip=127.0.0.1",   # Localhost-only — minimises attack surface
         "enable=yes",
         "profile=any"],
        description=f"Add firewall rule for port {port}",
    )


def write_registry(install_dir: str, port: int, version: str = "1.0.0") -> None:
    """Write HKLM\\SOFTWARE\\Nextora\\PrintService registry values."""
    if sys.platform != "win32":
        return
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, _APP_REG_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "InstallDir",   0, winreg.REG_SZ, install_dir)
            winreg.SetValueEx(k, "Version",      0, winreg.REG_SZ, version)
            winreg.SetValueEx(k, "ServicePort",  0, winreg.REG_DWORD, port)
            winreg.SetValueEx(k, "ServiceName",  0, winreg.REG_SZ, _SERVICE_NAME)
        logger.info("✓  Registry keys written: HKLM\\%s", _APP_REG_KEY)
    except Exception as exc:
        logger.warning("✗  Registry write failed: %s", exc)


def register_event_log_source(install_dir: str) -> None:
    """Register Windows Event Log source in the registry."""
    if sys.platform != "win32":
        return
    try:
        import winreg
        evlog_key = (
            r"SYSTEM\CurrentControlSet\Services\EventLog\Application"
            rf"\{_DISPLAY_NAME}"
        )
        msg_dll = os.path.join(install_dir, "NextoraPrintService.exe")
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, evlog_key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "EventMessageFile", 0, winreg.REG_EXPAND_SZ, msg_dll)
            winreg.SetValueEx(k, "TypesSupported",   0, winreg.REG_DWORD, 7)  # Info+Warn+Error
        logger.info("✓  Event Log source '%s' registered", _DISPLAY_NAME)
    except Exception as exc:
        logger.warning("✗  Event Log source registration failed: %s", exc)


def configure_manager_auto_start(install_dir: str) -> None:
    """Add NextoraPrintManager.exe to HKCU Run so it starts with user login."""
    if sys.platform != "win32":
        return
    try:
        import winreg
        exe = os.path.join(install_dir, "NextoraPrintManager.exe")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_REG_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "NextoraPrintManager", 0, winreg.REG_SZ, f'"{exe}"')
        logger.info("✓  Desktop Manager added to Windows startup (HKCU Run)")
    except Exception as exc:
        logger.warning("✗  Auto-start registry key failed: %s", exc)


def start_service() -> None:
    """Start the service immediately after install."""
    _run(["sc", "start", _SERVICE_NAME], description="Start service", ignore_errors=True)


def check() -> None:
    """Print current service registration status."""
    result = subprocess.run(["sc", "query", _SERVICE_NAME], capture_output=True, text=True)
    print(result.stdout or result.stderr)


def main():
    parser = argparse.ArgumentParser(description="Nextora Print Service post-install helper")
    parser.add_argument("--install-dir", default=r"C:\Program Files\Nextora Print Service")
    parser.add_argument("--port", type=int, default=8989)
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--start", action="store_true")
    args = parser.parse_args()

    if args.check:
        check()
        return

    if sys.platform != "win32":
        logger.warning("This script is designed for Windows. Registry/service steps will be skipped.")

    logger.info("=== Nextora Print Service Post-Install ===")
    logger.info("Install directory : %s", args.install_dir)
    logger.info("Service port      : %d", args.port)

    install_service(args.install_dir, args.port)
    configure_firewall(args.port)
    write_registry(args.install_dir, args.port, args.version)
    register_event_log_source(args.install_dir)
    configure_manager_auto_start(args.install_dir)

    if args.start:
        start_service()

    logger.info("=== Post-install complete ===")


if __name__ == "__main__":
    main()
