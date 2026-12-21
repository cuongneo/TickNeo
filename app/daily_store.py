"""Quản lý kho Việc Hằng Ngày (TickDaily) và vòng lặp thông báo Windows."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
import os
import subprocess
import sys
import threading
import time
import uuid

from app.config import APPDATA_DIR, DAILY_FILE, DAILY_FOLDERS_FILE, load_settings

DEFAULT_DAILY_FOLDERS = ["Công ty", "Cá nhân"]

_DAILY_LOCK = threading.Lock()
_REMINDER_STARTED = False
_RECENT_ALERTS: list[dict] = []
_OVERLAY_ALERTS: list[dict] = []


def get_daily_fingerprint() -> str:
    """Trả về dấu vân tay thời gian/kích thước của file Việc Hằng Ngày & Thư mục để UI tự làm mới."""
    parts = []
    for p in (DAILY_FILE, DAILY_FOLDERS_FILE):
        try:
            st = p.stat()
            parts.append(f"{p.name}:{int(st.st_mtime_ns)}:{st.st_size}")
        except Exception:
            parts.append(f"{p.name}:0:0")
    return "|".join(parts)


def load_daily_tasks() -> list[dict]:
    with _DAILY_LOCK:
        try:
            if DAILY_FILE.exists():
                data = json.loads(DAILY_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
        except Exception:
            pass
        return []


def save_daily_tasks(items: list[dict]) -> list[dict]:
    with _DAILY_LOCK:
        APPDATA_DIR.mkdir(parents=True, exist_ok=True)
        DAILY_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        return items


def load_daily_folders() -> list[str]:
    with _DAILY_LOCK:
        try:
            if DAILY_FOLDERS_FILE.exists():
                data = json.loads(DAILY_FOLDERS_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    cleaned = []
                    for x in data:
                        s = str(x or "").strip()
                        if s and s not in cleaned:
                            cleaned.append(s)
                    return cleaned
        except Exception:
            pass
        return list(DEFAULT_DAILY_FOLDERS)


def save_daily_folders(folders: list[str]) -> list[str]:
    with _DAILY_LOCK:
        cleaned = []
        for x in folders:
            s = str(x or "").strip()
            if s and s not in cleaned:
                cleaned.append(s)
        APPDATA_DIR.mkdir(parents=True, exist_ok=True)
        DAILY_FOLDERS_FILE.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
        return cleaned


def add_daily_folder(name: str) -> dict:
    clean = (name or "").strip()
    if not clean:
        return {"ok": False, "error": "Tên thư mục không được để trống."}
    folders = load_daily_folders()
    if any(f.lower() == clean.lower() for f in folders):
        return {"ok": False, "error": f"Thư mục '{clean}' đã tồn tại."}
    folders.append(clean)
    saved = save_daily_folders(folders)
    return {"ok": True, "folders": saved, "name": clean}


def rename_daily_folder(old_name: str, new_name: str) -> dict:
    old_c = (old_name or "").strip()
    new_c = (new_name or "").strip()
    if not old_c or not new_c:
        return {"ok": False, "error": "Tên thư mục không hợp lệ."}
    folders = load_daily_folders()
    if old_c not in folders:
        return {"ok": False, "error": f"Không tìm thấy thư mục '{old_c}'."}
    if old_c.lower() != new_c.lower() and any(f.lower() == new_c.lower() for f in folders):
        return {"ok": False, "error": f"Thư mục '{new_c}' đã tồn tại."}
    new_folders = [new_c if f == old_c else f for f in folders]
    saved_folders = save_daily_folders(new_folders)
    items = load_daily_tasks()
    changed = False
    now_iso = datetime.now().isoformat(timespec="seconds")
    for it in items:
        if (it.get("folder") or "").strip() == old_c:
            it["folder"] = new_c
            it["updated_at"] = now_iso
            changed = True
    if changed:
        save_daily_tasks(items)
    return {"ok": True, "folders": saved_folders, "items": items, "name": new_c}


def delete_daily_folder(name: str) -> dict:
    clean = (name or "").strip()
    folders = load_daily_folders()
    if clean not in folders:
        return {"ok": False, "error": f"Không tìm thấy thư mục '{clean}'."}
    saved_folders = save_daily_folders([f for f in folders if f != clean])
    items = load_daily_tasks()
    changed = False
    now_iso = datetime.now().isoformat(timespec="seconds")
    for it in items:
        if (it.get("folder") or "").strip() == clean:
            it["folder"] = ""
            it["updated_at"] = now_iso
            changed = True
    if changed:
        save_daily_tasks(items)
    return {"ok": True, "folders": saved_folders, "items": items}


def add_daily_task(
    title: str,
    note: str = "",
    due_date: str = "",
    due_time: str = "",
    repeat: str = "none",
    priority: str = "medium",
    folder: str = "",
    tags: list[str] | None = None,
    subtasks: list[dict] | None = None,
    source_ai: str = "",
) -> dict:
    items = load_daily_tasks()
    now_iso = datetime.now().isoformat(timespec="seconds")
    folder_clean = (folder or "").strip()
    task = {
        "id": f"dl_{uuid.uuid4().hex[:8]}",
        "title": title.strip(),
        "note": note.strip(),
        "due_date": due_date.strip(),
        "due_time": due_time.strip(),
        "repeat": repeat if repeat in ("none", "daily", "weekly", "monthly") else "none",
        "priority": priority if priority in ("high", "medium", "low") else "medium",
        "folder": folder_clean,
        "tags": [t.strip() for t in (tags or []) if t and t.strip()],
        "subtasks": subtasks or [],
        "done": False,
        "notified": False,
        "source_ai": source_ai.strip(),
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    items.insert(0, task)
    save_daily_tasks(items)
    return {"ok": True, "task": task, "items": items}


def update_daily_task(task_id: str, patch: dict) -> dict:
    items = load_daily_tasks()
    target = None
    for item in items:
        if item.get("id") == task_id:
            for k in ("title", "note", "due_date", "due_time", "repeat", "priority", "folder", "tags", "subtasks", "done"):
                if k in patch and patch[k] is not None:
                    item[k] = patch[k]
            if "due_date" in patch or "due_time" in patch:
                item["notified"] = False
            item["updated_at"] = datetime.now().isoformat(timespec="seconds")
            target = item
            break
    if not target:
        return {"ok": False, "error": "Không tìm thấy việc hằng ngày."}
    save_daily_tasks(items)
    return {"ok": True, "task": target, "items": items}


def _next_due_date(date_str: str, repeat: str) -> str:
    try:
        base = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else datetime.now().date()
    except Exception:
        base = datetime.now().date()
    if repeat == "daily":
        return (base + timedelta(days=1)).strftime("%Y-%m-%d")
    if repeat == "weekly":
        return (base + timedelta(days=7)).strftime("%Y-%m-%d")
    if repeat == "monthly":
        month = base.month + 1
        year = base.year + (1 if month > 12 else 0)
        month = 1 if month > 12 else month
        day = min(base.day, 28)
        return f"{year:04d}-{month:02d}-{day:02d}"
    return date_str


def toggle_daily_task(task_id: str, done: bool) -> dict:
    items = load_daily_tasks()
    target = None
    spawned = None
    for item in items:
        if item.get("id") == task_id:
            item["done"] = bool(done)
            item["updated_at"] = datetime.now().isoformat(timespec="seconds")
            target = item
            # Nếu hoàn thành việc lặp lại -> tự tạo kỳ tiếp theo
            if done and item.get("repeat") in ("daily", "weekly", "monthly"):
                next_date = _next_due_date(item.get("due_date", ""), item["repeat"])
                spawned = {
                    **item,
                    "id": f"dl_{uuid.uuid4().hex[:8]}",
                    "due_date": next_date,
                    "done": False,
                    "notified": False,
                    "subtasks": [{**s, "done": False} for s in item.get("subtasks", [])],
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                }
                item["repeat"] = "none"
            break
    if not target:
        return {"ok": False, "error": "Không tìm thấy việc."}
    if spawned:
        items.insert(0, spawned)
    save_daily_tasks(items)
    return {"ok": True, "task": target, "spawned": spawned, "items": items}


def delete_daily_task(task_id: str) -> dict:
    items = load_daily_tasks()
    new_items = [it for it in items if it.get("id") != task_id]
    if len(new_items) == len(items):
        return {"ok": False, "error": "Không tìm thấy việc để xóa."}
    save_daily_tasks(new_items)
    return {"ok": True, "items": new_items}


def snooze_daily_task(task_id: str, minutes: int = 10) -> dict:
    """Hoãn nhắc lịch thêm N phút kể từ thời điểm hiện tại."""
    mins = max(1, min(int(minutes or 10), 1440))
    items = load_daily_tasks()
    target = None
    next_dt = datetime.now() + timedelta(minutes=mins)
    for item in items:
        if item.get("id") == task_id:
            item["due_date"] = next_dt.strftime("%Y-%m-%d")
            item["due_time"] = next_dt.strftime("%H:%M")
            item["notified"] = False
            item["done"] = False
            item["updated_at"] = datetime.now().isoformat(timespec="seconds")
            target = item
            break
    if not target:
        return {"ok": False, "error": "Không tìm thấy việc để hoãn nhắc."}
    save_daily_tasks(items)
    return {"ok": True, "task": target, "items": items, "next_time": next_dt.strftime("%H:%M")}


def _send_os_notification(title: str, message: str) -> None:
    if os.name == "nt":
        try:
            safe_t = title.replace("'", "''").replace("\n", " ")[:80]
            safe_m = message.replace("'", "''").replace("\n", " ")[:180]
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
                "$tpl = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                f"$tpl.GetElementsByTagName('text').Item(0).AppendChild($tpl.CreateTextNode('{safe_t}')) | Out-Null;"
                f"$tpl.GetElementsByTagName('text').Item(1).AppendChild($tpl.CreateTextNode('{safe_m}')) | Out-Null;"
                "$toast = [Windows.UI.Notifications.ToastNotification]::new($tpl);"
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('TickNeo').Show($toast);"
            )
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                creationflags=subprocess.CREATE_NO_WINDOW,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
    elif sys.platform == "darwin":
        try:
            safe_t = title.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")[:80]
            safe_m = message.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")[:180]
            script = f'display notification "{safe_m}" with title "{safe_t}" sound name "Glass"'
            subprocess.Popen(["osascript", "-e", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass


def pop_recent_alerts() -> list[dict]:
    global _RECENT_ALERTS
    out = list(_RECENT_ALERTS)
    _RECENT_ALERTS = []
    return out


def pop_overlay_alerts() -> list[dict]:
    global _OVERLAY_ALERTS
    out = list(_OVERLAY_ALERTS)
    _OVERLAY_ALERTS = []
    return out


def push_test_alert() -> dict:
    """Đẩy 1 thông báo mẫu để người dùng kiểm tra giao diện Thẻ Báo Thức + Chuông ngay lập tức."""
    now_t = datetime.now().strftime("%H:%M")
    sample = {
        "id": "__test__",
        "title": "Thử thông báo nhắc lịch TickNeo",
        "note": "Khi đến đúng ngày giờ nhắc, thẻ nổi này sẽ bật đè lên mọi ứng dụng kèm tiếng chuông để anh không bao giờ bỏ lỡ việc!",
        "due_date": datetime.now().strftime("%Y-%m-%d"),
        "due_time": now_t,
        "folder": "Kiểm tra nhanh",
        "priority": "high",
        "is_test": True,
    }
    _OVERLAY_ALERTS.append(sample)
    _RECENT_ALERTS.append({"id": sample["id"], "title": sample["title"], "time": now_t})
    _send_os_notification("⏰ TickNeo — Thử thông báo nhắc lịch", sample["title"])
    return sample


def start_reminder_loop() -> None:
    global _REMINDER_STARTED
    if _REMINDER_STARTED:
        return
    _REMINDER_STARTED = True

    def _loop() -> None:
        time.sleep(3.0)
        while True:
            try:
                if load_settings().get("notifications_enabled", True):
                    now = datetime.now()
                    items = load_daily_tasks()
                    changed = False
                    for item in items:
                        if item.get("done") or item.get("notified"):
                            continue
                        d_str = (item.get("due_date") or "").strip()
                        t_str = (item.get("due_time") or "").strip()
                        if not d_str or not t_str:
                            continue
                        try:
                            due_dt = datetime.strptime(f"{d_str} {t_str}", "%Y-%m-%d %H:%M")
                        except Exception:
                            continue
                        if due_dt <= now:
                            item["notified"] = True
                            changed = True
                            alert_payload = {
                                "id": item["id"],
                                "title": item["title"],
                                "note": item.get("note", ""),
                                "due_date": d_str,
                                "due_time": t_str,
                                "folder": item.get("folder", ""),
                                "priority": item.get("priority", "medium"),
                                "is_test": False,
                            }
                            _RECENT_ALERTS.append({"id": item["id"], "title": item["title"], "time": t_str})
                            _OVERLAY_ALERTS.append(alert_payload)
                            _send_os_notification("⏰ TickNeo — Đến giờ làm việc", item["title"])
                    if changed:
                        save_daily_tasks(items)
            except Exception:
                pass
            time.sleep(20.0)

    threading.Thread(target=_loop, daemon=True).start()
