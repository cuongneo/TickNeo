"""Điểm khởi chạy ứng dụng Việc Cần Làm (pywebview + FastAPI)."""

from __future__ import annotations

import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request

import uvicorn
import webview

from app.config import APPDATA_DIR, APP_NAME, APP_TITLE, STATIC_DIR, load_settings, save_settings
from app.server import (
    api,
    register_quit_app_callback,
    register_show_window_callback,
    register_toggle_window_callback,
    register_window_mode_callbacks,
    set_local_api_token,
)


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
        self.dialog_open = False

    def set_window(self, window) -> None:
        self._window = window

    def choose_md_file(self) -> dict:
        self.dialog_open = True
        try:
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
        finally:
            self.dialog_open = False

    def choose_folder(self) -> dict:
        self.dialog_open = True
        try:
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
        finally:
            self.dialog_open = False

    def choose_multiple_files(self, initial_dir: str = "") -> dict:
        self.dialog_open = True
        try:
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
        finally:
            self.dialog_open = False


def _spawn_overlay(port: int, api_token: str) -> subprocess.Popen | None:
    base_url = f"http://127.0.0.1:{port}"
    try:
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--overlay", base_url]
        else:
            cmd = [sys.executable, "-m", "app.main", "--overlay", base_url]
        kwargs: dict = {"env": {**os.environ, "TICKNEO_API_TOKEN": api_token}}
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


