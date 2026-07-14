"""PyInstaller build script for NextoraPrintManager.exe.

Produces a single-file Windows GUI executable for the Desktop Print Manager.

Usage:
    python installer/build_manager.py

Output:
    dist/NextoraPrintManager.exe
"""

import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)

# Entry-point: a thin launcher that starts NextoraDesktopApp
LAUNCHER = os.path.join(ROOT, "installer", "_manager_launcher.py")
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build")
ASSETS = os.path.join(ROOT, "assets")
ICON = os.path.join(ASSETS, "icon.ico")


def build():
    icon_args = ["--icon", ICON] if os.path.exists(ICON) else []

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",           # No console window
        "--name", "NextoraPrintManager",
        "--distpath", DIST,
        "--workpath", BUILD,
        "--specpath", BUILD,
        "--hidden-import", "customtkinter",
        "--hidden-import", "pystray",
        "--hidden-import", "PIL",
        "--hidden-import", "PIL._imagingtk",
        "--hidden-import", "PIL.Image",
        "--hidden-import", "PIL.ImageDraw",
        "--hidden-import", "PIL.ImageFont",
        "--hidden-import", "app.gui",
        "--hidden-import", "app.gui.main_window",
        "--hidden-import", "app.gui.views",
        "--hidden-import", "win32gui",
        "--hidden-import", "win32con",
        "--hidden-import", "win32api",
        "--add-data", f"{ASSETS}{os.pathsep}assets",
        *icon_args,
        LAUNCHER,
    ]
    print("Building NextoraPrintManager.exe ...")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode == 0:
        print(f"\n✓  NextoraPrintManager.exe built → {DIST}/NextoraPrintManager.exe")
    else:
        print("\n✗  Build failed — check output above")
        sys.exit(result.returncode)


if __name__ == "__main__":
    build()
