"""FastAPI backend cho ứng dụng TickNeo (Nhắc việc AI & Hằng ngày)."""

from __future__ import annotations

import json
import secrets
import sys
import urllib.request
import uuid
import webbrowser
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.ai_rules import get_ai_catalog
from app.cloud_sync import get_cloud_qr, get_cloud_status, save_cloud_config, save_e2e_key, start_background_sync, sync_with_cloud
from app.config import (
    APP_AUTHOR,
    APP_NAME,
    APP_TITLE,
    APP_VERSION,
    STATIC_DIR,
    get_md_path,
    load_history,
    load_settings,
    save_history,
    save_settings,
)
from app.daily_store import (
    add_daily_folder,
    add_daily_task,
    clear_notifications,
    delete_daily_folder,
    delete_daily_task,
    delete_notification,
    get_daily_fingerprint,
    get_notifications_fingerprint,
    load_daily_folders,
    load_daily_tasks,
    load_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    pop_overlay_alerts,
    pop_recent_alerts,
    push_morning_briefing,
    push_test_alert,
    rename_daily_folder,
    reorder_daily_tasks,
    restore_daily_task,
    save_daily_folders,
    save_daily_tasks,
    snooze_daily_task,
    start_reminder_loop,
    toggle_daily_task,
    update_daily_task,
)
from app.md_store import (
    add_task,
    complete_tasks,
    get_watched_fingerprint,
    load_tasks,
    open_in_explorer,
    restore_history_item,
    scan_folder_files,
    update_task,
)

if sys.platform == "win32":
    import winreg
else:
    winreg = None

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"

api = FastAPI(title=f"{APP_NAME} API", version=APP_VERSION)
api.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _safe_settings(settings: dict) -> dict:
    """Ẩn cloud_token & cloud_e2e_key khỏi phản hồi API cục bộ để tránh lộ khóa bí mật ra frontend."""
    clean = dict(settings)
    has_token = bool(clean.pop("cloud_token", ""))
    has_e2e = bool(clean.pop("cloud_e2e_key", ""))
    clean["has_cloud_token"] = has_token
    clean["has_e2e_key"] = has_e2e
    return clean


_LOCAL_API_TOKEN = secrets.token_hex(24)
_PUBLIC_API_PATHS = {"/api/info", "/api/window/show"}


def set_local_api_token(token: str) -> None:
    global _LOCAL_API_TOKEN
    if token:
        _LOCAL_API_TOKEN = token


def get_local_api_token() -> str:
    return _LOCAL_API_TOKEN


@api.middleware("http")
async def _local_origin_guard(request: Request, call_next):
    """Chặn DNS rebinding, CSRF chéo miền và xác thực khóa phiên cục bộ cho mọi API nhạy cảm."""
    host = (request.headers.get("host") or "").lower().split(":")[0]
    if host and host not in ("127.0.0.1", "localhost"):
        return JSONResponse({"detail": "Forbidden host"}, status_code=403)
    origin = (request.headers.get("origin") or "").lower()
    if origin and not (
        origin.startswith("http://127.0.0.1:")
        or origin.startswith("http://localhost:")
        or origin in ("http://127.0.0.1", "http://localhost")
    ):
        return JSONResponse({"detail": "Forbidden origin"}, status_code=403)
    path = request.url.path
    if path.startswith("/api/") and path not in _PUBLIC_API_PATHS:
        supplied = request.headers.get("x-tickneo-token") or ""
        if not supplied or not secrets.compare_digest(supplied, _LOCAL_API_TOKEN):
            return JSONResponse({"detail": "Unauthorized local request"}, status_code=401)
    return await call_next(request)

start_reminder_loop()

_show_window_cb = None
_toggle_window_cb = None
_hide_window_cb = None
_set_window_mode_cb = None
_set_window_pin_cb = None
_get_window_state_cb = None
_quit_app_cb = None


def register_show_window_callback(cb) -> None:
    global _show_window_cb
    _show_window_cb = cb


