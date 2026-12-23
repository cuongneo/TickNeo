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

from app.config import APPDATA_DIR, DAILY_FILE, DAILY_FOLDERS_FILE, NOTIFICATIONS_FILE, atomic_write_text, load_settings, save_settings

DEFAULT_DAILY_FOLDERS = ["Công ty", "Cá nhân"]

_DAILY_LOCK = threading.Lock()
_NOTIF_LOCK = threading.Lock()
_REMINDER_STARTED = False
_RECENT_ALERTS: list[dict] = []
_OVERLAY_ALERTS: list[dict] = []


def get_notifications_fingerprint() -> str:
    try:
        st = NOTIFICATIONS_FILE.stat()
        return f"notif:{int(st.st_mtime_ns)}:{st.st_size}"
    except Exception:
        return "notif:0:0"


def load_notifications() -> list[dict]:
    with _NOTIF_LOCK:
        try:
            if NOTIFICATIONS_FILE.exists():
                data = json.loads(NOTIFICATIONS_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
        except Exception:
            pass
        return []


def save_notifications(items: list[dict]) -> list[dict]:
    trimmed = items[:80]
    with _NOTIF_LOCK:
        atomic_write_text(NOTIFICATIONS_FILE, json.dumps(trimmed, ensure_ascii=False, indent=2))
        return trimmed


def record_notification(alert: dict) -> dict:
    """Lưu thông báo vào Trung tâm Thông báo (notifications.json) và gắn notif_id."""
    kind = str(alert.get("kind") or ("test" if alert.get("is_test") else "reminder"))
    now_iso = datetime.now().isoformat(timespec="seconds")
    notif_id = f"nt_{uuid.uuid4().hex[:8]}"
    entry = {
        "notif_id": notif_id,
        "task_id": str(alert.get("id") or ""),
        "kind": kind,
        "title": str(alert.get("title") or "Thông báo TickNeo"),
        "note": str(alert.get("note") or ""),
        "folder": str(alert.get("folder") or ""),
        "due_date": str(alert.get("due_date") or ""),
        "due_time": str(alert.get("due_time") or datetime.now().strftime("%H:%M")),
        "priority": str(alert.get("priority") or "medium"),
        "is_test": bool(alert.get("is_test")),
        "read": False,
        "created_at": now_iso,
    }
    if kind == "briefing":
        entry["date"] = str(alert.get("date") or datetime.now().strftime("%d/%m/%Y"))
        entry["overdue_count"] = int(alert.get("overdue_count", 0))
        entry["today_count"] = int(alert.get("today_count", 0))
        entry["ai_urgent_count"] = int(alert.get("ai_urgent_count", 0))
        entry["highlights"] = list(alert.get("highlights") or [])
    items = load_notifications()
    items.insert(0, entry)
    save_notifications(items)
    return entry


def mark_notification_read(notif_id: str, read: bool = True) -> dict:
    items = load_notifications()
    found = False
    for it in items:
        if it.get("notif_id") == notif_id:
            it["read"] = bool(read)
            found = True
            break
    if found:
        save_notifications(items)
    unread = sum(1 for x in items if not x.get("read"))
    return {"ok": True, "items": items, "unread": unread}


def mark_all_notifications_read() -> dict:
    items = load_notifications()
    for it in items:
        it["read"] = True
    save_notifications(items)
    return {"ok": True, "items": items, "unread": 0}


def delete_notification(notif_id: str) -> dict:
    items = [it for it in load_notifications() if it.get("notif_id") != notif_id]
    save_notifications(items)
    unread = sum(1 for x in items if not x.get("read"))
    return {"ok": True, "items": items, "unread": unread}


def clear_notifications(only_read: bool = False) -> dict:
    items = load_notifications()
    if only_read:
        items = [it for it in items if not it.get("read")]
    else:
        items = []
    save_notifications(items)
    unread = sum(1 for x in items if not x.get("read"))
    return {"ok": True, "items": items, "unread": unread}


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
        atomic_write_text(DAILY_FILE, json.dumps(items, ensure_ascii=False, indent=2))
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
        atomic_write_text(DAILY_FOLDERS_FILE, json.dumps(cleaned, ensure_ascii=False, indent=2))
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
    removed = next((it for it in items if it.get("id") == task_id), None)
    new_items = [it for it in items if it.get("id") != task_id]
    if removed is None:
        return {"ok": False, "error": "Không tìm thấy việc để xóa."}
    save_daily_tasks(new_items)
    return {"ok": True, "deleted": removed, "items": new_items}


def reorder_daily_tasks(ordered_ids: list[str]) -> dict:
    """Sắp xếp lại thứ tự việc hằng ngày theo danh sách ID kéo thả."""
    if not isinstance(ordered_ids, list) or not ordered_ids:
        return {"ok": False, "error": "Danh sách thứ tự không hợp lệ."}
    items = load_daily_tasks()
    by_id = {it.get("id"): it for it in items}
    seen = set()
    new_items = []
    for tid in ordered_ids:
        if tid in by_id and tid not in seen:
            new_items.append(by_id[tid])
            seen.add(tid)
    for it in items:
        if it.get("id") not in seen:
            new_items.append(it)
    save_daily_tasks(new_items)
    return {"ok": True, "items": new_items}


def restore_daily_task(task: dict) -> dict:
    """Khôi phục 1 việc hằng ngày vừa xóa hoặc hoàn tác trạng thái cũ."""
    if not isinstance(task, dict) or not task.get("title"):
        return {"ok": False, "error": "Dữ liệu khôi phục không hợp lệ."}
    items = load_daily_tasks()
    tid = task.get("id") or f"dl_{uuid.uuid4().hex[:8]}"
    restored = {
        **task,
        "id": tid,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    items = [it for it in items if it.get("id") != tid]
    items.insert(0, restored)
    save_daily_tasks(items)
    return {"ok": True, "task": restored, "items": items}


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
    safe_t = str(title or "").replace("\r", " ").replace("\n", " ").strip()[:80]
    safe_m = str(message or "").replace("\r", " ").replace("\n", " ").strip()[:180]
    if os.name == "nt":
        try:
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
                "$tpl = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                "$tpl.GetElementsByTagName('text').Item(0).AppendChild($tpl.CreateTextNode($env:TN_TITLE)) | Out-Null;"
                "$tpl.GetElementsByTagName('text').Item(1).AppendChild($tpl.CreateTextNode($env:TN_MSG)) | Out-Null;"
                "$toast = [Windows.UI.Notifications.ToastNotification]::new($tpl);"
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('TickNeo').Show($toast);"
            )
            env = {**os.environ, "TN_TITLE": safe_t, "TN_MSG": safe_m}
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                creationflags=subprocess.CREATE_NO_WINDOW,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
    elif sys.platform == "darwin":
        try:
            subprocess.Popen(
                [
                    "osascript",
                    "-e",
                    "on run argv",
                    "-e",
                    'display notification (item 2 of argv) with title (item 1 of argv) sound name "Glass"',
                    "-e",
                    "end run",
                    "--",
                    safe_t,
                    safe_m,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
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
        "kind": "test",
        "title": "Thử thông báo nhắc lịch TickNeo",
        "note": "Khi đến đúng ngày giờ nhắc, thẻ nổi này sẽ bật đè lên mọi ứng dụng kèm tiếng chuông để anh không bao giờ bỏ lỡ việc!",
        "due_date": datetime.now().strftime("%Y-%m-%d"),
        "due_time": now_t,
        "folder": "Kiểm tra nhanh",
        "priority": "high",
        "is_test": True,
    }
    rec = record_notification(sample)
    sample["notif_id"] = rec["notif_id"]
    _OVERLAY_ALERTS.append(dict(sample))
    _RECENT_ALERTS.append(dict(sample))
    _send_os_notification("⏰ TickNeo — Thử thông báo nhắc lịch", sample["title"])
    return sample


def build_morning_briefing_payload(is_test: bool = False) -> dict:
    """Tổng hợp số liệu Điểm tin sáng (Quá hạn, Hôm nay, TickAI Làm ngay)."""
    today_iso = datetime.now().strftime("%Y-%m-%d")
    now_t = datetime.now().strftime("%H:%M")
    items = load_daily_tasks()
    overdue_items = []
    today_items = []
    for it in items:
        if it.get("done"):
            continue
        dd = (it.get("due_date") or "").strip()
        if dd and dd < today_iso:
            overdue_items.append(it)
        elif dd == today_iso:
            today_items.append(it)

    ai_urgent_items = []
    ai_total = 0
    try:
        from app.md_store import load_tasks as load_ai_tasks
        ai_data = load_ai_tasks("all")
        for proj in ai_data.get("projects") or []:
            for t in proj.get("tasks") or []:
                ai_total += 1
                if "đỏ" in str(t.get("priority", "")).lower():
                    ai_urgent_items.append(t)
    except Exception:
        pass

    highlights: list[str] = []
    for it in overdue_items[:2]:
        highlights.append(f"🔴 [Quá hạn] {it.get('title', '')}")
    for it in today_items[:2]:
        t_lbl = f" ({it.get('due_time')})" if it.get("due_time") else ""
        highlights.append(f"📅 [Hôm nay{t_lbl}] {it.get('title', '')}")
    for t in ai_urgent_items[:2]:
        if len(highlights) < 4:
            highlights.append(f"🤖 [TickAI] {t.get('id', '')} {t.get('title', '')}".strip())

    return {
        "id": "__briefing_test__" if is_test else f"__briefing_{today_iso}__",
        "kind": "briefing",
        "title": "Điểm tin sáng TickNeo",
        "date": datetime.now().strftime("%d/%m/%Y"),
        "due_time": now_t,
        "overdue_count": len(overdue_items),
        "today_count": len(today_items),
        "ai_urgent_count": len(ai_urgent_items),
        "ai_total": ai_total,
        "highlights": highlights[:4],
        "is_test": is_test,
    }


def push_morning_briefing(is_test: bool = False) -> dict:
    payload = build_morning_briefing_payload(is_test=is_test)
    rec = record_notification(payload)
    payload["notif_id"] = rec["notif_id"]
    _OVERLAY_ALERTS.append(dict(payload))
    _RECENT_ALERTS.append(dict(payload))
    summary = (
        f"Quá hạn: {payload['overdue_count']} · Hôm nay: {payload['today_count']} · "
        f"TickAI làm ngay: {payload['ai_urgent_count']}"
    )
    _send_os_notification("☀️ TickNeo — Điểm tin sáng", summary)
    return payload


def start_reminder_loop() -> None:
    global _REMINDER_STARTED
    if _REMINDER_STARTED:
        return
    _REMINDER_STARTED = True

    def _loop() -> None:
        time.sleep(3.0)
        while True:
            try:
                settings = load_settings()
                if settings.get("notifications_enabled", True):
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
                                "kind": "reminder",
                                "title": item["title"],
                                "note": item.get("note", ""),
                                "due_date": d_str,
                                "due_time": t_str,
                                "folder": item.get("folder", ""),
                                "priority": item.get("priority", "medium"),
                                "is_test": False,
                            }
                            rec = record_notification(alert_payload)
                            alert_payload["notif_id"] = rec["notif_id"]
                            _RECENT_ALERTS.append(dict(alert_payload))
                            _OVERLAY_ALERTS.append(dict(alert_payload))
                            _send_os_notification("⏰ TickNeo — Đến giờ làm việc", item["title"])
                    if changed:
                        save_daily_tasks(items)

                # Điểm tin sáng tự động (1 lần/ngày trong khung giờ buổi sáng)
                if settings.get("morning_briefing_enabled", True):
                    now = datetime.now()
                    today_iso = now.strftime("%Y-%m-%d")
                    last_brief = str(settings.get("morning_briefing_last_date") or "")
                    brief_time = str(settings.get("morning_briefing_time") or "08:30").strip()
                    if last_brief != today_iso and brief_time:
                        try:
                            b_dt = datetime.strptime(f"{today_iso} {brief_time}", "%Y-%m-%d %H:%M")
                            if b_dt <= now <= b_dt + timedelta(hours=4):
                                save_settings({"morning_briefing_last_date": today_iso})
                                push_morning_briefing(is_test=False)
                        except Exception:
                            pass
            except Exception:
                pass
            time.sleep(20.0)

    threading.Thread(target=_loop, daemon=True).start()
