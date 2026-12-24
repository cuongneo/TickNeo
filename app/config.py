"""Cấu hình ứng dụng TickNeo (Nhắc việc AI & Hằng ngày)."""

from __future__ import annotations

import json
import os
import shutil
import sys
import uuid
from datetime import datetime
from pathlib import Path

APP_NAME = "TickNeo"
APP_TITLE = "TickNeo — Nhắc Việc AI & Hằng Ngày"
APP_VERSION = "2.3.2"
APP_AUTHOR = "NeoC (cuongthethoi.com)"

if sys.platform == "win32":
    DEFAULT_MD_PATH = Path.home() / "Documents" / "TickNeo" / "VIEC-ANH-CAN-LAM.md"
    _APPDATA_ROOT = Path(os.environ.get("APPDATA", str(Path.home())))
elif sys.platform == "darwin":
    DEFAULT_MD_PATH = Path.home() / "Documents" / "TickNeo" / "VIEC-ANH-CAN-LAM.md"
    _APPDATA_ROOT = Path.home() / "Library" / "Application Support"
else:
    DEFAULT_MD_PATH = Path.home() / "Documents" / "TickNeo" / "VIEC-ANH-CAN-LAM.md"
    _APPDATA_ROOT = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))

if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    STATIC_DIR = BUNDLE_DIR / "app" / "static"
else:
    BUNDLE_DIR = Path(__file__).resolve().parent.parent
    STATIC_DIR = BUNDLE_DIR / "app" / "static"

APPDATA_DIR = _APPDATA_ROOT / APP_NAME
LEGACY_APPDATA_DIR = _APPDATA_ROOT / "ViecCanLam"

SETTINGS_FILE = APPDATA_DIR / "settings.json"
HISTORY_FILE = APPDATA_DIR / "history.json"
DAILY_FILE = APPDATA_DIR / "daily-tasks.json"
DAILY_FOLDERS_FILE = APPDATA_DIR / "daily-folders.json"
NOTIFICATIONS_FILE = APPDATA_DIR / "notifications.json"


def _migrate_legacy_if_needed() -> None:
    """Tự động kế thừa cấu hình & lịch sử từ ViecCanLam (v1.x) sang TickNeo (v2.0)."""
    try:
        if not APPDATA_DIR.exists() and LEGACY_APPDATA_DIR.exists():
            APPDATA_DIR.mkdir(parents=True, exist_ok=True)
            for fname in ("settings.json", "history.json"):
                src = LEGACY_APPDATA_DIR / fname
                dst = APPDATA_DIR / fname
                if src.exists() and not dst.exists():
                    shutil.copy2(src, dst)
    except Exception:
        pass


def _default_workspaces(md_path_str: str) -> list[dict]:
    p = Path(md_path_str) if md_path_str else DEFAULT_MD_PATH
    if p.exists():
        return [
            {
                "id": "ws_default",
                "name": p.parent.name or "Dự án chính",
                "folder": str(p.parent),
                "mode": "files",
                "files": [str(p)],
                "ai_tool": "antigravity",
            }
        ]
    return []


def load_settings() -> dict:
    """Đọc cấu hình người dùng từ %APPDATA%\\TickNeo\\settings.json."""
    _migrate_legacy_if_needed()
    defaults = {
        "md_path": str(DEFAULT_MD_PATH),
        "theme": "dark",
        "auto_sync_js": True,
        "auto_sync_cloud": True,
        "onboarding_done": DEFAULT_MD_PATH.exists(),
        "ai_tools": ["antigravity"],
        "workspaces": _default_workspaces(str(DEFAULT_MD_PATH)),
        "active_workspace_id": "all",
        "notifications_enabled": True,
        "morning_briefing_enabled": True,
        "morning_briefing_time": "08:30",
        "morning_briefing_last_date": "",
        "minimize_to_tray": True,
        "start_minimized": True,
        "floating_bubble_enabled": True,
        "bubble_click_mode": "compact",
        "bubble_compact_topmost": True,
        "compact_width": 460,
        "compact_height": 740,
        "full_width": 1260,
        "full_height": 840,
        "quick_hotkey": "Ctrl+Alt+T",
        "clipboard_mode": "double",
        "bubble_auto_hide_fullscreen": True,
        "bubble_auto_dim": True,
        "bubble_opacity": 0.55,
        "privacy_blur": False,
        "quick_last_tab": "daily",
        "quick_last_folder": "Công ty",
        "quick_last_project": "",
    }
    try:
        if SETTINGS_FILE.exists():
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                defaults.update(data)
    except Exception:
        pass

    # Đảm bảo nếu nâng cấp từ v1.x chưa có trường workspaces thì tự tạo từ md_path
    if not defaults.get("workspaces") and defaults.get("md_path"):
        md_p = Path(defaults["md_path"])
        if md_p.exists():
            defaults["workspaces"] = _default_workspaces(str(md_p))
            defaults["onboarding_done"] = True
    return defaults


def atomic_write_text(path: Path, text: str, chmod_600: bool = False) -> None:
    """Ghi file nguyên tử qua file tạm + os.replace để tránh hỏng/mất dữ liệu khi tắt máy đột ngột."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        if chmod_600 and sys.platform != "win32":
            try:
                os.chmod(tmp_path, 0o600)
            except OSError:
                pass
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def backup_before_overwrite(path: Path, max_keep: int = 5) -> None:
    """Lưu bản dự phòng trước khi Cloud ghi đè để tránh mất dữ liệu khi xung đột."""
    try:
        if not path.exists() or path.stat().st_size == 0:
            return
        bdir = APPDATA_DIR / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dst = bdir / f"{path.stem}_{stamp}{path.suffix}.bak"
        shutil.copy2(path, dst)
        pattern = f"{path.stem}_*{path.suffix}.bak"
        old = sorted(bdir.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
        for extra in old[max_keep:]:
            try:
                extra.unlink()
            except OSError:
                pass
    except Exception:
        pass


def save_settings(new_data: dict) -> dict:
    """Lưu cấu hình người dùng."""
    current = load_settings()
    current.update(new_data)
    atomic_write_text(SETTINGS_FILE, json.dumps(current, ensure_ascii=False, indent=2), chmod_600=True)
    return current


def get_md_path() -> Path:
    return Path(load_settings().get("md_path") or str(DEFAULT_MD_PATH))


def load_history() -> list[dict]:
    """Đọc lịch sử các việc đã xong/đã xóa gần nhất."""
    _migrate_legacy_if_needed()
    try:
        if HISTORY_FILE.exists():
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def save_history(items: list[dict]) -> list[dict]:
    """Lưu lịch sử (giữ tối đa 50 mục mới nhất)."""
    trimmed = items[:50]
    atomic_write_text(HISTORY_FILE, json.dumps(trimmed, ensure_ascii=False, indent=2))
    return trimmed