def register_toggle_window_callback(cb) -> None:
    global _toggle_window_cb
    _toggle_window_cb = cb


def register_window_mode_callbacks(set_cb, get_cb, hide_cb=None, pin_cb=None) -> None:
    global _set_window_mode_cb, _get_window_state_cb, _hide_window_cb, _set_window_pin_cb
    _set_window_mode_cb = set_cb
    _get_window_state_cb = get_cb
    _hide_window_cb = hide_cb
    _set_window_pin_cb = pin_cb


def register_quit_app_callback(cb) -> None:
    global _quit_app_cb
    _quit_app_cb = cb


class CompleteRequest(BaseModel):
    ids: list[str]
    action: str = "done"


class RestoreHistoryRequest(BaseModel):
    uid: str


class AddTaskRequest(BaseModel):
    project: str
    type: str
    title: str
    guide: str = ""
    priority: str = "Vàng"


class UpdateTaskRequest(BaseModel):
    id: str
    type: str
    title: str
    guide: str = ""
    priority: str = "Vàng"


class OpenPathRequest(BaseModel):
    path: str
    project: str = ""


class OpenUrlRequest(BaseModel):
    url: str


class SettingsRequest(BaseModel):
    md_path: str | None = None
    theme: str | None = None
    auto_sync_js: bool | None = None
    auto_sync_cloud: bool | None = None
    onboarding_done: bool | None = None
    ai_tools: list[str] | None = None
    workspaces: list[dict] | None = None
    active_workspace_id: str | None = None
    notifications_enabled: bool | None = None
    morning_briefing_enabled: bool | None = None
    morning_briefing_time: str | None = None
    minimize_to_tray: bool | None = None
    start_minimized: bool | None = None
    floating_bubble_enabled: bool | None = None
    bubble_click_mode: str | None = None
    bubble_compact_topmost: bool | None = None
    compact_width: int | None = None
    compact_height: int | None = None
    full_width: int | None = None
    full_height: int | None = None
    quick_hotkey: str | None = None
    clipboard_mode: str | None = None
    bubble_auto_hide_fullscreen: bool | None = None
    bubble_auto_dim: bool | None = None
    bubble_opacity: float | None = None
    privacy_blur: bool | None = None
    bubble_x: int | None = None
    bubble_y: int | None = None
    quick_last_tab: str | None = None
    quick_last_folder: str | None = None
    quick_last_project: str | None = None


class StartupRequest(BaseModel):
    enable: bool


class ScanFolderRequest(BaseModel):
    folder: str


class OnboardingSaveRequest(BaseModel):
    ai_tools: list[str]
    workspace_name: str = ""
    folder: str = ""
    mode: str = "files"
    files: list[str] = []
    primary_ai: str = "antigravity"
    replace_existing: bool = False


class DailyAddRequest(BaseModel):
    title: str
    note: str = ""
    due_date: str = ""
    due_time: str = ""
    repeat: str = "none"
    priority: str = "medium"
    folder: str = ""
    tags: list[str] = []
    subtasks: list[dict] = []
    source_ai: str = ""


class DailyUpdateRequest(BaseModel):
    id: str
    title: str | None = None
    note: str | None = None
    due_date: str | None = None
    due_time: str | None = None
    repeat: str | None = None
    priority: str | None = None
    folder: str | None = None
    tags: list[str] | None = None
    subtasks: list[dict] | None = None
    done: bool | None = None


class DailyFolderAddRequest(BaseModel):
    name: str


class DailyFolderRenameRequest(BaseModel):
    old_name: str
    new_name: str


class DailyFolderDeleteRequest(BaseModel):
    name: str


class DailyToggleRequest(BaseModel):
    id: str
    done: bool


class DailyDeleteRequest(BaseModel):
    id: str


class DailyRestoreRequest(BaseModel):
    task: dict


MAC_PLIST = Path.home() / "Library" / "LaunchAgents" / "com.neoc.tickneo.plist"


