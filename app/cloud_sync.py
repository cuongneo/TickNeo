"""Đồng bộ 2 chiều VIEC-ANH-CAN-LAM.md & lịch sử với GitHub Secret Gist cho iPhone / Win / macOS."""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
from datetime import datetime
import hashlib
from io import BytesIO
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

from app.config import (
    DAILY_FILE,
    DAILY_FOLDERS_FILE,
    atomic_write_text,
    backup_before_overwrite,
    get_md_path,
    load_history,
    load_settings,
    save_history,
    save_settings,
)
from app.daily_store import load_daily_folders, load_daily_tasks, save_daily_folders, save_daily_tasks
from app.md_store import parse_markdown, sync_viec_data_js

DEFAULT_GIST_ID = ""
DEFAULT_PWA_URL = "https://tickneo.cuongthethoi.com/app.html"
_DPAPI_PREFIX = "dpapi:"
_KEYCHAIN_PREFIX = "keychain:"
_KEYCHAIN_SERVICE = "com.neoc.tickneo"
_E2E_PREFIX = "TICKNEO_E2E_V1:"
_E2E_PBKDF2_ITERS = 120000

_SYNC_LOCK = threading.Lock()
_LAST_ERROR = ""
_LAST_SYNC_TEXT = "Chưa đồng bộ"
_BG_STARTED = False


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _protect_secret(plain: str, account: str = "cloud_token") -> str:
    """Mã hóa chuỗi bí mật bằng Windows DPAPI hoặc macOS Keychain."""
    if not plain:
        return ""
    if plain.startswith(_DPAPI_PREFIX) or plain.startswith(_KEYCHAIN_PREFIX):
        return plain
    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["security", "add-generic-password", "-U", "-a", account, "-s", _KEYCHAIN_SERVICE, "-w", plain],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                return f"{_KEYCHAIN_PREFIX}{account}"
        except Exception:
            pass
        return plain
    if sys.platform != "win32":
        return plain
    try:
        raw = plain.encode("utf-8")
        buf = (ctypes.c_byte * len(raw)).from_buffer_copy(raw)
        blob_in = _DATA_BLOB(len(raw), buf)
        blob_out = _DATA_BLOB()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if crypt32.CryptProtectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
            try:
                enc = ctypes.string_at(blob_out.pbData, blob_out.cbData)
                return _DPAPI_PREFIX + base64.b64encode(enc).decode("ascii")
            finally:
                kernel32.LocalFree(blob_out.pbData)
    except Exception:
        pass
    return plain


