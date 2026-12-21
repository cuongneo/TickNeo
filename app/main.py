"""Điểm khởi chạy ứng dụng Việc Cần Làm (pywebview + FastAPI)."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request

import uvicorn
import webview

from app.config import APPDATA_DIR, APP_NAME, APP_TITLE, STATIC_DIR, load_settings
from app.server import api, register_quit_app_callback, register_show_window_callback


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


_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _running_port_file():
    return APPDATA_DIR / "running.port"


def _notify_existing_instance(show_window: bool) -> bool:
    """Nếu TickNeo đã đang chạy ngầm -> đánh thức cửa sổ cũ lên, tránh mở trùng 2 app."""
    pf = _running_port_file()
    if not pf.exists():
        return False
    try:
        old_port = int(pf.read_text(encoding="utf-8").strip())
        if old_port <= 0:
            return False
        if show_window:
            req = urllib.request.Request(f"http://127.0.0.1:{old_port}/api/window/show", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
        else:
            req = urllib.request.Request(f"http://127.0.0.1:{old_port}/api/info", method="GET")
        with _LOCAL_OPENER.open(req, timeout=1.5) as resp:
            return resp.status == 200
    except Exception:
        return False


def _start_system_tray(port: int, on_show, on_quit):
    """Tạo biểu tượng TickNeo ở khay hệ thống (System Tray) để mở lại hoặc thoát hẳn."""
    try:
        import pystray
        from PIL import Image
    except Exception:
        return None

    icon_path = STATIC_DIR / "icon-192.png"
    try:
        img = Image.open(icon_path).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS) if icon_path.exists() else Image.new("RGBA", (64, 64), (245, 201, 107, 255))
    except Exception:
        return None

    def _sync_cloud(_icon, _item):
        def worker():
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/api/cloud/sync", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                _LOCAL_OPENER.open(req, timeout=10.0)
            except Exception:
                pass
        threading.Thread(target=worker, daemon=True).start()

    menu = pystray.Menu(
        pystray.MenuItem("🪟 Mở cửa sổ TickNeo", lambda _i, _it: on_show(), default=True),
        pystray.MenuItem("🔄 Đồng bộ Cloud ngay", _sync_cloud),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("❌ Thoát hẳn TickNeo", lambda _i, _it: on_quit()),
    )
    tray = pystray.Icon(APP_NAME, img, "TickNeo — Đang chạy ngầm", menu)
    try:
        tray.run_detached()
        return tray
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

    start_minimized = "--minimized" in sys.argv
    if _notify_existing_instance(show_window=not start_minimized):
        return

    port = _find_free_port()
    try:
        APPDATA_DIR.mkdir(parents=True, exist_ok=True)
        _running_port_file().write_text(str(port), encoding="utf-8")
    except Exception:
        pass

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
        hidden=start_minimized,
        js_api=bridge,
    )
    bridge.set_window(win)

    force_quit = [False]
    tray_ref = [None]
    overlay_ref: list[subprocess.Popen | None] = [_spawn_overlay(port)]

    def _overlay_watchdog() -> None:
        while not force_quit[0]:
            time.sleep(5.0)
            if force_quit[0]:
                break
            proc = overlay_ref[0]
            if proc is None or proc.poll() is not None:
                overlay_ref[0] = _spawn_overlay(port)

    threading.Thread(target=_overlay_watchdog, daemon=True).start()

    def _bring_to_front() -> None:
        try:
            win.show()
            win.restore()
        except Exception:
            pass

    def _quit_app() -> None:
        force_quit[0] = True
        try:
            if tray_ref[0] is not None:
                tray_ref[0].stop()
        except Exception:
            pass
        if overlay_ref[0] is not None:
            try:
                overlay_ref[0].terminate()
            except Exception:
                pass
        try:
            pf = _running_port_file()
            if pf.exists():
                pf.unlink()
        except Exception:
            pass
        try:
            win.destroy()
        except Exception:
            pass
        os._exit(0)

    def _on_closing():
        if force_quit[0]:
            return True
        if load_settings().get("minimize_to_tray", True):
            try:
                win.hide()
            except Exception:
                pass
            return False
        return True

    win.events.closing += _on_closing
    register_show_window_callback(_bring_to_front)
    register_quit_app_callback(_quit_app)
    tray_ref[0] = _start_system_tray(port, _bring_to_front, _quit_app)

    try:
        webview.start()
    finally:
        _quit_app()


if __name__ == "__main__":
    main()