def _get_startup_enabled() -> bool:
    if sys.platform == "darwin":
        return MAC_PLIST.exists()
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def _set_startup_enabled(enable: bool) -> bool:
    if sys.platform == "darwin":
        try:
            if enable:
                MAC_PLIST.parent.mkdir(parents=True, exist_ok=True)
                app_bin = sys.executable if getattr(sys, "frozen", False) else "/Applications/TickNeo.app/Contents/MacOS/TickNeo"
                plist_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    '<plist version="1.0"><dict>\n'
                    '  <key>Label</key><string>com.neoc.tickneo</string>\n'
                    f'  <key>ProgramArguments</key><array><string>{app_bin}</string></array>\n'
                    '  <key>RunAtLoad</key><true/>\n'
                    '</dict></plist>\n'
                )
                MAC_PLIST.write_text(plist_xml, encoding="utf-8")
            else:
                if MAC_PLIST.exists():
                    MAC_PLIST.unlink()
            return _get_startup_enabled()
        except OSError as exc:
            raise HTTPException(status_code=500, detail=f"Không thể chỉnh khởi động cùng macOS: {exc}")
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as k:
            if enable:
                min_flag = " --minimized" if load_settings().get("start_minimized", True) else ""
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"{min_flag}'
                else:
                    cmd = f'"{sys.executable}" -m app.main{min_flag}'
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return _get_startup_enabled()
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Không thể chỉnh khởi động cùng Windows: {exc}")


@api.get("/")
def serve_index():
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    meta_tag = f'<meta name="tickneo-token" content="{_LOCAL_API_TOKEN}" />'
    if "</head>" in html:
        html = html.replace("</head>", f"  {meta_tag}\n</head>", 1)
    return HTMLResponse(content=html, headers={"Cache-Control": "no-store"})


@api.get("/api/info")
def api_info():
    return {
        "name": APP_NAME,
        "title": APP_TITLE,
        "version": APP_VERSION,
        "author": APP_AUTHOR,
        "settings": _safe_settings(load_settings()),
        "ai_catalog": get_ai_catalog(),
        "md_exists": get_md_path().exists(),
        "startup_enabled": _get_startup_enabled(),
    }


@api.get("/api/ai-catalog")
def api_ai_catalog():
    return {"items": get_ai_catalog()}


@api.post("/api/workspaces/scan")
def api_scan_folder(req: ScanFolderRequest):
    folder = req.folder.strip()
    if not folder or not Path(folder).exists():
        raise HTTPException(status_code=404, detail="Thư mục không tồn tại.")
    files = scan_folder_files(folder)
    return {"ok": True, "folder": folder, "files": files}


@api.post("/api/onboarding")
def api_save_onboarding(req: OnboardingSaveRequest):
    settings = load_settings()
    ai_tools = req.ai_tools or ["antigravity"]
    workspaces = [] if req.replace_existing else list(settings.get("workspaces") or [])

    if req.folder.strip() or req.files:
        folder_str = req.folder.strip()
        ws_name = req.workspace_name.strip() or (Path(folder_str).name if folder_str else "Dự án AI")
        ws_id = f"ws_{uuid.uuid4().hex[:6]}"
        new_ws = {
            "id": ws_id,
            "name": ws_name,
            "folder": folder_str,
            "mode": "autoscan" if req.mode == "autoscan" else "files",
            "files": [f.strip() for f in req.files if f.strip()],
            "ai_tool": req.primary_ai or ai_tools[0],
        }
        # Nếu trùng folder + mode thì cập nhật thay vì nhân bản
        replaced = False
        for idx, ex in enumerate(workspaces):
            if ex.get("folder") and ex.get("folder").lower() == folder_str.lower():
                new_ws["id"] = ex["id"]
                workspaces[idx] = new_ws
                replaced = True
                break
        if not replaced:
            workspaces.append(new_ws)

    patch = {
        "ai_tools": ai_tools,
        "workspaces": workspaces,
        "onboarding_done": True,
    }
    if req.files:
        patch["md_path"] = req.files[0]
    updated = save_settings(patch)
    return {"ok": True, "settings": _safe_settings(updated), "data": load_tasks("all")}