def _unprotect_secret(stored: str, account: str = "cloud_token") -> str:
    """Giải mã chuỗi bí mật từ Windows DPAPI hoặc macOS Keychain (tương thích ngược bản cũ)."""
    if not stored:
        return ""
    if stored.startswith(_KEYCHAIN_PREFIX):
        if sys.platform != "darwin":
            return ""
        acc = stored[len(_KEYCHAIN_PREFIX):].strip() or account
        try:
            proc = subprocess.run(
                ["security", "find-generic-password", "-a", acc, "-s", _KEYCHAIN_SERVICE, "-w"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                return proc.stdout.strip()
        except Exception:
            pass
        return ""
    if not stored.startswith(_DPAPI_PREFIX):
        return stored
    if sys.platform != "win32":
        return ""
    try:
        enc = base64.b64decode(stored[len(_DPAPI_PREFIX):].encode("ascii"))
        buf = (ctypes.c_byte * len(enc)).from_buffer_copy(enc)
        blob_in = _DATA_BLOB(len(enc), buf)
        blob_out = _DATA_BLOB()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
            try:
                return ctypes.string_at(blob_out.pbData, blob_out.cbData).decode("utf-8")
            finally:
                kernel32.LocalFree(blob_out.pbData)
    except Exception:
        pass
    return ""


def _delete_keychain_secret(account: str) -> None:
    if sys.platform != "darwin":
        return
    try:
        subprocess.run(
            ["security", "delete-generic-password", "-a", account, "-s", _KEYCHAIN_SERVICE],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        pass


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_e2e_key() -> str:
    """Đọc mật khẩu mã hóa đầu cuối E2E (bảo vệ bằng DPAPI trên Windows / Keychain trên macOS)."""
    raw = (load_settings().get("cloud_e2e_key") or "").strip()
    key = _unprotect_secret(raw, account="cloud_e2e_key").strip()
    if raw and key and sys.platform in ("win32", "darwin") and not (raw.startswith(_DPAPI_PREFIX) or raw.startswith(_KEYCHAIN_PREFIX)):
        save_settings({"cloud_e2e_key": _protect_secret(key, account="cloud_e2e_key")})
    return key


def save_e2e_key(passphrase: str) -> dict:
    """Lưu hoặc tắt mật khẩu mã hóa đầu cuối E2E (AES-256-GCM)."""
    p = (passphrase or "").strip()
    if p and len(p) < 4:
        return {"ok": False, "error": "Mật khẩu mã hóa E2E nên có ít nhất 4 ký tự."}
    if not p:
        _delete_keychain_secret("cloud_e2e_key")
    save_settings({"cloud_e2e_key": _protect_secret(p, account="cloud_e2e_key") if p else ""})
    # Đẩy lại lên Cloud ngay theo trạng thái mới nếu đã kết nối
    gist_id, token, _ = get_cloud_credentials()
    sync_res = None
    if gist_id and token:
        sync_res = sync_with_cloud(force_push=True)
    return {"ok": True, "e2eEnabled": bool(p), "sync": sync_res}


def _e2e_encrypt(plain: str, passphrase: str) -> str:
    if not passphrase:
        return plain
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    salt = os.urandom(16)
    iv = os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, _E2E_PBKDF2_ITERS, dklen=32)
    ct = AESGCM(key).encrypt(iv, plain.encode("utf-8"), None)
    env = {
        "s": base64.b64encode(salt).decode("ascii"),
        "iv": base64.b64encode(iv).decode("ascii"),
        "ct": base64.b64encode(ct).decode("ascii"),
    }
    return _E2E_PREFIX + json.dumps(env, separators=(",", ":"))


def _e2e_decrypt(content: str, passphrase: str) -> tuple[str, str | None]:
    """Giải mã nếu nội dung có prefix E2E. Trả (plain, error_or_None)."""
    if not content or not content.startswith(_E2E_PREFIX):
        return content, None
    if not passphrase:
        return "", "Dữ liệu Cloud đang mã hóa E2E — vui lòng nhập Mật khẩu mã hóa E2E trong Kết nối."
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        env = json.loads(content[len(_E2E_PREFIX):])
        salt = base64.b64decode(env["s"])
        iv = base64.b64decode(env["iv"])
        ct = base64.b64decode(env["ct"])
        key = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, _E2E_PBKDF2_ITERS, dklen=32)
        plain = AESGCM(key).decrypt(iv, ct, None).decode("utf-8")
        return plain, None
    except Exception:
        return "", "Sai Mật khẩu mã hóa E2E! Không thể giải mã dữ liệu từ Cloud."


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
    raw_token = (settings.get("cloud_token") or "").strip()
    token = _unprotect_secret(raw_token, account="cloud_token").strip()
    if raw_token and token and sys.platform in ("win32", "darwin") and not (raw_token.startswith(_DPAPI_PREFIX) or raw_token.startswith(_KEYCHAIN_PREFIX)):
        save_settings({"cloud_token": _protect_secret(token, account="cloud_token")})
    if not token:
        token = _detect_gh_token()
        if token:
            save_settings({"cloud_token": _protect_secret(token, account="cloud_token"), "cloud_gist_id": gist_id, "cloud_pwa_url": pwa_url})
    return gist_id, token, pwa_url


def save_cloud_config(gist_id: str = "", token: str = "", create_new: bool = False) -> dict:
    """Lưu Gist ID / Token cá nhân (mã hóa DPAPI trên Windows) hoặc tự tạo Secret Gist mới."""
    cur_gist, cur_token, pwa_url = get_cloud_credentials()
    final_token = token.strip() or cur_token
    final_gist = gist_id.strip() or cur_gist

    if create_new:
        if not final_token:
            return {"ok": False, "error": "Cần nhập GitHub Token (quyền gist) trước khi tạo kho mới."}
        md_path = get_md_path()
        md_text = md_path.read_text(encoding="utf-8") if md_path.exists() else "# TickNeo\n"
        payload = {
            "description": "TickNeo Private Cloud Sync",
            "public": False,
            "files": {
                "VIEC-ANH-CAN-LAM.md": {"content": md_text or "# TickNeo\n"},
                "tickneo-daily.json": {"content": json.dumps(load_daily_tasks(), ensure_ascii=False, indent=2)},
                "tickneo-folders.json": {"content": json.dumps(load_daily_folders(), ensure_ascii=False, indent=2)},
                "viec-history.json": {"content": json.dumps(load_history()[:50], ensure_ascii=False, indent=2)},
            },
        }
        req = urllib.request.Request(
            "https://api.github.com/gists",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {final_token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "TickNeo-NeoC",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                created = json.loads(resp.read().decode("utf-8"))
            final_gist = str(created.get("id") or "").strip()
        except Exception as exc:
            return {"ok": False, "error": f"Không tạo được Secret Gist mới: {exc}"}

    patch = {"cloud_gist_id": final_gist, "cloud_pwa_url": pwa_url}
    if final_token:
        patch["cloud_token"] = _protect_secret(final_token)
    save_settings(patch)
    return {"ok": True, "gistId": final_gist, "hasToken": bool(final_token)}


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
            _LAST_ERROR = "Chưa cấu hình Gist ID / GitHub Token riêng"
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

        e2e_key = get_e2e_key()
        try:
            gist = _gist_request("GET", gist_id, token)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 404):
                fresh_token = _detect_gh_token()
                if fresh_token and fresh_token != token:
                    token = fresh_token
                    save_settings({"cloud_token": _protect_secret(token)})
                    gist = _gist_request("GET", gist_id, token)
                else:
                    raise
            else:
                raise
        gist_at = gist.get("updated_at", "")
        files = gist.get("files") or {}
        remote_md_enc = (files.get("VIEC-ANH-CAN-LAM.md") or {}).get("content", "")
        remote_hist_enc = (files.get("viec-history.json") or {}).get("content", "[]")
        remote_daily_enc = (files.get("tickneo-daily.json") or {}).get("content", "[]")
        has_remote_folders = "tickneo-folders.json" in files
        remote_folders_enc = (files.get("tickneo-folders.json") or {}).get("content", local_folders)

        remote_md, err_md = _e2e_decrypt(remote_md_enc, e2e_key)
        remote_hist_raw, err_h = _e2e_decrypt(remote_hist_enc, e2e_key)
        remote_daily_raw, err_d = _e2e_decrypt(remote_daily_enc, e2e_key)
        remote_folders_raw, err_f = _e2e_decrypt(remote_folders_enc, e2e_key)
        dec_err = err_md or err_d or err_f or err_h
        if dec_err and not force_push:
            _LAST_ERROR = dec_err
            return {"ok": False, "error": dec_err, "e2eLocked": True}

        remote_hash = (
            _sha256(remote_md + "\n---DAILY---\n" + remote_daily_raw + "\n---FOLDERS---\n" + remote_folders_raw)
            if remote_md
            else ""
        )

        action = "unchanged"
        if force_push or (local_hash != last_hash and gist_at == last_gist_at) or not remote_md:
            if local_hash != remote_hash or force_push:
                hist_json = json.dumps(load_history()[:50], ensure_ascii=False, indent=2)
                updated = _gist_request(
                    "PATCH",
                    gist_id,
                    token,
                    {
                        "files": {
                            "VIEC-ANH-CAN-LAM.md": {"content": _e2e_encrypt(local_md, e2e_key)},
                            "viec-history.json": {"content": _e2e_encrypt(hist_json, e2e_key)},
                            "tickneo-daily.json": {"content": _e2e_encrypt(local_daily, e2e_key)},
                            "tickneo-folders.json": {"content": _e2e_encrypt(local_folders, e2e_key)},
                        }
                    },
                )
                gist_at = updated.get("updated_at", gist_at)
                action = "pushed"
            save_settings({"cloud_last_hash": local_hash, "cloud_last_gist_at": gist_at})
        elif gist_at != last_gist_at and remote_md and remote_hash != local_hash:
            backup_before_overwrite(md_path)
            backup_before_overwrite(DAILY_FILE)
            backup_before_overwrite(DAILY_FOLDERS_FILE)
            atomic_write_text(md_path, remote_md)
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
        if exc.code == 404:
            _LAST_ERROR = "GitHub HTTP 404 — Sai Gist ID hoặc Token thiếu quyền Gist"
        elif exc.code == 401:
            _LAST_ERROR = "GitHub HTTP 401 — Token hết hạn hoặc không hợp lệ"
        else:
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
    return {
        "enabled": bool(gist_id and token),
        "gistId": gist_id,
        "pwaUrl": pwa_url,
        "e2eEnabled": bool(get_e2e_key()),
        "lastSync": _LAST_SYNC_TEXT,
        "error": _LAST_ERROR,
    }


def get_cloud_qr() -> dict:
    """Chi tao inviteUrl & QR khi nguoi dung chu dong yeu cau (tranh lo token qua GET /status)."""
    gist_id, token, pwa_url = get_cloud_credentials()
    if not (gist_id and token and pwa_url):
        return {"ok": False, "error": "Chưa cấu hình Gist ID hoặc GitHub Token."}
    invite_url = f"{pwa_url}#gist={gist_id}&token={token}"
    return {
        "ok": True,
        "inviteUrl": invite_url,
        "qrDataUrl": _make_qr_data_url(invite_url),
        "ttlSeconds": 60,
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
