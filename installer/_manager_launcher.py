"""Launcher entry-point for the Nextora Print Manager desktop application.

This file is the PyInstaller entry-point for NextoraPrintManager.exe.
It reads the service URL from the installed config and launches the GUI.
"""

import json
import os
import sys


def _load_base_url() -> str:
    # Try config.json relative to the exe
    exe_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    for path in [
        os.path.join(exe_dir, "config.json"),
        os.path.join(os.environ.get("APPDATA", "."), "Nextora", "PrintService", "config.json"),
    ]:
        try:
            with open(path, encoding="utf-8") as f:
                cfg = json.load(f)
                port = cfg.get("app", {}).get("service_port", 8989)
                return f"http://127.0.0.1:{port}"
        except Exception:
            continue
    return "http://127.0.0.1:8989"


def main():
    base_url = _load_base_url()
    try:
        from app.gui.main_window import NextoraDesktopApp
        app = NextoraDesktopApp(base_url=base_url, headless=False)
        app.start()
    except Exception as exc:
        import tkinter as tk
        import tkinter.messagebox as msgbox
        root = tk.Tk()
        root.withdraw()
        msgbox.showerror("Nextora Print Manager", f"Failed to launch:\n{exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
