"""
TickNeo v2.2.0 — Bong bóng nổi (Floating Bubble) + Phím tắt toàn cục (Global Hotkey)
+ Theo dõi Clipboard (Copy 2 lần / Luôn bật) + Cửa sổ Thêm Nhanh (Quick Capture).

Chạy ở tiến trình con độc lập (--overlay <base_url>) để Tkinter mainloop không xung đột pywebview.
Hỗ trợ 100% Windows (Win32 API RegisterHotKey, Auto-hide Fullscreen, -transparentcolor)
và hoạt động an toàn trên macOS (Bong bóng nổi + Clipboard + Quick Capture).
"""
from __future__ import annotations

import ctypes
import datetime
import json
import os
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
import urllib.request
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    try:
        import winsound
    except Exception:
        winsound = None  # type: ignore
else:
    winsound = None  # type: ignore

try:
    from PIL import Image, ImageDraw, ImageFont, ImageTk
except Exception:
    Image = ImageDraw = ImageFont = ImageTk = None  # type: ignore

from app.config import STATIC_DIR

CHROMA = "#010203"
BUBBLE_SIZE = 62
ICON_SIZE = 48

IS_WIN = sys.platform == "win32"

# --- Win32 constants for Global Hotkey & Fullscreen detection ---
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312

HOTKEY_MAP = {
    "Ctrl+Alt+T": (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("T")),
    "Ctrl+Shift+Space": (MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, 0x20),
    "Alt+Shift+T": (MOD_ALT | MOD_SHIFT | MOD_NOREPEAT, ord("T")),
}


def _api_call(base_url: str, path: str, payload: dict | None = None, timeout: float = 6.0) -> dict:
    url = f"{base_url}{path}"
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    else:
        req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_cursor_pos(root: tk.Tk) -> tuple[int, int]:
    if IS_WIN:
        try:
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return int(pt.x), int(pt.y)
        except Exception:
            pass
    return root.winfo_pointerx(), root.winfo_pointery()


def _is_foreground_fullscreen() -> bool:
    """Kiểm tra cửa sổ đang active có đang mở toàn màn hình không (YouTube/game/slide)."""
    if not IS_WIN:
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        # Bỏ qua Desktop / Shell
        cls_buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls_buf, 256)
        if cls_buf.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "TkTopLevel"):
            return False

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]

        wrect = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(wrect)):
            return False
        hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            return False
        mr = mi.rcMonitor
        return (
            wrect.left <= mr.left + 2
            and wrect.top <= mr.top + 2
            and wrect.right >= mr.right - 2
            and wrect.bottom >= mr.bottom - 2
        )
    except Exception:
        return False


def smart_parse_text(raw: str) -> dict[str, str]:
    """
    Phân tích thông minh nội dung copy từ Zalo / Chrome / Word:
    - Dòng 1 -> Tiêu đề (cắt gọn <= 160 ký tự)
    - Các dòng sau -> Ghi chú
    - Tự nhận diện giờ (14h30, 9:00, 8h tối...) và ngày (hôm nay, ngày mai, ngày kia, dd/mm)
    """
    text = (raw or "").strip()
    if not text:
        return {"title": "", "note": "", "due_date": "", "due_time": ""}

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    first = lines[0] if lines else ""
    rest = "\n".join(lines[1:]) if len(lines) > 1 else ""

    if len(first) > 160:
        title = first[:157].rstrip() + "..."
        note = (first + ("\n" + rest if rest else "")).strip()
    else:
        title = first
        note = rest

    lower = text.lower()
    today = datetime.date.today()
    due_date = ""
    due_time = ""

    # 1. Nhận diện giờ: 14h30, 14:30, 9h, 8h tối, 7h30 sáng
    m_time = re.search(r"\b(\d{1,2})\s*(?:h|:)\s*(\d{2})?\s*(sáng|trưa|chiều|tối|am|pm)?\b", lower)
    if m_time:
        hh = int(m_time.group(1))
        mm = int(m_time.group(2) or 0)
        period = (m_time.group(3) or "").strip()
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            if period in ("chiều", "tối", "pm") and 1 <= hh <= 11:
                hh += 12
            elif period in ("trưa",) and 1 <= hh <= 5:
                hh += 12
            elif period in ("sáng", "am") and hh == 12:
                hh = 0
            due_time = f"{hh:02d}:{mm:02d}"

    # 2. Nhận diện ngày
    if any(k in lower for k in ("ngày mai", "sáng mai", "chiều mai", "tối mai", " mai ")):
        due_date = (today + datetime.timedelta(days=1)).isoformat()
    elif any(k in lower for k in ("ngày kia", "ngày mốt")):
        due_date = (today + datetime.timedelta(days=2)).isoformat()
    elif any(k in lower for k in ("hôm nay", "chiều nay", "tối nay", "sáng nay")):
        due_date = today.isoformat()
    else:
        m_date = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", lower)
        if m_date:
            d, mo = int(m_date.group(1)), int(m_date.group(2))
            yr_s = m_date.group(3)
            yr = int(yr_s) + (2000 if yr_s and len(yr_s) == 2 else 0) if yr_s else today.year
            try:
                cand = datetime.date(yr, mo, d)
                if not yr_s and cand < today:
                    cand = datetime.date(yr + 1, mo, d)
                due_date = cand.isoformat()
            except ValueError:
                pass

    if due_time and not due_date:
        due_date = today.isoformat()

    return {"title": title, "note": note, "due_date": due_date, "due_time": due_time}


