"""Điểm khởi chạy ứng dụng Việc Cần Làm (pywebview + FastAPI)."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time

import uvicorn
import webview

from app.config import APP_TITLE
from app.server import api, register_show_window_callback


def _ensure_stdio() -> None:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_port(port: int, timeout: float = 12.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def _start_server(port: int) -> None:
    _ensure_stdio()
    config = uvicorn.Config(
        api,
        host="127.0.0.1",
        port=port,
        log_config=None,
        access_log=False,
    )
    uvicorn.Server(config).run()


class WindowBridge:
    """Cầu nối JS <-> Python để chọn file / thư mục Project qua hộp thoại hệ điều hành."""

    def __init__(self) -> None:
        self._window = None

    def set_window(self, window) -> None:
        self._window = window

    def choose_md_file(self) -> dict:
        if sys.platform != "win32" and self._window is not None:
            res = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("Markdown / Text (*.md;*.txt)", "All files (*.*)"),
            )
            selected = res[0] if res else ""
            return {"ok": bool(selected), "path": selected}
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askopenfilename(
            title="Chọn file nguồn Markdown (.md / .txt)",
            filetypes=[("Markdown / Text", "*.md *.txt"), ("Tất cả file", "*.*")],
        )
        root.destroy()
        return {"ok": bool(selected), "path": selected}

    def choose_folder(self) -> dict:
        if sys.platform != "win32" and self._window is not None:
            res = self._window.create_file_dialog(webview.FOLDER_DIALOG)
            selected = res[0] if res else ""
            return {"ok": bool(selected), "path": selected}
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askdirectory(title="Chọn thư mục Project / Workspace")
        root.destroy()
        return {"ok": bool(selected), "path": selected}

    def choose_multiple_files(self, initial_dir: str = "") -> dict:
        if sys.platform != "win32" and self._window is not None:
            res = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                directory=initial_dir or "",
                allow_multiple=True,
                file_types=("Markdown / Text (*.md;*.txt)", "All files (*.*)"),
            )
            paths = list(res) if res else []
            return {"ok": bool(paths), "paths": paths}
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askopenfilenames(
            title="Chọn một hoặc nhiều file .md / .txt",
            initialdir=initial_dir or None,
            filetypes=[("Markdown / Text", "*.md *.txt"), ("Tất cả file", "*.*")],
        )
        root.destroy()
        paths = list(selected) if selected else []
        return {"ok": bool(paths), "paths": paths}


def _spawn_overlay(port: int) -> subprocess.Popen | None:
    base_url = f"http://127.0.0.1:{port}"
    try:
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--overlay", base_url]
        else:
            cmd = [sys.executable, "-m", "app.main", "--overlay", base_url]
        kwargs: dict = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = 0x08000000
        return subprocess.Popen(cmd, **kwargs)
    except Exception:
        return None


def main() -> None:
    _ensure_stdio()
    # Tiến trình con chạy Bong bóng nổi + Phím tắt toàn cục + Thêm nhanh
    if "--overlay" in sys.argv:
        idx = sys.argv.index("--overlay")
        base_url = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "http://127.0.0.1:8765"
        from app.quick_overlay import run_quick_overlay
        run_quick_overlay(base_url)
        return

    port = _find_free_port()
    t = threading.Thread(target=_start_server, args=(port,), daemon=True)
    t.start()
    _wait_for_port(port)

    bridge = WindowBridge()
    win = webview.create_window(
        APP_TITLE,
        f"http://127.0.0.1:{port}/",
        width=1260,
        height=840,
        min_size=(820, 580),
        js_api=bridge,
    )
    bridge.set_window(win)

    def _bring_to_front() -> None:
        try:
            win.restore()
            win.show()
        except Exception:
            pass

    register_show_window_callback(_bring_to_front)
    overlay_proc = _spawn_overlay(port)

    try:
        webview.start()
    finally:
        if overlay_proc is not None:
            try:
                overlay_proc.terminate()
            except Exception:
                pass
        os._exit(0)


if __name__ == "__main__":
    main()
