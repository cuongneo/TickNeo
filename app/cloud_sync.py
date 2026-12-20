"""Đồng bộ 2 chiều VIEC-ANH-CAN-LAM.md & lịch sử với GitHub Secret Gist cho iPhone / Win / macOS."""

from __future__ import annotations

import base64
from datetime import datetime
import hashlib
from io import BytesIO
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request

from app.config import get_md_path, load_history, load_settings, save_history, save_settings
from app.daily_store import load_daily_folders, load_daily_tasks, save_daily_folders, save_daily_tasks
from app.md_store import parse_markdown, sync_viec_data_js

DEFAULT_GIST_ID = "aea471b7efae8e94441d97729c52ae11"
DEFAULT_PWA_URL = "https://tickneo.cuongthethoi.com/app.html"

_SYNC_LOCK = threading.Lock()
_LAST_ERROR = ""
_LAST_SYNC_TEXT = "Chưa đồng bộ"
_BG_STARTED = False


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _detect_gh_token() -> str:
    try:
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        proc = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=5,
            **kwargs,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        pass
    return ""


def get_cloud_credentials() -> tuple[str, str, str]:
    settings = load_settings()
    gist_id = (settings.get("cloud_gist_id") or DEFAULT_GIST_ID).strip()
    pwa_url = (settings.get("cloud_pwa_url") or DEFAULT_PWA_URL).strip()
    if pwa_url in ("https://cuongneo.github.io/viec-can-lam/", "https://vieccanlam.cuongthethoi.com/app.html"):
        pwa_url = DEFAULT_PWA_URL
    token = (settings.get("cloud_token") or "").strip()
    if not token:
        token = _detect_gh_token()
        if token:
            save_settings({"cloud_token": token, "cloud_gist_id": gist_id, "cloud_pwa_url": pwa_url})
    return gist_id, token, pwa_url


def _gist_request(method: str, gist_id: str, token: str, payload: dict | None = None) -> dict:
    url = f"https://api.github.com/gists/{gist_id}"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "TickNeo-NeoC",
        },
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sync_with_cloud(force_push: bool = False) -> dict:
    global _LAST_ERROR, _LAST_SYNC_TEXT
    if not _SYNC_LOCK.acquire(blocking=False):
        return {"ok": True, "skipped": True, "status": _LAST_SYNC_TEXT}
    try:
        gist_id, token, _ = get_cloud_credentials()
        if not gist_id or not token:
            _LAST_ERROR = "Chưa có GitHub Token"
            return {"ok": False, "error": _LAST_ERROR}

        md_path = get_md_path()
        if not md_path.exists():
            _LAST_ERROR = f"Không thấy {md_path}"
            return {"ok": False, "error": _LAST_ERROR}

        local_md = md_path.read_text(encoding="utf-8")
        local_daily = json.dumps(load_daily_tasks(), ensure_ascii=False, indent=2)
        local_folders = json.dumps(load_daily_folders(), ensure_ascii=False, indent=2)
        local_hash = _sha256(local_md + "\n---DAILY---\n" + local_daily + "\n---FOLDERS---\n" + local_folders)
        settings = load_settings()
        last_hash = settings.get("cloud_last_hash", "")
        last_gist_at = settings.get("cloud_last_gist_at", "")

        gist = _gist_request("GET", gist_id, token)
        gist_at = gist.get("updated_at", "")
        files = gist.get("files") or {}
        remote_md = (files.get("VIEC-ANH-CAN-LAM.md") or {}).get("content", "")
        remote_hist_raw = (files.get("viec-history.json") or {}).get("content", "[]")
        remote_daily_raw = (files.get("tickneo-daily.json") or {}).get("content", "[]")
        has_remote_folders = "tickneo-folders.json" in files
        remote_folders_raw = (files.get("tickneo-folders.json") or {}).get("content", local_folders)
        remote_hash = (
            _sha256(remote_md + "\n---DAILY---\n" + remote_daily_raw + "\n---FOLDERS---\n" + remote_folders_raw)
            if remote_md
            else ""
        )

        action = "unchanged"
        if force_push or (local_hash != last_hash and gist_at == last_gist_at) or not remote_md:
            if local_hash != remote_hash or force_push:
                hist = load_history()
                updated = _gist_request(
                    "PATCH",
                    gist_id,
                    token,
                    {
                        "files": {
                            "VIEC-ANH-CAN-LAM.md": {"content": local_md},
                            "viec-history.json": {"content": json.dumps(hist[:50], ensure_ascii=False, indent=2)},
                            "tickneo-daily.json": {"content": local_daily},
                            "tickneo-folders.json": {"content": local_folders},
                        }
                    },
                )
                gist_at = updated.get("updated_at", gist_at)
                action = "pushed"
            save_settings({"cloud_last_hash": local_hash, "cloud_last_gist_at": gist_at})
        elif gist_at != last_gist_at and remote_md and remote_hash != local_hash:
            md_path.write_text(remote_md, encoding="utf-8")
            parsed = parse_markdown(remote_md, source_file=str(md_path))
            sync_viec_data_js(md_path, parsed)
            try:
                remote_hist = json.loads(remote_hist_raw)
                if isinstance(remote_hist, list):
                    save_history(remote_hist[:50])
            except Exception:
                pass
            try:
                remote_daily = json.loads(remote_daily_raw)
                if isinstance(remote_daily, list):
                    save_daily_tasks(remote_daily)
            except Exception:
                pass
            if has_remote_folders:
                try:
                    remote_folders = json.loads(remote_folders_raw)
                    if isinstance(remote_folders, list):
                        save_daily_folders(remote_folders)
                except Exception:
                    pass
            save_settings({"cloud_last_hash": remote_hash, "cloud_last_gist_at": gist_at})
            action = "pulled"
        else:
            save_settings({"cloud_last_hash": local_hash, "cloud_last_gist_at": gist_at})

        _LAST_ERROR = ""
        _LAST_SYNC_TEXT = datetime.now().strftime("%H:%M:%S")
        return {"ok": True, "action": action, "lastSync": _LAST_SYNC_TEXT}
    except urllib.error.HTTPError as exc:
        _LAST_ERROR = f"GitHub HTTP {exc.code}"
        return {"ok": False, "error": _LAST_ERROR}
    except Exception as exc:
        _LAST_ERROR = str(exc)
        return {"ok": False, "error": _LAST_ERROR}
    finally:
        _SYNC_LOCK.release()


def _make_qr_data_url(text: str) -> str:
    if not text:
        return ""
    try:
        import qrcode

        qr = qrcode.QRCode(border=2, box_size=6)
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#111113", back_color="#ffffff")
        buf = BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    except Exception:
        return ""


def get_cloud_status() -> dict:
    gist_id, token, pwa_url = get_cloud_credentials()
    invite_url = ""
    if gist_id and token and pwa_url:
        invite_url = f"{pwa_url}#gist={gist_id}&token={token}"
    return {
        "enabled": bool(gist_id and token),
        "gistId": gist_id,
        "pwaUrl": pwa_url,
        "inviteUrl": invite_url,
        "qrDataUrl": _make_qr_data_url(invite_url),
        "lastSync": _LAST_SYNC_TEXT,
        "error": _LAST_ERROR,
    }


def start_background_sync() -> None:
    global _BG_STARTED
    if _BG_STARTED:
        return
    _BG_STARTED = True

    def _loop() -> None:
        time.sleep(2.0)
        while True:
            try:
                if load_settings().get("auto_sync_cloud", True):
                    sync_with_cloud(force_push=False)
            except Exception:
                pass
            time.sleep(12.0)

    threading.Thread(target=_loop, daemon=True).start()