def _make_bubble_image(badge_count: int = 0) -> Any:
    """Vẽ ảnh bong bóng tròn TickNeo sắc nét kèm chấm đỏ đếm số việc (PIL -> RGBA)."""
    if Image is None:
        return None
    scale = 2
    sz = BUBBLE_SIZE * scale
    img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Nền tròn tối sang trọng + viền vàng kim
    pad = 6 * scale
    draw.ellipse((pad, pad, sz - pad, sz - pad), fill=(15, 23, 42, 255), outline=(245, 201, 107, 255), width=3 * scale)

    # Dán icon TickNeo vào giữa (cắt tròn nhẹ)
    icon_path = STATIC_DIR / "icon-192.png"
    if icon_path.exists():
        try:
            ico = Image.open(icon_path).convert("RGBA")
            inner = int((ICON_SIZE - 8) * scale)
            ico = ico.resize((inner, inner), Image.Resampling.LANCZOS)
            mask = Image.new("L", (inner, inner), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, inner, inner), fill=255)
            pos = ((sz - inner) // 2, (sz - inner) // 2)
            img.paste(ico, pos, mask)
        except Exception:
            pass
    else:
        draw.text((sz // 2 - 14, sz // 2 - 16), "C✓", fill=(245, 201, 107, 255))

    # Chấm đỏ báo số việc ở góc trên phải
    if badge_count > 0:
        b_txt = "99+" if badge_count > 99 else str(badge_count)
        bw = (24 if len(b_txt) <= 2 else 30) * scale
        bh = 20 * scale
        bx1 = sz - bw - 2
        by1 = 2
        draw.rounded_rectangle((bx1, by1, bx1 + bw, by1 + bh), radius=bh // 2, fill=(239, 68, 68, 255), outline=(15, 23, 42, 255), width=2 * scale)
        try:
            font = ImageFont.truetype("segoeui.ttf", 11 * scale)
        except Exception:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), b_txt, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((bx1 + (bw - tw) // 2, by1 + (bh - th) // 2 - 2), b_txt, fill=(255, 255, 255, 255), font=font)

    img = img.resize((BUBBLE_SIZE, BUBBLE_SIZE), Image.Resampling.LANCZOS)
    if IS_WIN:
        # Binarize alpha cho -transparentcolor sạch viền
        px = img.load()
        for y in range(BUBBLE_SIZE):
            for x in range(BUBBLE_SIZE):
                r, g, b, a = px[x, y]
                px[x, y] = (0, 0, 0, 0) if a < 110 else (r, g, b, 255)
    return img


class TickNeoOverlayApp:
    """Điều phối Bong bóng nổi, Hotkey toàn cục, Clipboard Pill và Cửa sổ Thêm Nhanh."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.root = tk.Tk()
        self.root.withdraw()
        self._app_icon: Any = None
        self._hdr_icon: Any = None
        self._load_app_icons()

        self.settings: dict[str, Any] = {}
        self.folders: list[str] = ["Công ty", "Cá nhân"]
        self.projects: list[str] = []
        self.badge_count: int = 0

        self.bubble_win: tk.Toplevel | None = None
        self.bubble_canvas: tk.Canvas | None = None
        self.bubble_photo: Any = None
        self.bubble_item: int | None = None
        self._bubble_hovered = False
        self._bubble_hidden_by_fs = False
        self._drag_start = {"x": 0, "y": 0, "moved": False}

        self.pill_win: tk.Toplevel | None = None
        self._pill_hide_job: str | None = None
        self.capture_win: tk.Toplevel | None = None

        self._last_clip = ""
        self._last_clip_ts = 0.0
        self._hotkey_thread: threading.Thread | None = None
        self._hotkey_stop = threading.Event()
        self._active_hotkey = ""

        # Khởi tạo clipboard ban đầu để không bật nút ngay khi vừa mở app
        self._last_clip = self._read_clipboard()

        self._refresh_remote_state()
        self._sync_bubble_visibility()
        self._restart_hotkey_listener()

        # Vòng lặp nhẹ kiểm tra clipboard (450ms), fullscreen (1.5s), báo thức (2.5s), đồng bộ settings/badge (10s)
        self.root.after(450, self._poll_clipboard)
        self.root.after(1500, self._poll_fullscreen)
        self.root.after(2500, self._poll_alerts)
        self.root.after(10000, self._poll_remote_state)

    def _load_app_icons(self) -> None:
        """Nạp logo TickNeo thật (icon-192.png) cho mọi cửa sổ Tkinter (bỏ icon lông vũ mặc định)."""
        icon_path = STATIC_DIR / "icon-192.png"
        if not icon_path.exists():
            return
        try:
            if Image is not None and ImageTk is not None:
                im = Image.open(icon_path).convert("RGBA")
                self._app_icon = ImageTk.PhotoImage(im.resize((32, 32), Image.Resampling.LANCZOS), master=self.root)
                self._hdr_icon = ImageTk.PhotoImage(im.resize((24, 24), Image.Resampling.LANCZOS), master=self.root)
            else:
                self._app_icon = tk.PhotoImage(file=str(icon_path), master=self.root)
            if self._app_icon is not None:
                self.root.iconphoto(True, self._app_icon)
        except Exception:
            pass

    def _read_clipboard(self) -> str:
        try:
            txt = self.root.clipboard_get()
            return txt if isinstance(txt, str) else ""
        except Exception:
            return ""

    def _refresh_remote_state(self) -> None:
        try:
            info = _api_call(self.base_url, "/api/info", timeout=3.0)
            self.settings = info.get("settings") or {}
        except Exception:
            return

        # Đếm số việc hôm nay chưa xong + việc gấp TickAI
        count = 0
        try:
            daily = _api_call(self.base_url, "/api/daily", timeout=3.0)
            self.folders = daily.get("folders") or ["Công ty", "Cá nhân"]
            today_iso = datetime.date.today().isoformat()
            for it in daily.get("items") or []:
                if not it.get("done"):
                    dd = (it.get("due_date") or "").strip()
                    if not dd or dd <= today_iso:
                        count += 1
        except Exception:
            pass

        try:
            tasks_data = _api_call(self.base_url, "/api/tasks", timeout=3.0)
            groups = tasks_data.get("groups") or []
            self.projects = [g.get("name", "") for g in groups if g.get("name")]
            for g in groups:
                for t in g.get("tasks") or []:
                    if str(t.get("priority", "")).lower() in ("đỏ", "do", "high", "urgent"):
                        count += 1
        except Exception:
            pass

        if count != self.badge_count:
            self.badge_count = count
            self._redraw_bubble()

    def _poll_remote_state(self) -> None:
        def worker():
            old_hk = self.settings.get("quick_hotkey", "Ctrl+Alt+T")
            self._refresh_remote_state()
            new_hk = self.settings.get("quick_hotkey", "Ctrl+Alt+T")
            self.root.after(0, self._sync_bubble_visibility)
            if new_hk != old_hk:
                self.root.after(0, self._restart_hotkey_listener)

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(10000, self._poll_remote_state)

    # ---------------- BONG BÓNG NỔI (FLOATING BUBBLE) ----------------
    def _create_bubble_if_needed(self) -> None:
        if self.bubble_win is not None and self.bubble_win.winfo_exists():
            return
        w = tk.Toplevel(self.root)
        w.title("TickNeo Bubble")
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        if IS_WIN:
            w.configure(bg=CHROMA)
            w.attributes("-transparentcolor", CHROMA)
        else:
            w.configure(bg="#0f172a")

        opacity = float(self.settings.get("bubble_opacity", 0.48) or 0.48)
        try:
            w.attributes("-alpha", opacity)
        except Exception:
            pass

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = int(self.settings.get("bubble_x", sw - BUBBLE_SIZE - 16))
        y = int(self.settings.get("bubble_y", int(sh * 0.62)))
        x = max(4, min(x, sw - BUBBLE_SIZE - 4))
        y = max(40, min(y, sh - BUBBLE_SIZE - 60))
        w.geometry(f"{BUBBLE_SIZE}x{BUBBLE_SIZE}+{x}+{y}")

        c = tk.Canvas(w, width=BUBBLE_SIZE, height=BUBBLE_SIZE, bg=CHROMA if IS_WIN else "#0f172a", highlightthickness=0, cursor="hand2")
        c.pack()

        c.bind("<Enter>", self._on_bubble_enter)
        c.bind("<Leave>", self._on_bubble_leave)
        c.bind("<ButtonPress-1>", self._on_bubble_press)
        c.bind("<B1-Motion>", self._on_bubble_drag)
        c.bind("<ButtonRelease-1>", self._on_bubble_release)
        c.bind("<Button-3>", self._on_bubble_right_click)
        if sys.platform == "darwin":
            c.bind("<Button-2>", self._on_bubble_right_click)

        self.bubble_win = w
        self.bubble_canvas = c
        self._redraw_bubble()

    def _redraw_bubble(self) -> None:
        if self.bubble_canvas is None or not self.bubble_canvas.winfo_exists():
            return
        c = self.bubble_canvas
        c.delete("all")
        pil_img = _make_bubble_image(self.badge_count)
        if pil_img is not None and ImageTk is not None:
            self.bubble_photo = ImageTk.PhotoImage(pil_img, master=self.bubble_win)
            self.bubble_item = c.create_image(BUBBLE_SIZE // 2, BUBBLE_SIZE // 2, image=self.bubble_photo)
        else:
            c.create_oval(4, 4, BUBBLE_SIZE - 4, BUBBLE_SIZE - 4, fill="#0f172a", outline="#f5c96b", width=2)
            c.create_text(BUBBLE_SIZE // 2, BUBBLE_SIZE // 2, text="✓", fill="#f5c96b", font=("Segoe UI", 18, "bold"))

    def _sync_bubble_visibility(self) -> None:
        enabled = bool(self.settings.get("floating_bubble_enabled", True))
        if enabled and not self._bubble_hidden_by_fs:
            self._create_bubble_if_needed()
            if self.bubble_win and self.bubble_win.winfo_exists():
                self.bubble_win.deiconify()
                self.bubble_win.attributes("-topmost", True)
                if not self._bubble_hovered:
                    try:
                        self.bubble_win.attributes("-alpha", float(self.settings.get("bubble_opacity", 0.48) or 0.48))
                    except Exception:
                        pass
        else:
            if self.bubble_win and self.bubble_win.winfo_exists():
                self.bubble_win.withdraw()

    def _on_bubble_enter(self, _ev=None) -> None:
        self._bubble_hovered = True
        if self.bubble_win and self.bubble_win.winfo_exists():
            try:
                self.bubble_win.attributes("-alpha", 1.0)
            except Exception:
                pass

    def _on_bubble_leave(self, _ev=None) -> None:
        self._bubble_hovered = False
        if self.bubble_win and self.bubble_win.winfo_exists():
            try:
                self.bubble_win.attributes("-alpha", float(self.settings.get("bubble_opacity", 0.48) or 0.48))
            except Exception:
                pass

    def _on_bubble_press(self, ev) -> None:
        if not self.bubble_win:
            return
        self._drag_start = {
            "x": ev.x_root - self.bubble_win.winfo_x(),
            "y": ev.y_root - self.bubble_win.winfo_y(),
            "ox": ev.x_root,
            "oy": ev.y_root,
            "moved": False,
        }

    def _on_bubble_drag(self, ev) -> None:
        if not self.bubble_win:
            return
        if abs(ev.x_root - self._drag_start["ox"]) > 4 or abs(ev.y_root - self._drag_start["oy"]) > 4:
            self._drag_start["moved"] = True
        nx = ev.x_root - self._drag_start["x"]
        ny = ev.y_root - self._drag_start["y"]
        self.bubble_win.geometry(f"+{nx}+{ny}")

    def _on_bubble_release(self, _ev) -> None:
        if not self.bubble_win:
            return
        if self._drag_start.get("moved"):
            # Tự hít sát mép trái hoặc mép phải màn hình
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            cx = self.bubble_win.winfo_x()
            cy = max(40, min(self.bubble_win.winfo_y(), sh - BUBBLE_SIZE - 60))
            snap_x = 12 if (cx + BUBBLE_SIZE // 2) < (sw // 2) else (sw - BUBBLE_SIZE - 12)
            self.bubble_win.geometry(f"+{snap_x}+{cy}")
            self.settings["bubble_x"] = snap_x
            self.settings["bubble_y"] = cy
            threading.Thread(
                target=lambda: _api_call(self.base_url, "/api/settings", {"bubble_x": snap_x, "bubble_y": cy}),
                daemon=True,
            ).start()
        else:
            # Click trái 1 chạm -> mở ngay Quick Capture lấy sẵn Clipboard
            self.open_quick_capture(self._read_clipboard())

    def _on_bubble_right_click(self, ev) -> None:
        menu = tk.Menu(self.root, tearoff=0, bg="#141926", fg="#f8fafc", activebackground="#d99b26", activeforeground="#111", font=("Segoe UI", 9))
        hk = self.settings.get("quick_hotkey", "Ctrl+Alt+T") or "Tắt"
        menu.add_command(label=f"⚡ Thêm nhanh từ Clipboard ({hk})", command=lambda: self.open_quick_capture(self._read_clipboard()))
        menu.add_command(label="🪟 Mở cửa sổ TickNeo", command=self._show_main_window)
        menu.add_command(label="🔄 Đồng bộ Cloud ngay", command=self._trigger_cloud_sync)
        menu.add_separator()
        menu.add_command(label="🙈 Tạm ẩn bong bóng nổi", command=self._disable_bubble)
        menu.add_command(label="❌ Thoát hẳn TickNeo", command=self._quit_main_app)
        try:
            menu.tk_popup(ev.x_root, ev.y_root)
        finally:
            menu.grab_release()

    def _show_main_window(self) -> None:
        threading.Thread(target=lambda: _api_call(self.base_url, "/api/window/show", {}), daemon=True).start()

    def _quit_main_app(self) -> None:
        def worker():
            try:
                _api_call(self.base_url, "/api/app/quit", {})
            except Exception:
                pass
            os._exit(0)
        threading.Thread(target=worker, daemon=True).start()

    def _trigger_cloud_sync(self) -> None:
        def worker():
            try:
                _api_call(self.base_url, "/api/cloud/sync", {}, timeout=12.0)
                self._refresh_remote_state()
            except Exception:
                pass
        threading.Thread(target=worker, daemon=True).start()

    def _disable_bubble(self) -> None:
        self.settings["floating_bubble_enabled"] = False
        self._sync_bubble_visibility()
        threading.Thread(
            target=lambda: _api_call(self.base_url, "/api/settings", {"floating_bubble_enabled": False}),
            daemon=True,
        ).start()

    # ---------------- AUTO-HIDE FULLSCREEN ----------------
    def _poll_fullscreen(self) -> None:
        if bool(self.settings.get("bubble_auto_hide_fullscreen", True)) and bool(self.settings.get("floating_bubble_enabled", True)):
            is_fs = _is_foreground_fullscreen()
            if is_fs != self._bubble_hidden_by_fs:
                self._bubble_hidden_by_fs = is_fs
                self._sync_bubble_visibility()
        elif self._bubble_hidden_by_fs:
            self._bubble_hidden_by_fs = False
            self._sync_bubble_visibility()
        self.root.after(1500, self._poll_fullscreen)

    # ---------------- GLOBAL HOTKEY (WIN32) ----------------
    def _restart_hotkey_listener(self) -> None:
        if not IS_WIN:
            return
        desired = str(self.settings.get("quick_hotkey", "Ctrl+Alt+T") or "off")
        if desired == self._active_hotkey and self._hotkey_thread and self._hotkey_thread.is_alive():
            return
        self._hotkey_stop.set()
        self._active_hotkey = desired
        if desired not in HOTKEY_MAP:
            return
        self._hotkey_stop = threading.Event()
        mods, vk = HOTKEY_MAP[desired]
        self._hotkey_thread = threading.Thread(target=self._win_hotkey_loop, args=(mods, vk, self._hotkey_stop), daemon=True)
        self._hotkey_thread.start()

    def _win_hotkey_loop(self, mods: int, vk: int, stop_ev: threading.Event) -> None:
        user32 = ctypes.windll.user32
        hk_id = 0x544E  # 'TN'
        if not user32.RegisterHotKey(None, hk_id, mods, vk):
            return
        try:
            class MSG(ctypes.Structure):
                _fields_ = [
                    ("hwnd", ctypes.c_void_p),
                    ("message", ctypes.c_uint),
                    ("wParam", ctypes.c_size_t),
                    ("lParam", ctypes.c_ssize_t),
                    ("time", ctypes.c_ulong),
                    ("pt_x", ctypes.c_long),
                    ("pt_y", ctypes.c_long),
                ]
            msg = MSG()
            while not stop_ev.is_set():
                # PeekMessageW non-blocking để dễ dừng sạch khi đổi hotkey
                if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                    if msg.message == WM_HOTKEY and msg.wParam == hk_id:
                        self.root.after(0, lambda: self.open_quick_capture(self._read_clipboard()))
                else:
                    time.sleep(0.06)
        finally:
            user32.UnregisterHotKey(None, hk_id)

    # ---------------- CLIPBOARD PILL (NÚT NỔI SAU KHI COPY) ----------------
    def _poll_clipboard(self) -> None:
        mode = str(self.settings.get("clipboard_mode", "double") or "double")
        if mode != "off":
            txt = self._read_clipboard().strip()
            now = time.time()
            if txt and len(txt) >= 3:
                if txt != self._last_clip:
                    self._last_clip = txt
                    self._last_clip_ts = now
                    if mode == "always":
                        self._show_clipboard_pill(txt)
                elif mode == "double":
                    # Kiểm tra sequence number của Win32 Clipboard để bắt chính xác Ctrl+C 2 lần liên tiếp cùng 1 text!
                    seq = self._get_clipboard_seq()
                    prev_seq = getattr(self, "_last_clip_seq", seq)
                    if seq != prev_seq:
                        self._last_clip_seq = seq
                        if (now - self._last_clip_ts) <= 1.25:
                            self._last_clip_ts = 0.0
                            self._show_clipboard_pill(txt)
                        else:
                            self._last_clip_ts = now
            self._last_clip_seq = self._get_clipboard_seq()
        self.root.after(420, self._poll_clipboard)

    def _get_clipboard_seq(self) -> int:
        if IS_WIN:
            try:
                return int(ctypes.windll.user32.GetClipboardSequenceNumber())
            except Exception:
                return 0
        return 0

    def _show_clipboard_pill(self, clip_text: str) -> None:
        if self.capture_win and self.capture_win.winfo_exists():
            return
        self._hide_clipboard_pill()

        pw = tk.Toplevel(self.root)
        pw.overrideredirect(True)
        pw.attributes("-topmost", True)
        pw.configure(bg="#0f172a")

        cx, cy = _get_cursor_pos(self.root)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        px = min(max(12, cx + 14), sw - 175)
        py = min(max(12, cy - 42), sh - 52)
        pw.geometry(f"+{px}+{py}")

        frame = tk.Frame(pw, bg="#0f172a", highlightbackground="#f5c96b", highlightthickness=2)
        frame.pack()

        btn = tk.Button(
            frame,
            text="⚡ + Thêm vào TickNeo",
            command=lambda: (self._hide_clipboard_pill(), self.open_quick_capture(clip_text)),
            font=("Segoe UI", 9, "bold"),
            bg="#151f36",
            fg="#f5c96b",
            activebackground="#f5c96b",
            activeforeground="#0f172a",
            relief="flat",
            padx=11,
            pady=5,
            cursor="hand2",
        )
        btn.pack(side="left")

        btn_x = tk.Button(
            frame,
            text="✕",
            command=self._hide_clipboard_pill,
            font=("Segoe UI", 8, "bold"),
            bg="#151f36",
            fg="#94a3b8",
            activebackground="#334155",
            activeforeground="#fff",
            relief="flat",
            padx=6,
            pady=5,
            cursor="hand2",
        )
        btn_x.pack(side="left")

        self.pill_win = pw
        self._pill_hide_job = self.root.after(4200, self._hide_clipboard_pill)

    def _hide_clipboard_pill(self) -> None:
        if self._pill_hide_job:
            try:
                self.root.after_cancel(self._pill_hide_job)
            except Exception:
                pass
            self._pill_hide_job = None
        if self.pill_win and self.pill_win.winfo_exists():
            try:
                self.pill_win.destroy()
            except Exception:
                pass
        self.pill_win = None

    # ---------------- CỬA SỔ THÊM NHANH (QUICK CAPTURE POPUP) ----------------
    def open_quick_capture(self, initial_text: str = "") -> None:
        self._hide_clipboard_pill()
        if self.capture_win and self.capture_win.winfo_exists():
            try:
                self.capture_win.destroy()
            except Exception:
                pass

        # Cập nhật nhanh danh sách thư mục / dự án nếu cần
        parsed = smart_parse_text(initial_text)
        last_tab = self.settings.get("quick_last_tab", "daily")
        if last_tab not in ("daily", "tickai"):
            last_tab = "daily"

        win = tk.Toplevel(self.root)
        win.title("TickNeo — Thêm nhanh")
        if self._app_icon is not None:
            try:
                win.iconphoto(False, self._app_icon)
            except Exception:
                pass
        win.attributes("-topmost", True)
        win.configure(bg="#0b1120")
        win.resizable(False, False)

        ww, wh = 510, 465
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win.geometry(f"{ww}x{wh}+{(sw - ww) // 2}+{max(40, (sh - wh) // 3)}")
        self.capture_win = win

        # Style Combobox tối (kể cả trạng thái readonly & danh sách xổ xuống)
        style = ttk.Style(win)
        try:
            style.theme_use("clam")
            style.configure(
                "Dark.TCombobox",
                fieldbackground="#162036",
                background="#1e293b",
                foreground="#f8fafc",
                arrowcolor="#f5c96b",
                bordercolor="#334155",
                lightcolor="#162036",
                darkcolor="#162036",
            )
            style.map(
                "Dark.TCombobox",
                fieldbackground=[("readonly", "#162036"), ("disabled", "#162036"), ("active", "#1e293b")],
                foreground=[("readonly", "#f8fafc"), ("active", "#f8fafc"), ("disabled", "#94a3b8")],
                background=[("readonly", "#1e293b"), ("active", "#334155")],
                selectbackground=[("readonly", "#162036")],
                selectforeground=[("readonly", "#f5c96b")],
            )
            win.option_add("*TCombobox*Listbox.background", "#162036")
            win.option_add("*TCombobox*Listbox.foreground", "#f8fafc")
            win.option_add("*TCombobox*Listbox.selectBackground", "#f5c96b")
            win.option_add("*TCombobox*Listbox.selectForeground", "#0b1120")
            win.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))
        except Exception:
            pass

        # Header
        hdr = tk.Frame(win, bg="#111a2e", height=52)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        if self._hdr_icon is not None:
            tk.Label(hdr, image=self._hdr_icon, bg="#111a2e").pack(side="left", padx=(14, 0), pady=12)
            tk.Label(hdr, text="TickNeo — Thêm nhanh", font=("Segoe UI", 12, "bold"), fg="#f5c96b", bg="#111a2e").pack(side="left", padx=(8, 12), pady=12)
        else:
            tk.Label(hdr, text="⚡ TickNeo — Thêm nhanh", font=("Segoe UI", 12, "bold"), fg="#f5c96b", bg="#111a2e").pack(side="left", padx=16, pady=12)
        tk.Label(hdr, text="Enter: Lưu · Esc: Đóng", font=("Segoe UI", 9), fg="#94a3b8", bg="#111a2e").pack(side="right", padx=16)

        body = tk.Frame(win, bg="#0b1120")
        body.pack(fill="both", expand=True, padx=16, pady=12)

        # 2 Nút chọn Tab: Việc Hằng Ngày / TickAI
        tab_var = tk.StringVar(value=last_tab)
        tab_row = tk.Frame(body, bg="#0b1120")
        tab_row.pack(fill="x", pady=(0, 10))

        btn_daily = tk.Button(tab_row, text="📅 Việc Hằng Ngày", font=("Segoe UI", 10, "bold"), relief="flat", pady=6, cursor="hand2")
        btn_ai = tk.Button(tab_row, text="🤖 TickAI (Gửi AI)", font=("Segoe UI", 10, "bold"), relief="flat", pady=6, cursor="hand2")
        btn_daily.pack(side="left", fill="x", expand=True, padx=(0, 6))
        btn_ai.pack(side="left", fill="x", expand=True)

        # Tiêu đề
        tk.Label(body, text="Nội dung / Tiêu đề:", font=("Segoe UI", 9, "bold"), fg="#cbd5e1", bg="#0b1120").pack(anchor="w")
        title_var = tk.StringVar(value=parsed["title"])
        ent_title = tk.Entry(
            body, textvariable=title_var, font=("Segoe UI", 11), bg="#162036", fg="#f8fafc",
            insertbackground="#f5c96b", relief="flat", highlightbackground="#334155", highlightthickness=1,
        )
        ent_title.pack(fill="x", ipady=6, pady=(4, 10))

        # Ghi chú chi tiết
        tk.Label(body, text="Ghi chú / Hướng dẫn (tùy chọn):", font=("Segoe UI", 9, "bold"), fg="#cbd5e1", bg="#0b1120").pack(anchor="w")
        txt_note = tk.Text(
            body, height=4, font=("Segoe UI", 10), bg="#162036", fg="#e2e8f0",
            insertbackground="#f5c96b", relief="flat", highlightbackground="#334155", highlightthickness=1, wrap="word",
        )
        txt_note.pack(fill="x", pady=(4, 10))
        if parsed["note"]:
            txt_note.insert("1.0", parsed["note"])

        # Khung tùy chọn riêng cho từng Tab
        opts_daily = tk.Frame(body, bg="#0b1120")
        opts_ai = tk.Frame(body, bg="#0b1120")

        # --- Options Daily ---
        d_row1 = tk.Frame(opts_daily, bg="#0b1120")
        d_row1.pack(fill="x", pady=(0, 8))

        tk.Label(d_row1, text="Thư mục:", font=("Segoe UI", 9), fg="#94a3b8", bg="#0b1120").pack(side="left")
        folder_choices = ["(Chưa phân loại)"] + list(self.folders)
        last_folder = self.settings.get("quick_last_folder", "Công ty")
        if last_folder not in folder_choices:
            last_folder = folder_choices[1] if len(folder_choices) > 1 else "(Chưa phân loại)"
        folder_var = tk.StringVar(value=last_folder)
        cb_folder = ttk.Combobox(d_row1, textvariable=folder_var, values=folder_choices, state="readonly", width=16, style="Dark.TCombobox")
        cb_folder.pack(side="left", padx=(6, 14))

        tk.Label(d_row1, text="Ưu tiên:", font=("Segoe UI", 9), fg="#94a3b8", bg="#0b1120").pack(side="left")
        d_prio_var = tk.StringVar(value="Thường")
        cb_dprio = ttk.Combobox(d_row1, textvariable=d_prio_var, values=["Thường", "Cao", "Khẩn cấp"], state="readonly", width=11, style="Dark.TCombobox")
        cb_dprio.pack(side="left", padx=(6, 0))

        d_row2 = tk.Frame(opts_daily, bg="#0b1120")
        d_row2.pack(fill="x")
        tk.Label(d_row2, text="Ngày nhắc:", font=("Segoe UI", 9), fg="#94a3b8", bg="#0b1120").pack(side="left")
        date_var = tk.StringVar(value=parsed["due_date"] or datetime.date.today().isoformat())
        tk.Entry(d_row2, textvariable=date_var, width=13, font=("Segoe UI", 10), bg="#162036", fg="#f8fafc", insertbackground="#f5c96b", relief="flat").pack(side="left", padx=(6, 14), ipady=3)

        tk.Label(d_row2, text="Giờ nhắc:", font=("Segoe UI", 9), fg="#94a3b8", bg="#0b1120").pack(side="left")
        time_var = tk.StringVar(value=parsed["due_time"])
        tk.Entry(d_row2, textvariable=time_var, width=8, font=("Segoe UI", 10), bg="#162036", fg="#f8fafc", insertbackground="#f5c96b", relief="flat").pack(side="left", padx=(6, 0), ipady=3)
        tk.Label(d_row2, text="(VD: 14:30)", font=("Segoe UI", 8), fg="#64748b", bg="#0b1120").pack(side="left", padx=(6, 0))

        # --- Options TickAI ---
        a_row1 = tk.Frame(opts_ai, bg="#0b1120")
        a_row1.pack(fill="x", pady=(0, 8))
        tk.Label(a_row1, text="Dự án / Kênh:", font=("Segoe UI", 9), fg="#94a3b8", bg="#0b1120").pack(side="left")
        proj_choices = list(self.projects) if self.projects else ["Việc chung"]
        last_proj = self.settings.get("quick_last_project", "")
        if last_proj not in proj_choices:
            last_proj = proj_choices[0]
        proj_var = tk.StringVar(value=last_proj)
        cb_proj = ttk.Combobox(a_row1, textvariable=proj_var, values=proj_choices, width=32, style="Dark.TCombobox")
        cb_proj.pack(side="left", padx=(6, 0), fill="x", expand=True)

        a_row2 = tk.Frame(opts_ai, bg="#0b1120")
        a_row2.pack(fill="x")
        tk.Label(a_row2, text="Loại:", font=("Segoe UI", 9), fg="#94a3b8", bg="#0b1120").pack(side="left")
        ai_type_var = tk.StringVar(value="Duyệt")
        ttk.Combobox(a_row2, textvariable=ai_type_var, values=["Thu âm", "Quay", "Duyệt", "Làm tay"], state="readonly", width=11, style="Dark.TCombobox").pack(side="left", padx=(6, 14))

        tk.Label(a_row2, text="Ưu tiên:", font=("Segoe UI", 9), fg="#94a3b8", bg="#0b1120").pack(side="left")
        ai_prio_var = tk.StringVar(value="Vàng")
        ttk.Combobox(a_row2, textvariable=ai_prio_var, values=["Vàng", "Đỏ", "Xanh"], state="readonly", width=10, style="Dark.TCombobox").pack(side="left", padx=(6, 0))

        def switch_tab(t: str) -> None:
            tab_var.set(t)
            if t == "daily":
                btn_daily.configure(bg="#f5c96b", fg="#0b1120")
                btn_ai.configure(bg="#1e293b", fg="#cbd5e1")
                opts_ai.pack_forget()
                opts_daily.pack(fill="x", pady=(0, 12))
            else:
                btn_ai.configure(bg="#10b981", fg="#ffffff")
                btn_daily.configure(bg="#1e293b", fg="#cbd5e1")
                opts_daily.pack_forget()
                opts_ai.pack(fill="x", pady=(0, 12))

        btn_daily.configure(command=lambda: switch_tab("daily"))
        btn_ai.configure(command=lambda: switch_tab("tickai"))
        switch_tab(last_tab)

        status_lbl = tk.Label(body, text="", font=("Segoe UI", 9), fg="#10b981", bg="#0b1120")
        status_lbl.pack(anchor="w")

        # Footer buttons
        ftr = tk.Frame(body, bg="#0b1120")
        ftr.pack(fill="x", side="bottom", pady=(6, 0))

        def do_save(_ev=None) -> None:
            title = title_var.get().strip()
            if not title:
                status_lbl.configure(text="⚠️ Vui lòng nhập tiêu đề công việc.", fg="#f43f5e")
                ent_title.focus_set()
                return
            note = txt_note.get("1.0", "end").strip()
            cur_tab = tab_var.get()
            btn_save.configure(state="disabled", text="⏳ Đang lưu...")

            def worker():
                try:
                    if cur_tab == "daily":
                        fld = folder_var.get()
                        if fld == "(Chưa phân loại)":
                            fld = ""
                        prio_map = {"Thường": "medium", "Cao": "high", "Khẩn cấp": "urgent"}
                        _api_call(self.base_url, "/api/daily/add", {
                            "title": title,
                            "note": note,
                            "due_date": date_var.get().strip(),
                            "due_time": time_var.get().strip(),
                            "priority": prio_map.get(d_prio_var.get(), "medium"),
                            "folder": fld,
                        })
                        _api_call(self.base_url, "/api/settings", {
                            "quick_last_tab": "daily",
                            "quick_last_folder": fld,
                        })
                    else:
                        proj = proj_var.get().strip() or "Việc chung"
                        _api_call(self.base_url, "/api/tasks/add", {
                            "project": proj,
                            "type": ai_type_var.get(),
                            "title": title,
                            "guide": note,
                            "priority": ai_prio_var.get(),
                        })
                        _api_call(self.base_url, "/api/settings", {
                            "quick_last_tab": "tickai",
                            "quick_last_project": proj,
                        })
                    self._refresh_remote_state()
                    self.root.after(0, lambda: (win.destroy() if win.winfo_exists() else None))
                except Exception as exc:
                    self.root.after(0, lambda: (
                        status_lbl.configure(text=f"❌ Lỗi lưu: {exc}", fg="#f43f5e"),
                        btn_save.configure(state="normal", text="✅ Lưu vào TickNeo (Enter)"),
                    ))

            threading.Thread(target=worker, daemon=True).start()

        btn_save = tk.Button(
            ftr, text="✅ Lưu vào TickNeo (Enter)", command=do_save,
            font=("Segoe UI", 10, "bold"), bg="#f5c96b", fg="#0b1120",
            relief="flat", padx=16, pady=7, cursor="hand2",
        )
        btn_save.pack(side="right")

        tk.Button(
            ftr, text="Đóng (Esc)", command=win.destroy,
            font=("Segoe UI", 10), bg="#1e293b", fg="#cbd5e1",
            relief="flat", padx=12, pady=7, cursor="hand2",
        ).pack(side="right", padx=(0, 8))

        win.bind("<Escape>", lambda _e: win.destroy())
        win.bind("<Control-Return>", do_save)
        ent_title.bind("<Return>", do_save)

        win.lift()
        win.focus_force()
        ent_title.focus_set()
        ent_title.icursor("end")

    # ---------------- THẺ BÁO THỨC NHẮC LỊCH NỔI BẬT (ALWAYS-ON-TOP + CHUÔNG) ----------------
    def _poll_alerts(self) -> None:
        def worker():
            try:
                res = _api_call(self.base_url, "/api/alerts/pending", timeout=2.5)
                alerts = res.get("alerts") or []
                for al in alerts:
                    self.root.after(0, lambda a=al: self.show_alarm_popup(a))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(2500, self._poll_alerts)

    def _play_alarm_sound(self) -> None:
        def beep_worker():
            if winsound is not None:
                try:
                    for _ in range(2):
                        winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
                        time.sleep(0.35)
                    return
                except Exception:
                    pass
            try:
                self.root.after(0, self.root.bell)
            except Exception:
                pass

        threading.Thread(target=beep_worker, daemon=True).start()

    def show_alarm_popup(self, alert: dict[str, Any]) -> None:
        """Hiển thị Thẻ Báo Thức nổi bật trên cùng mọi ứng dụng + phát tiếng chuông."""
        self._play_alarm_sound()

        aw = tk.Toplevel(self.root)
        aw.title("⏰ TickNeo — Đến giờ nhắc lịch!")
        if self._app_icon is not None:
            try:
                aw.iconphoto(False, self._app_icon)
            except Exception:
                pass
        aw.attributes("-topmost", True)
        aw.configure(bg="#f59e0b")
        aw.resizable(False, False)

        ww, wh = 470, 270
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        aw.geometry(f"{ww}x{wh}+{(sw - ww) // 2}+{max(48, (sh - wh) // 3)}")

        outer = tk.Frame(aw, bg="#0b1120")
        outer.pack(fill="both", expand=True, padx=3, pady=3)

        # Header đỏ/vàng nổi bật
        hdr = tk.Frame(outer, bg="#1e1b18", height=50)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        if self._hdr_icon is not None:
            tk.Label(hdr, image=self._hdr_icon, bg="#1e1b18").pack(side="left", padx=(14, 0), pady=12)
        due_t = alert.get("due_time") or datetime.datetime.now().strftime("%H:%M")
        tk.Label(
            hdr,
            text=f"⏰ ĐẾN GIỜ NHẮC LỊCH — {due_t}",
            font=("Segoe UI", 12, "bold"),
            fg="#fbbf24",
            bg="#1e1b18",
        ).pack(side="left", padx=(10, 12), pady=12)

        folder = (alert.get("folder") or "").strip()
        if folder:
            tk.Label(
                hdr,
                text=f"📁 {folder}",
                font=("Segoe UI", 9, "bold"),
                fg="#0b1120",
                bg="#fbbf24",
                padx=8,
                pady=2,
            ).pack(side="right", padx=14)

        body = tk.Frame(outer, bg="#0b1120")
        body.pack(fill="both", expand=True, padx=18, pady=14)

        title = (alert.get("title") or "Công việc cần làm").strip()
        tk.Label(
            body,
            text=title,
            font=("Segoe UI", 13, "bold"),
            fg="#ffffff",
            bg="#0b1120",
            wraplength=425,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        note = (alert.get("note") or "").strip()
        if note:
            tk.Label(
                body,
                text=note[:220] + ("..." if len(note) > 220 else ""),
                font=("Segoe UI", 10),
                fg="#cbd5e1",
                bg="#162036",
                wraplength=410,
                justify="left",
                anchor="w",
                padx=10,
                pady=8,
            ).pack(fill="x", pady=(0, 10))

        ftr = tk.Frame(body, bg="#0b1120")
        ftr.pack(fill="x", side="bottom", pady=(6, 0))

        task_id = str(alert.get("id") or "")
        is_test = bool(alert.get("is_test")) or task_id == "__test__"

        def mark_done() -> None:
            if not is_test and task_id:
                threading.Thread(
                    target=lambda: (_api_call(self.base_url, "/api/daily/toggle", {"id": task_id, "done": True}), self._refresh_remote_state()),
                    daemon=True,
                ).start()
            aw.destroy()

        def snooze(mins: int) -> None:
            if not is_test and task_id:
                threading.Thread(
                    target=lambda: (_api_call(self.base_url, "/api/daily/snooze", {"id": task_id, "minutes": mins}), self._refresh_remote_state()),
                    daemon=True,
                ).start()
            aw.destroy()

        tk.Button(
            ftr, text="✅ Đánh dấu xong", command=mark_done,
            font=("Segoe UI", 10, "bold"), bg="#10b981", fg="#ffffff",
            relief="flat", padx=12, pady=7, cursor="hand2",
        ).pack(side="left")

        tk.Button(
            ftr, text="⏰ +10 phút", command=lambda: snooze(10),
            font=("Segoe UI", 10, "bold"), bg="#f59e0b", fg="#0b1120",
            relief="flat", padx=10, pady=7, cursor="hand2",
        ).pack(side="left", padx=(8, 0))

        tk.Button(
            ftr, text="⏰ +30 phút", command=lambda: snooze(30),
            font=("Segoe UI", 10), bg="#1e293b", fg="#fbbf24",
            relief="flat", padx=10, pady=7, cursor="hand2",
        ).pack(side="left", padx=(6, 0))

        tk.Button(
            ftr, text="Đóng", command=aw.destroy,
            font=("Segoe UI", 10), bg="#334155", fg="#e2e8f0",
            relief="flat", padx=12, pady=7, cursor="hand2",
        ).pack(side="right")

        aw.bind("<Escape>", lambda _e: aw.destroy())

        # Hiệu ứng nhấp nháy viền vàng <-> đỏ 6 nhịp để cực kỳ bắt mắt
        def pulse(step: int = 0) -> None:
            if not aw.winfo_exists() or step >= 6:
                if aw.winfo_exists():
                    aw.configure(bg="#f59e0b")
                return
            aw.configure(bg="#ef4444" if step % 2 == 0 else "#f59e0b")
            aw.after(380, lambda: pulse(step + 1))

        pulse(0)
        aw.lift()
        aw.focus_force()

    def run(self) -> None:
        self.root.mainloop()


def run_quick_overlay(base_url: str) -> None:
    app = TickNeoOverlayApp(base_url)
    app.run()
