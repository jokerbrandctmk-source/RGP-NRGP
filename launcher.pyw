"""Standalone Windows Desktop Launcher for IMET GateFlow ERP.

Starts the local Python/SQLite backend on 127.0.0.1:8080 (if not already running)
and opens GateFlow ERP in its own standalone desktop window (no browser tabs/URL bar).
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "8080"))
URL = f"http://{HOST}:{PORT}"


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.6):
            return True
    except OSError:
        return False


def _find_app_browser() -> str | None:
    candidates = [
        shutil.which("msedge"),
        shutil.which("chrome"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    return None


def _start_server() -> None:
    import server

    server.run_server(host=HOST, port=PORT)


def main() -> None:
    os.chdir(str(BASE_DIR))

    # Under pythonw.exe, sys.stdout/sys.stderr are None — redirect to a local log file
    # so server logging/prints never crash the offline desktop app.
    log_dir = BASE_DIR / "data"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = open(log_dir / "gateflow_desktop.log", "a", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = log_file
    if sys.stderr is None:
        sys.stderr = log_file

    if not _is_port_open(HOST, PORT):
        t = threading.Thread(target=_start_server, daemon=True)
        t.start()
        for _ in range(60):
            if _is_port_open(HOST, PORT):
                break
            time.sleep(0.15)

    browser = _find_app_browser()
    if browser:
        # Dedicated profile dir ensures Chrome/Edge opens cleanly in its own standalone window
        # and doesn't immediately exit when handing off to an existing browser process.
        profile_dir = BASE_DIR / "data" / "desktop_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen(
            [
                browser,
                f"--app={URL}/?installed=1",
                f"--user-data-dir={profile_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--start-maximized",
            ]
        )
        # Keep local backend alive while the desktop window is open
        try:
            proc.wait()
        except KeyboardInterrupt:
            pass
    else:
        webbrowser.open(URL)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