@api.get("/api/tasks")
def api_get_tasks(workspace: str = "all"):
    try:
        return load_tasks(workspace)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@api.get("/api/tasks/watch")
def api_watch_tasks():
    notifs = load_notifications()
    return {
        **get_watched_fingerprint(),
        "daily_fingerprint": get_daily_fingerprint(),
        "notif_fingerprint": get_notifications_fingerprint(),
        "unread_notifications": sum(1 for n in notifs if not n.get("read")),
        "alerts": pop_recent_alerts(),
    }


@api.get("/api/notifications")
def api_get_notifications():
    items = load_notifications()
    unread = sum(1 for n in items if not n.get("read"))
    return {"items": items, "unread": unread}


class NotifReadRequest(BaseModel):
    id: str
    read: bool = True


class NotifDeleteRequest(BaseModel):
    id: str


class NotifClearRequest(BaseModel):
    only_read: bool = False


@api.post("/api/notifications/read")
def api_read_notification(req: NotifReadRequest):
    return mark_notification_read(req.id, req.read)


@api.post("/api/notifications/read-all")
def api_read_all_notifications():
    return mark_all_notifications_read()


@api.post("/api/notifications/delete")
def api_delete_notification(req: NotifDeleteRequest):
    return delete_notification(req.id)


@api.post("/api/notifications/clear")
def api_clear_notifications(req: NotifClearRequest):
    return clear_notifications(req.only_read)


@api.get("/api/alerts/pending")
def api_pending_alerts():
    return {"alerts": pop_overlay_alerts()}


@api.post("/api/alerts/test")
def api_test_alert():
    return {"ok": True, "alert": push_test_alert()}


@api.post("/api/alerts/briefing-test")
def api_test_briefing():
    return {"ok": True, "alert": push_morning_briefing(is_test=True)}


@api.get("/api/tasks/mtime")
def api_tasks_mtime():
    fp = get_watched_fingerprint()
    return {"exists": fp["exists"], "mtime": fp["fingerprint"], "taskCount": fp["taskCount"]}


@api.post("/api/tasks/complete")
def api_complete_tasks(req: CompleteRequest):
    try:
        return complete_tasks(req.ids, req.action)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@api.get("/api/history")
def api_get_history():
    return {"items": load_history()}


@api.post("/api/history/restore")
def api_restore_history(req: RestoreHistoryRequest):
    try:
        res = restore_history_item(req.uid)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res.get("error", "Không tìm thấy mục."))
        return res
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@api.post("/api/history/clear")
def api_clear_history():
    save_history([])
    return {"ok": True}


@api.post("/api/tasks/add")
def api_add_task(req: AddTaskRequest):
    try:
        return add_task(req.project, req.type, req.title, req.guide, req.priority)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@api.post("/api/tasks/update")
def api_update_task(req: UpdateTaskRequest):
    try:
        res = update_task(req.id, req.type, req.title, req.guide, req.priority)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res.get("error", "Không tìm thấy việc."))
        return res
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# --- API Tab 2: Việc Hằng Ngày (TickDaily) ---
@api.get("/api/daily")
def api_get_daily():
    return {"items": load_daily_tasks(), "folders": load_daily_folders()}


@api.post("/api/daily/add")
def api_add_daily(req: DailyAddRequest):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="Thiếu tên công việc.")
    return add_daily_task(
        title=req.title,
        note=req.note,
        due_date=req.due_date,
        due_time=req.due_time,
        repeat=req.repeat,
        priority=req.priority,
        folder=req.folder,
        tags=req.tags,
        subtasks=req.subtasks,
        source_ai=req.source_ai,
    )


@api.post("/api/daily/folders/add")
def api_add_daily_folder(req: DailyFolderAddRequest):
    res = add_daily_folder(req.name)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@api.post("/api/daily/folders/rename")
def api_rename_daily_folder(req: DailyFolderRenameRequest):
    res = rename_daily_folder(req.old_name, req.new_name)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@api.post("/api/daily/folders/delete")
