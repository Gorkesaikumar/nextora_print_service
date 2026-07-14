"""PyInstaller build script for NextoraPrintService.exe.

Produces a single-file Windows executable that can be registered as a
Windows Service by the Inno Setup installer / post_install.py.

Usage:
    python installer/build_service.py

Output:
    dist/NextoraPrintService.exe
"""

import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)
ENTRY = os.path.join(ROOT, "windows_service", "service.py")
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build")
CONFIG = os.path.join(ROOT, "config.json")
ASSETS = os.path.join(ROOT, "assets")


def build():
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", "NextoraPrintService",
        "--distpath", DIST,
        "--workpath", BUILD,
        "--specpath", BUILD,
        "--hidden-import", "win32serviceutil",
        "--hidden-import", "win32service",
        "--hidden-import", "win32event",
        "--hidden-import", "servicemanager",
        "--hidden-import", "win32evtlogutil",
        "--hidden-import", "win32con",
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops",
        "--hidden-import", "uvicorn.loops.asyncio",
        "--hidden-import", "uvicorn.protocols",
        "--hidden-import", "uvicorn.protocols.http",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.lifespan",
        "--hidden-import", "uvicorn.lifespan.on",
        "--hidden-import", "fastapi",
        "--hidden-import", "app",
        "--hidden-import", "app.routing",
        "--hidden-import", "app.adapters",
        "--hidden-import", "pydantic",
        "--hidden-import", "sqlalchemy",
        "--hidden-import", "aiosqlite",
        "--add-data", f"{CONFIG}{os.pathsep}.",
        "--add-data", f"{ASSETS}{os.pathsep}assets",
        "--noconsole",
        ENTRY,
    ]
    print("Building NextoraPrintService.exe ...")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode == 0:
        print(f"\n✓  NextoraPrintService.exe built → {DIST}/NextoraPrintService.exe")
    else:
        print("\n✗  Build failed — check output above")
        sys.exit(result.returncode)


if __name__ == "__main__":
    build()