def _start_system_tray(port: int, api_token: str, on_show, on_quit):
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
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/cloud/sync",
                    data=b"{}",
                    headers={"Content-Type": "application/json", "X-TickNeo-Token": api_token},
                    method="POST",
                )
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

    api_token = secrets.token_hex(24)
    set_local_api_token(api_token)

    port = _find_free_port()
    try:
        APPDATA_DIR.mkdir(parents=True, exist_ok=True)
        _running_port_file().write_text(str(port), encoding="utf-8")
    except Exception:
        pass

    t = threading.Thread(target=_start_server, args=(port,), daemon=True)
    t.start()
    _wait_for_port(port)

    init_cfg = load_settings()
    init_fw = max(760, int(init_cfg.get("full_width") or 1260))
    init_fh = max(560, int(init_cfg.get("full_height") or 840))
    init_cw = max(400, int(init_cfg.get("compact_width") or 460))
    init_ch = max(520, int(init_cfg.get("compact_height") or 740))

    bridge = WindowBridge()
    win = webview.create_window(
        APP_TITLE,
        f"http://127.0.0.1:{port}/",
        width=init_fw,
        height=init_fh,
        min_size=(400, 520),
        hidden=start_minimized,
        js_api=bridge,
    )
    bridge.set_window(win)

    force_quit = [False]
    tray_ref = [None]
    overlay_ref: list[subprocess.Popen | None] = [_spawn_overlay(port, api_token)]
    win_state = {
        "visible": not start_minimized,
        "mode": "full",
        "compact_size": (init_cw, init_ch),
        "full_size": (init_fw, init_fh),
        "compact_pinned": False,
        "last_shown_ts": 0.0,
        "last_hidden_ts": 0.0,
        "programmatic_resize_until": 0.0,
    }
    _save_size_timer: list[threading.Timer | None] = [None]

    def _persist_size_now(mode_name: str, w: int, h: int) -> None:
        if w < 380 or h < 480:
            return
        key_w, key_h = ("compact_width", "compact_height") if mode_name == "compact" else ("full_width", "full_height")
        state_key = "compact_size" if mode_name == "compact" else "full_size"
        prev = win_state.get(state_key)
        win_state[state_key] = (int(w), int(h))
        if prev == (int(w), int(h)):
            return
        try:
            save_settings({key_w: int(w), key_h: int(h)})
        except Exception:
            pass

    def _snapshot_current_size() -> None:
        if not win_state["visible"]:
            return
        if time.time() < float(win_state.get("programmatic_resize_until", 0.0)):
            return
        try:
            w, h = int(win.width), int(win.height)
            if w >= 380 and h >= 480:
                _persist_size_now(str(win_state["mode"]), w, h)
        except Exception:
            pass

    def _on_resized(w: int, h: int) -> None:
        if not win_state["visible"]:
            return
        if time.time() < float(win_state.get("programmatic_resize_until", 0.0)):
            return
        if w < 380 or h < 480:
            return
        mode_name = str(win_state["mode"])
        state_key = "compact_size" if mode_name == "compact" else "full_size"
        win_state[state_key] = (int(w), int(h))
        if _save_size_timer[0] is not None:
            try:
                _save_size_timer[0].cancel()
            except Exception:
                pass
        t_save = threading.Timer(0.45, lambda mn=mode_name, ww=int(w), hh=int(h): _persist_size_now(mn, ww, hh))
        t_save.daemon = True
        _save_size_timer[0] = t_save
        t_save.start()

    def _get_screen_size() -> tuple[int, int]:
        try:
            if sys.platform == "win32":
                import ctypes
                u32 = ctypes.windll.user32
                return int(u32.GetSystemMetrics(0)), int(u32.GetSystemMetrics(1))
        except Exception:
            pass
        try:
            screens = getattr(webview, "screens", None) or []
            if screens:
                return int(screens[0].width), int(screens[0].height)
        except Exception:
            pass
        return 1920, 1080

    def _apply_window_mode(mode: str, bubble_x: int | None = None, bubble_y: int | None = None) -> dict:
        # Ghi nhận kích thước người dùng vừa kéo trước khi chuyển mode
        _snapshot_current_size()
        sw, sh = _get_screen_size()
        cfg = load_settings()
        target_mode = "compact" if str(mode or "").lower() == "compact" else "full"
        win_state["programmatic_resize_until"] = time.time() + 0.65

        if target_mode == "compact":
            saved_cw, saved_ch = win_state.get("compact_size") or (460, 740)
            cw = min(max(400, int(saved_cw)), max(460, sw - 90))
            ch = min(max(520, int(saved_ch)), max(540, sh - 80))
            bx = bubble_x if bubble_x is not None else cfg.get("bubble_x", sw - 70)
            by = bubble_y if bubble_y is not None else cfg.get("bubble_y", int(sh * 0.62))
            try:
                bx = int(bx)
                by = int(by)
            except Exception:
                bx, by = sw - 70, int(sh * 0.62)

            if (bx + 28) > (sw // 2):
                wx = max(12, bx - cw - 12)
            else:
                wx = min(sw - cw - 12, bx + 66)
            wy = max(24, min(by - ch // 2 + 28, sh - ch - 56))

            try:
                win.on_top = True if win_state["compact_pinned"] else bool(cfg.get("bubble_compact_topmost", True))
            except Exception:
                pass
            try:
                win.resize(cw, ch)
                win.move(wx, wy)
            except Exception:
                pass
        else:
            fw, fh = win_state.get("full_size") or (1260, 840)
            fw = min(max(760, int(fw)), max(920, sw - 40))
            fh = min(max(560, int(fh)), max(640, sh - 80))
            fx = max(16, (sw - fw) // 2)
            fy = max(16, (sh - fh) // 2)
            try:
                win.on_top = False
            except Exception:
                pass
            try:
                win.resize(fw, fh)
                win.move(fx, fy)
            except Exception:
                pass

        try:
            win.show()
            win.restore()
        except Exception:
            pass
        win_state["mode"] = target_mode
        win_state["visible"] = True
        win_state["last_shown_ts"] = time.time()
        return {"visible": True, "mode": target_mode, "pinned": bool(win_state["compact_pinned"])}

    def _hide_window(only_if_compact: bool = False) -> dict:
        if not win_state["visible"]:
            return {"visible": False, "mode": win_state["mode"]}
        if only_if_compact:
            if win_state["mode"] != "compact":
                return {"visible": True, "skipped": True, "reason": "not_compact"}
            if win_state["compact_pinned"] or bridge.dialog_open:
                return {"visible": True, "skipped": True, "reason": "pinned_or_dialog"}
            if (time.time() - float(win_state["last_shown_ts"])) < 0.45:
                return {"visible": True, "skipped": True, "reason": "grace"}
        _snapshot_current_size()
        try:
            win.hide()
        except Exception:
            pass
        win_state["visible"] = False
        win_state["last_hidden_ts"] = time.time()
        return {"visible": False, "mode": win_state["mode"]}

    def _set_window_pin(pinned: bool) -> dict:
        win_state["compact_pinned"] = bool(pinned)
        if win_state["mode"] == "compact":
            try:
                cfg = load_settings()
                win.on_top = True if pinned else bool(cfg.get("bubble_compact_topmost", True))
            except Exception:
                pass
        return {"pinned": bool(win_state["compact_pinned"]), "mode": win_state["mode"]}

    def _overlay_watchdog() -> None:
        while not force_quit[0]:
            time.sleep(5.0)
            if force_quit[0]:
                break
            proc = overlay_ref[0]
            if proc is None or proc.poll() is not None:
                overlay_ref[0] = _spawn_overlay(port, api_token)

    threading.Thread(target=_overlay_watchdog, daemon=True).start()

    def _compact_blur_watchdog() -> None:
        """Trên Windows: nếu đang mở dạng gọn (chưa ghim) mà người dùng bấm ra ứng dụng khác -> tự ẩn gọn về bong bóng."""
        if sys.platform != "win32":
            return
        import ctypes
        u32 = ctypes.windll.user32
        my_pid = os.getpid()
        while not force_quit[0]:
            time.sleep(0.28)
            if force_quit[0]:
                break
            if not win_state["visible"] or win_state["mode"] != "compact":
                continue
            if win_state["compact_pinned"] or bridge.dialog_open:
                continue
            if (time.time() - float(win_state["last_shown_ts"])) < 0.60:
                continue
            try:
                hwnd = u32.GetForegroundWindow()
                if not hwnd:
                    continue
                fg_pid = ctypes.c_ulong(0)
                u32.GetWindowThreadProcessId(hwnd, ctypes.byref(fg_pid))
                ov_pid = overlay_ref[0].pid if (overlay_ref[0] is not None and overlay_ref[0].poll() is None) else -1
                if fg_pid.value not in (0, my_pid, ov_pid):
                    _hide_window(only_if_compact=True)
            except Exception:
                pass

    threading.Thread(target=_compact_blur_watchdog, daemon=True).start()

    def _bring_to_front() -> None:
        try:
            if not win_state["visible"] and win_state["mode"] == "compact":
                _apply_window_mode("full")
                return
            win.show()
            win.restore()
            win_state["visible"] = True
            win_state["last_shown_ts"] = time.time()
        except Exception:
            pass

    def _toggle_window(mode: str | None = None, bubble_x: int | None = None, bubble_y: int | None = None) -> dict:
        if win_state["visible"]:
            return _hide_window(only_if_compact=False)
        if (time.time() - float(win_state["last_hidden_ts"])) < 0.45:
            return {"visible": False, "mode": win_state["mode"]}
        desired = mode or load_settings().get("bubble_click_mode", "compact")
        return _apply_window_mode(desired, bubble_x=bubble_x, bubble_y=bubble_y)

    def _set_window_mode(mode: str) -> dict:
        return _apply_window_mode(mode)

    def _get_window_state() -> dict:
        return {
            "visible": bool(win_state["visible"]),
            "mode": str(win_state["mode"]),
            "pinned": bool(win_state["compact_pinned"]),
        }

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
            _hide_window(only_if_compact=False)
            return False
        _snapshot_current_size()
        return True

    win.events.closing += _on_closing
    try:
        win.events.resized += _on_resized
    except Exception:
        pass
    register_show_window_callback(_bring_to_front)
    register_toggle_window_callback(_toggle_window)
    register_window_mode_callbacks(_set_window_mode, _get_window_state, _hide_window, _set_window_pin)
    register_quit_app_callback(_quit_app)
    tray_ref[0] = _start_system_tray(port, api_token, _bring_to_front, _quit_app)

    try:
        webview.start()
    finally:
        _quit_app()


if __name__ == "__main__":
    main()