def api_delete_daily_folder(req: DailyFolderDeleteRequest):
    res = delete_daily_folder(req.name)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@api.post("/api/daily/update")
def api_update_daily(req: DailyUpdateRequest):
    res = update_daily_task(req.id, req.model_dump(exclude={"id"}))
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@api.post("/api/daily/toggle")
def api_toggle_daily(req: DailyToggleRequest):
    res = toggle_daily_task(req.id, req.done)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


class DailySnoozeRequest(BaseModel):
    id: str
    minutes: int = 10


@api.post("/api/daily/snooze")
def api_snooze_daily(req: DailySnoozeRequest):
    res = snooze_daily_task(req.id, req.minutes)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@api.post("/api/daily/delete")
def api_delete_daily(req: DailyDeleteRequest):
    res = delete_daily_task(req.id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@api.post("/api/daily/restore")
def api_restore_daily(req: DailyRestoreRequest):
    res = restore_daily_task(req.task)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


class DailyReorderRequest(BaseModel):
    ordered_ids: list[str]


@api.post("/api/daily/reorder")
def api_reorder_daily(req: DailyReorderRequest):
    res = reorder_daily_tasks(req.ordered_ids)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


class CloudE2ERequest(BaseModel):
    passphrase: str = ""


@api.post("/api/cloud/e2e")
def api_cloud_e2e(req: CloudE2ERequest):
    res = save_e2e_key(req.passphrase)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Không lưu được khóa E2E."))
    return res


@api.get("/api/backup/export")
def api_backup_export():
    from datetime import datetime as _dt
    return {
        "format": "tickneo-backup-v1",
        "exportedAt": _dt.now().isoformat(timespec="seconds"),
        "appVersion": APP_VERSION,
        "dailyTasks": load_daily_tasks(),
        "dailyFolders": load_daily_folders(),
        "history": load_history()[:50],
        "settings": _safe_settings(load_settings()),
    }


class BackupImportRequest(BaseModel):
    dailyTasks: list[dict] | None = None
    dailyFolders: list[str] | None = None
    history: list[dict] | None = None


@api.post("/api/backup/import")
def api_backup_import(req: BackupImportRequest):
    if req.dailyFolders is not None and isinstance(req.dailyFolders, list):
        save_daily_folders([str(x).strip() for x in req.dailyFolders if str(x).strip()])
    if req.dailyTasks is not None and isinstance(req.dailyTasks, list):
        save_daily_tasks(req.dailyTasks)
    if req.history is not None and isinstance(req.history, list):
        save_history(req.history[:50])
    try:
        if load_settings().get("auto_sync_cloud", True):
            sync_with_cloud(force_push=True)
    except Exception:
        pass
    return {
        "ok": True,
        "tasksCount": len(load_daily_tasks()),
        "foldersCount": len(load_daily_folders()),
    }


# --- Cloud Sync & System ---
@api.get("/api/cloud/status")
def api_cloud_status():
    start_background_sync()
    return get_cloud_status()


@api.post("/api/cloud/qr")
def api_cloud_qr():
    res = get_cloud_qr()
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Không tạo được mã QR."))
    return res


class CloudConfigRequest(BaseModel):
    gist_id: str = ""
    token: str = ""
    create_new: bool = False


@api.post("/api/cloud/config")
def api_cloud_config(req: CloudConfigRequest):
    res = save_cloud_config(gist_id=req.gist_id, token=req.token, create_new=req.create_new)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Không lưu được cấu hình Cloud."))
    return res


@api.post("/api/cloud/sync")
def api_cloud_sync():
    return sync_with_cloud(force_push=False)


@api.post("/api/open-path")
def api_open_path(req: OpenPathRequest):
    res = open_in_explorer(req.path, req.project)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Không mở được đường dẫn."))
    return res


@api.post("/api/open-md")
def api_open_md():
    md_path = get_md_path()
    return open_in_explorer(str(md_path), "")


@api.post("/api/open-url")
def api_open_url(req: OpenUrlRequest):
    url = req.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL không hợp lệ.")
    webbrowser.open(url)
    return {"ok": True}


class WindowToggleRequest(BaseModel):
    mode: str | None = None
    bubble_x: int | None = None
    bubble_y: int | None = None


class WindowModeRequest(BaseModel):
    mode: str = "full"


class WindowHideRequest(BaseModel):
    only_if_compact: bool = False


class WindowPinRequest(BaseModel):
    pinned: bool = False


@api.post("/api/window/show")
def api_show_window():
    if callable(_show_window_cb):
        try:
            _show_window_cb()
        except Exception:
            pass
    return {"ok": True}


@api.post("/api/window/hide")
def api_hide_window(req: WindowHideRequest | None = None):
    if callable(_hide_window_cb):
        try:
            res = _hide_window_cb(only_if_compact=bool(req.only_if_compact) if req else False)
            if isinstance(res, dict):
                return {"ok": True, **res}
        except Exception:
            pass
    return {"ok": True}


@api.post("/api/window/pin")
def api_pin_window(req: WindowPinRequest):
    if callable(_set_window_pin_cb):
        try:
            res = _set_window_pin_cb(bool(req.pinned))
            if isinstance(res, dict):
                return {"ok": True, **res}
        except Exception:
            pass
    return {"ok": True, "pinned": bool(req.pinned)}


@api.post("/api/window/toggle")
def api_toggle_window(req: WindowToggleRequest | None = None):
    if callable(_toggle_window_cb):
        try:
            res = _toggle_window_cb(
                mode=req.mode if req else None,
                bubble_x=req.bubble_x if req else None,
                bubble_y=req.bubble_y if req else None,
            )
            if isinstance(res, dict):
                return {"ok": True, **res}
        except Exception:
            pass
    return {"ok": True}


@api.post("/api/window/mode")
def api_set_window_mode(req: WindowModeRequest):
    if callable(_set_window_mode_cb):
        try:
            res = _set_window_mode_cb(req.mode)
            if isinstance(res, dict):
                return {"ok": True, **res}
        except Exception:
            pass
    return {"ok": True, "mode": req.mode}


@api.get("/api/window/state")
def api_get_window_state():
    if callable(_get_window_state_cb):
        try:
            res = _get_window_state_cb()
            if isinstance(res, dict):
                return {"ok": True, **res}
        except Exception:
            pass
    return {"ok": True, "visible": True, "mode": "full"}


@api.post("/api/app/quit")
def api_quit_app():
    if callable(_quit_app_cb):
        try:
            _quit_app_cb()
        except Exception:
            pass
    return {"ok": True}


@api.post("/api/settings")
def api_save_settings(req: SettingsRequest):
    patch = {k: v for k, v in req.model_dump().items() if v is not None}
    updated = save_settings(patch)
    return {"ok": True, "settings": _safe_settings(updated)}


@api.post("/api/startup")
def api_toggle_startup(req: StartupRequest):
    state = _set_startup_enabled(req.enable)
    return {"ok": True, "startup_enabled": state}


@api.get("/api/check-update")
def api_check_update():
    """Kiểm tra bản phát hành mới trên GitHub cuongneo/TickNeo."""
    url = "https://api.github.com/repos/cuongneo/TickNeo/releases/latest"
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        latest_tag = str(payload.get("tag_name", "")).lstrip("v")
        has_update = bool(latest_tag and latest_tag != APP_VERSION)
        raw_url = str(payload.get("html_url") or "")
        safe_release_url = (
            raw_url
            if raw_url.startswith("https://github.com/cuongneo/TickNeo/")
            else "https://github.com/cuongneo/TickNeo/releases"
        )
        return {
            "ok": True,
            "current": APP_VERSION,
            "latest": latest_tag or APP_VERSION,
            "has_update": has_update,
            "release_url": safe_release_url,
        }
    except Exception:
        return {
            "ok": True,
            "current": APP_VERSION,
            "latest": APP_VERSION,
            "has_update": False,
            "note": "Đang dùng bản mới nhất trên máy.",
        }
