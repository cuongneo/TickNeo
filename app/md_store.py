"""Đọc, phân tích, quét tự động thư mục và cập nhật trực tiếp các file Markdown (.md/.txt) cho TickNeo."""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

from app.config import APPDATA_DIR, atomic_write_text, get_md_path, load_history, load_settings, save_history

SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "backup",
    "release",
    "dist",
    "build",
    ".next",
    ".idea",
    ".vscode",
}

CHECKBOX_RE = re.compile(r"^(\s*[-*]\s+)\[ \]\s+(.+)$")


def _file_sig(path: Path) -> str:
    return hashlib.md5(str(path).lower().encode("utf-8")).hexdigest()[:6]


def parse_markdown(md_text: str, source_file: str = "", ai_tool: str = "antigravity", workspace_id: str = "ws_default") -> dict:
    """Phân tích cấu trúc bảng việc, khối lời thu âm VÀ checklist `- [ ]` từ file Markdown."""
    projects: list[dict] = []
    chat_map: dict[str, str] = {}
    current_project: dict | None = None
    current_voice_group: dict | None = None
    current_segment_title: str | None = None
    in_code_block = False
    code_lines: list[str] = []
    updated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    updated_match = re.search(r"\*\*Cập nhật:\*\*\s*([^\n·]+)", md_text)
    if updated_match:
        updated_at = updated_match.group(1).strip()

    file_obj = Path(source_file) if source_file else None
    fsig = _file_sig(file_obj) if file_obj else "main"
    default_proj_name = file_obj.stem if file_obj else "Danh sách việc"

    for line_idx, raw_line in enumerate(md_text.splitlines(), start=1):
        line = raw_line.rstrip()

        if in_code_block:
            if line.startswith("```"):
                if current_voice_group is not None:
                    current_voice_group["segments"].append(
                        {
                            "label": current_segment_title or "Đoạn đọc",
                            "text": "\n".join(code_lines).strip(),
                        }
                    )
                in_code_block = False
                code_lines = []
                current_segment_title = None
            else:
                code_lines.append(line)
            continue

        cm = re.match(r"^<!--\s*chat:\s*(.+?)\s*-->$", line, re.IGNORECASE)
        if cm:
            for pair in cm.group(1).split("|"):
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    if k.strip() and v.strip():
                        chat_map[k.strip()] = v.strip()
            continue

        if line.startswith("## "):
            current_project = {
                "name": line[3:].strip(),
                "chatName": "",
                "tasks": [],
                "voiceovers": [],
                "sourceFile": source_file,
                "aiTool": ai_tool,
                "workspaceId": workspace_id,
            }
            projects.append(current_project)
            current_voice_group = None
            current_segment_title = None
            continue

        if current_project is not None:
            pc = re.match(r"^>\s*\*\*Phiên chat:\*\*\s*(.+)$", line, re.IGNORECASE)
            if pc:
                current_project["chatName"] = pc.group(1).strip()
                continue

        if line.startswith("### ") and current_project is not None:
            current_voice_group = {
                "title": line[4:].strip(),
                "segments": [],
            }
            current_project["voiceovers"].append(current_voice_group)
            current_segment_title = None
            continue

        if line.startswith("#### ") and current_project is not None:
            current_segment_title = line[5:].strip()
            continue

        if line.startswith("```"):
            in_code_block = True
            code_lines = []
            continue

        # 1. Bảng Markdown chuẩn
        if line.startswith("|") and current_project is not None:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 5:
                first = cells[0]
                if not first or first in {"ID", ":---"} or set(first) <= {":", "-"}:
                    continue
                current_project["tasks"].append(
                    {
                        "id": cells[0],
                        "type": cells[1],
                        "title": cells[2],
                        "guide": cells[3],
                        "priority": cells[4],
                        "sourceFile": source_file,
                        "sourceFormat": "table",
                        "aiTool": ai_tool,
                        "workspaceId": workspace_id,
                        "lineNo": line_idx,
                    }
                )
            continue

        # 2. Checklist Markdown `- [ ] ...` (chuẩn Claude / Cursor / Obsidian / TODO.md)
        m_chk = CHECKBOX_RE.match(line)
        if m_chk:
            if current_project is None:
                current_project = {
                    "name": default_proj_name,
                    "tasks": [],
                    "voiceovers": [],
                    "sourceFile": source_file,
                    "aiTool": ai_tool,
                    "workspaceId": workspace_id,
                }
                projects.append(current_project)
            raw_content = m_chk.group(2).strip()
            priority = "Vàng"
            lower_c = raw_content.lower()
            if any(k in lower_c for k in ("[high]", "[đỏ]", "[do]", "🔴", "[urgent]", "[p0]", "[p1]")):
                priority = "Đỏ"
            elif any(k in lower_c for k in ("[low]", "[trắng]", "[trang]", "⚪", "[p3]")):
                priority = "Trắng"
            clean_c = re.sub(r"^\[(high|medium|low|đỏ|do|vàng|vang|trắng|trang|urgent|p0|p1|p2|p3)\]\s*", "", raw_content, flags=re.I)
            if " — " in clean_c:
                t_title, t_guide = clean_c.split(" — ", 1)
            elif " - " in clean_c and len(clean_c.split(" - ", 1)[0]) < 85:
                t_title, t_guide = clean_c.split(" - ", 1)
            else:
                t_title, t_guide = clean_c, f"File: {file_obj.name if file_obj else 'Markdown'} (dòng {line_idx})"

            current_project["tasks"].append(
                {
                    "id": f"CHK-{fsig}-{line_idx}",
                    "type": "AI Task",
                    "title": t_title.strip(),
                    "guide": t_guide.strip(),
                    "priority": priority,
                    "sourceFile": source_file,
                    "sourceFormat": "checklist",
                    "aiTool": ai_tool,
                    "workspaceId": workspace_id,
                    "lineNo": line_idx,
                }
            )

    # Lọc các project rỗng nếu là file phụ không có task/voiceover
    cleaned_projects = [p for p in projects if p["tasks"] or p["voiceovers"] or source_file == str(get_md_path())]
    return {
        "updatedAt": updated_at,
        "syncedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "projects": cleaned_projects,
        "chatMap": chat_map,
    }


def scan_folder_files(folder: str, max_files: int = 60) -> list[dict]:
    """Quét nhanh các file .md / .txt trong thư mục Project và đếm số việc phát hiện được."""
    root = Path(folder)
    if not root.exists() or not root.is_dir():
        return []
    found: list[dict] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        rel_depth = len(Path(dirpath).relative_to(root).parts)
        if rel_depth > 4:
            dirnames[:] = []
            continue
        for fname in filenames:
            if not fname.lower().endswith((".md", ".txt")):
                continue
            fpath = Path(dirpath) / fname
            try:
                if fpath.stat().st_size > 512_000:
                    continue
                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                parsed = parse_markdown(txt, source_file=str(fpath))
                task_count = sum(len(p["tasks"]) for p in parsed["projects"])
                found.append(
                    {
                        "path": str(fpath),
                        "name": fname,
                        "relPath": str(fpath.relative_to(root)),
                        "taskCount": task_count,
                        "mtime": fpath.stat().st_mtime,
                    }
                )
            except Exception:
                continue
            if len(found) >= max_files:
                break
        if len(found) >= max_files:
            break
    found.sort(key=lambda x: (-x["taskCount"], -x["mtime"]))
    return found


def get_active_source_files(workspace_id: str = "all") -> list[tuple[Path, dict]]:
    """Trả về danh sách (Path, workspace_dict) từ cấu hình workspaces hiện tại."""
    settings = load_settings()
    workspaces = settings.get("workspaces") or []
    result: list[tuple[Path, dict]] = []
    seen: set[str] = set()

    if not workspaces:
        md_path = get_md_path()
        if md_path.exists():
            return [(md_path, {"id": "ws_default", "name": md_path.parent.name, "ai_tool": "antigravity"})]
        return []

    for ws in workspaces:
        if workspace_id != "all" and ws.get("id") != workspace_id:
            continue
        mode = ws.get("mode", "files")
        if mode == "autoscan" and ws.get("folder"):
            for item in scan_folder_files(ws["folder"]):
                if item["taskCount"] > 0:
                    key = item["path"].lower()
                    if key not in seen:
                        seen.add(key)
                        result.append((Path(item["path"]), ws))
        else:
            for fstr in ws.get("files") or []:
                fp = Path(fstr)
                key = str(fp).lower()
                if fp.exists() and key not in seen:
                    seen.add(key)
                    result.append((fp, ws))

    # Nếu chưa có gì nhưng md_path chính tồn tại thì luôn fallback đọc md_path
    if not result and workspace_id == "all":
        md_path = get_md_path()
        if md_path.exists():
            result.append((md_path, {"id": "ws_default", "name": md_path.parent.name, "ai_tool": "antigravity"}))
    return result


def sync_viec_data_js(md_path: Path, data: dict) -> None:
    """Đồng bộ sang viec-data.js nếu bật cấu hình auto_sync_js."""
    if not load_settings().get("auto_sync_js", True):
        return
    try:
        js_path = md_path.parent / "viec-data.js"
        payload = (
            "// File tự động sinh — KHÔNG sửa tay.\n"
            f"window.VIEC_DATA = {json.dumps(data, ensure_ascii=False, indent=2)};\n"
        )
        atomic_write_text(js_path, payload)
    except Exception:
        pass


def load_tasks(workspace_id: str = "all") -> dict:
    sources = get_active_source_files(workspace_id)
    if not sources:
        return {
            "updatedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "syncedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "projects": [],
            "mdPath": str(get_md_path()),
            "sourceCount": 0,
        }

    all_projects: list[dict] = []
    all_chat_map: dict[str, str] = {}
    latest_updated = datetime.now().strftime("%d/%m/%Y %H:%M")
    primary_md = str(sources[0][0])

    for fpath, ws in sources:
        try:
            text = fpath.read_text(encoding="utf-8", errors="ignore")
            parsed = parse_markdown(
                text,
                source_file=str(fpath),
                ai_tool=ws.get("ai_tool", "antigravity"),
                workspace_id=ws.get("id", "ws_default"),
            )
            if str(fpath) == primary_md and parsed.get("updatedAt"):
                latest_updated = parsed["updatedAt"]
            if parsed.get("chatMap"):
                all_chat_map.update(parsed["chatMap"])
            for p in parsed["projects"]:
                if len(sources) > 1 and str(fpath) != str(get_md_path()):
                    p["fileLabel"] = fpath.name
                all_projects.append(p)
        except Exception:
            continue

    return {
        "updatedAt": latest_updated,
        "syncedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "chatMap": all_chat_map,
        "projects": all_projects,
        "mdPath": primary_md,
        "sourceCount": len(sources),
    }


def get_watched_fingerprint() -> dict:
    """Trả về dấu vân tay mtime + tổng số việc để File Watcher phát hiện việc mới từ AI."""
    sources = get_active_source_files("all")
    parts: list[str] = []
    total_tasks = 0
    for fpath, ws in sources:
        try:
            st = fpath.stat()
            parts.append(f"{fpath}:{st.st_mtime_ns}:{st.st_size}")
            txt = fpath.read_text(encoding="utf-8", errors="ignore")
            parsed = parse_markdown(txt, source_file=str(fpath), ai_tool=ws.get("ai_tool", "antigravity"))
            total_tasks += sum(len(p["tasks"]) for p in parsed["projects"])
        except Exception:
            continue
    sig = hashlib.md5("|".join(parts).encode("utf-8")).hexdigest() if parts else ""
    return {"exists": bool(sources), "fingerprint": sig, "taskCount": total_tasks, "fileCount": len(sources)}


def _update_timestamp_header(lines: list[str]) -> list[str]:
    today = datetime.now().strftime("%d/%m/%Y (%H:%M)")
    updated = False
    out: list[str] = []
    for line in lines:
        if not updated and line.startswith("> **Cập nhật:**"):
            parts = line.split("·", 1)
            suffix = f" ·{parts[1]}" if len(parts) > 1 else ""
            out.append(f"> **Cập nhật:** {today}{suffix}")
            updated = True
        else:
            out.append(line)
    return out


def complete_tasks(task_ids: list[str], action: str = "done") -> dict:
    """Hoàn thành/xóa việc từ cả Bảng Markdown (xóa dòng) và Checklist `- [ ]` (đổi sang `- [x]`)."""
    id_set = {tid.strip() for tid in task_ids if tid.strip()}
    if not id_set:
        return {"ok": False, "removed": [], "error": "Chưa chọn việc nào."}

    sources = get_active_source_files("all")
    removed: list[str] = []
    removed_records: list[dict] = []
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    for fpath, ws in sources:
        if not fpath.exists():
            continue
        fsig = _file_sig(fpath)
        lines = fpath.read_text(encoding="utf-8", errors="ignore").splitlines()
        new_lines: list[str] = []
        current_proj = fpath.stem
        file_changed = False

        for line_idx, line in enumerate(lines, start=1):
            if line.startswith("## "):
                current_proj = line[3:].strip()

            # 1. Bảng Markdown
            if line.startswith("|"):
                cells = [c.strip() for c in line.strip("|").split("|")]
                if len(cells) >= 5 and cells[0] in id_set:
                    removed.append(cells[0])
                    removed_records.append(
                        {
                            "uid": f"{cells[0]}_{datetime.now().timestamp()}_{len(removed)}",
                            "id": cells[0],
                            "type": cells[1],
                            "title": cells[2],
                            "guide": cells[3],
                            "priority": cells[4],
                            "project": current_proj,
                            "sourceFile": str(fpath),
                            "sourceFormat": "table",
                            "action": action,
                            "at": now_str,
                        }
                    )
                    file_changed = True
                    continue

            # 2. Checklist Markdown
            chk_id = f"CHK-{fsig}-{line_idx}"
            if chk_id in id_set:
                m_chk = CHECKBOX_RE.match(line)
                if m_chk:
                    removed.append(chk_id)
                    removed_records.append(
                        {
                            "uid": f"{chk_id}_{datetime.now().timestamp()}_{len(removed)}",
                            "id": chk_id,
                            "type": "AI Task",
                            "title": m_chk.group(2).strip(),
                            "guide": f"File: {fpath.name}",
                            "priority": "Vàng",
                            "project": current_proj,
                            "sourceFile": str(fpath),
                            "sourceFormat": "checklist",
                            "rawLine": line,
                            "action": action,
                            "at": now_str,
                        }
                    )
                    file_changed = True
                    if action == "done":
                        new_lines.append(f"{m_chk.group(1)}[x] {m_chk.group(2)}")
                    continue

            new_lines.append(line)

        if file_changed:
            new_lines = _update_timestamp_header(new_lines)
            atomic_write_text(fpath, "\n".join(new_lines) + "\n")
            if str(fpath) == str(get_md_path()):
                parsed_main = parse_markdown("\n".join(new_lines), source_file=str(fpath))
                sync_viec_data_js(fpath, parsed_main)

    if removed_records:
        history = load_history()
        save_history(removed_records + history)

    return {"ok": True, "removed": removed, "data": load_tasks("all")}


def _insert_row_into_project(text: str, project_name: str, new_row: str) -> str:
    """Chèn 1 dòng bảng vào cuối bảng của nhóm dự án tương ứng."""
    lines = text.splitlines()
    out: list[str] = []
    in_target_proj = False
    inserted = False
    seen_table = False

    for line in lines:
        if line.startswith("## "):
            if in_target_proj and not inserted:
                out.append(new_row)
                inserted = True
            in_target_proj = line[3:].strip() == project_name
            seen_table = False

        if in_target_proj and line.startswith("|"):
            seen_table = True

        if in_target_proj and seen_table and not inserted and not line.startswith("|"):
            out.append(new_row)
            inserted = True

        out.append(line)

    if in_target_proj and not inserted:
        out.append(new_row)
        inserted = True

    if not inserted:
        raise ValueError(f"Không tìm thấy nhóm dự án: {project_name}")

    out = _update_timestamp_header(out)
    return "\n".join(out) + "\n"


def restore_history_item(uid: str) -> dict:
    """Khôi phục 1 việc từ lịch sử về lại file nguồn gốc (Bảng hoặc Checklist)."""
    history = load_history()
    target = next((h for h in history if h.get("uid") == uid), None)
    if not target:
        return {"ok": False, "error": "Không tìm thấy mục lịch sử."}

    src_path = Path(target.get("sourceFile") or str(get_md_path()))
    if not src_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file nguồn: {src_path}")

    if target.get("sourceFormat") == "checklist":
        text = src_path.read_text(encoding="utf-8", errors="ignore")
        raw_line = target.get("rawLine") or f"- [ ] {target['title']}"
        checked_line = raw_line.replace("[ ]", "[x]", 1)
        if checked_line in text:
            new_text = text.replace(checked_line, raw_line, 1)
        else:
            new_text = text.rstrip() + "\n" + raw_line + "\n"
        atomic_write_text(src_path, new_text)
    else:
        text = src_path.read_text(encoding="utf-8")
        new_row = f"| {target['id']} | {target['type']} | {target['title']} | {target['guide']} | {target['priority']} |"
        new_text = _insert_row_into_project(text, target["project"], new_row)
        atomic_write_text(src_path, new_text)
        if str(src_path) == str(get_md_path()):
            sync_viec_data_js(src_path, parse_markdown(new_text, source_file=str(src_path)))

    remaining_history = [h for h in history if h.get("uid") != uid]
    save_history(remaining_history)
    return {"ok": True, "data": load_tasks("all"), "history": remaining_history}


def add_task(project_name: str, task_type: str, title: str, guide: str, priority: str) -> dict:
    """Thêm 1 việc mới vào đúng nhóm dự án trong file nguồn chính."""
    md_path = get_md_path()
    if not md_path.exists():
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(
            f"# Danh sách Việc Cần Làm — TickNeo\n\n> **Cập nhật:** {datetime.now().strftime('%d/%m/%Y (%H:%M)')}\n\n"
            f"## {project_name}\n\n| ID | Loại | Việc cần làm | Hướng dẫn / Chi tiết | Ưu tiên |\n| :--- | :--- | :--- | :--- | :--- |\n",
            encoding="utf-8",
        )

    text = md_path.read_text(encoding="utf-8")
    data = parse_markdown(text, source_file=str(md_path))

    words = [w for w in re.split(r"[^A-Za-z0-9]+", project_name) if w]
    if len(words) >= 2:
        prefix = (words[0][0] + words[1][0]).upper()
    elif words:
        prefix = words[0][:2].upper()
    else:
        prefix = "CV"

    existing_nums = []
    for p in data["projects"]:
        for t in p["tasks"]:
            m = re.match(rf"^{prefix}-(\d+)$", t["id"])
            if m:
                existing_nums.append(int(m.group(1)))
    next_num = max(existing_nums, default=0) + 1
    new_id = f"{prefix}-{next_num:02d}"

    safe_title = title.replace("|", "/").strip()
    safe_guide = guide.replace("|", "/").strip() or "-"
    new_row = f"| {new_id} | {task_type} | {safe_title} | {safe_guide} | {priority} |"
    try:
        new_text = _insert_row_into_project(text, project_name, new_row)
    except ValueError:
        new_text = (
            text.rstrip()
            + f"\n\n## {project_name}\n\n| ID | Loại | Việc cần làm | Hướng dẫn / Chi tiết | Ưu tiên |\n| :--- | :--- | :--- | :--- | :--- |\n{new_row}\n"
        )
    atomic_write_text(md_path, new_text)
    sync_viec_data_js(md_path, parse_markdown(new_text, source_file=str(md_path)))
    return {"ok": True, "id": new_id, "data": load_tasks("all")}


def update_task(task_id: str, task_type: str, title: str, guide: str, priority: str) -> dict:
    """Cập nhật nội dung 1 việc đã có trong file nguồn chính."""
    md_path = get_md_path()
    if not md_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file nguồn: {md_path}")

    lines = md_path.read_text(encoding="utf-8").splitlines()
    new_lines: list[str] = []
    found = False
    safe_title = title.replace("|", "/").strip()
    safe_guide = guide.replace("|", "/").strip() or "-"

    for line in lines:
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 5 and cells[0] == task_id:
                new_lines.append(f"| {task_id} | {task_type} | {safe_title} | {safe_guide} | {priority} |")
                found = True
                continue
        new_lines.append(line)

    if not found:
        return {"ok": False, "error": f"Không tìm thấy việc {task_id}."}

    new_lines = _update_timestamp_header(new_lines)
    new_text = "\n".join(new_lines) + "\n"
    atomic_write_text(md_path, new_text)
    sync_viec_data_js(md_path, parse_markdown(new_text, source_file=str(md_path)))
    return {"ok": True, "id": task_id, "data": load_tasks("all")}


def _strip_accents(text: str) -> str:
    """Chuẩn hóa chuỗi không dấu, chữ thường để khớp tên thư mục dự án."""
    text = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    no_marks = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", no_marks).strip().lower()


def _get_search_roots() -> list[Path]:
    """Lấy danh sách các thư mục gốc hợp lệ từ md_path và workspaces đã cấu hình."""
    candidates: list[Path] = []
    md_parent = get_md_path().parent
    candidates.append(md_parent)
    if md_parent.parent != md_parent:
        candidates.append(md_parent.parent)
    settings = load_settings()
    for ws in settings.get("workspaces") or []:
        if ws.get("folder"):
            candidates.append(Path(ws["folder"]))
        for fstr in ws.get("files") or []:
            candidates.append(Path(fstr).parent)
    seen: set[str] = set()
    roots: list[Path] = []
    for c in candidates:
        try:
            if not c.exists() or not c.is_dir():
                continue
            key = str(c.resolve()).lower()
            if key not in seen:
                seen.add(key)
                roots.append(c)
        except OSError:
            continue
    return roots


def _iter_first_level_dirs(search_roots: list[Path]) -> list[Path]:
    """Liệt kê các thư mục con cấp 1 của search_roots (bỏ qua SKIP_DIRS)."""
    seen: set[str] = set()
    dirs: list[Path] = []
    for root in search_roots:
        try:
            for sub in root.iterdir():
                if not sub.is_dir() or sub.name in SKIP_DIRS or sub.name.startswith("."):
                    continue
                key = str(sub.resolve()).lower()
                if key not in seen:
                    seen.add(key)
                    dirs.append(sub)
        except OSError:
            continue
    return dirs


def _find_project_dir(project_name: str, search_roots: list[Path]) -> Path | None:
    """Tìm thư mục dự án khớp với tên nhóm (không cứng tên riêng)."""
    if not project_name:
        return None
    clean = re.sub(r"`+", "", project_name)
    clean = re.sub(r"\s*\([^)]*\)\s*", " ", clean).strip()
    clean_norm = _strip_accents(clean)
    if len(clean_norm) < 2:
        return None
    clean_compact = re.sub(r"[^a-z0-9]+", "", clean_norm)

    best_score = 0
    best_dir: Path | None = None
    for sub in _iter_first_level_dirs(search_roots):
        sub_norm = _strip_accents(sub.name)
        sub_compact = re.sub(r"[^a-z0-9]+", "", sub_norm)
        score = 0
        if sub_norm == clean_norm:
            score = 100
        elif clean_norm in sub_norm:
            score = 90
        elif len(clean_compact) >= 4 and clean_compact in sub_compact:
            score = 85
        if score > best_score:
            best_score = score
            best_dir = sub
    return best_dir


def resolve_local_path(raw_path: str, project_name: str = "") -> Path:
    """Chuẩn hóa đường dẫn tương đối theo dự án, file nguồn và các thư mục Workspace."""
    cleaned = raw_path.strip().strip("`'\"")
    p = Path(cleaned)
    if p.is_absolute():
        return p

    norm = cleaned.replace("\\", "/").lstrip("/")
    md_parent = get_md_path().parent
    base = md_parent if md_parent.exists() else (Path.home() / "Documents")
    search_roots = _get_search_roots()
    proj_dir = _find_project_dir(project_name, search_roots)

    if norm in ("", "."):
        return proj_dir if proj_dir is not None else base

    # 1. Ưu tiên đường dẫn tồn tại trực tiếp: thư mục dự án -> search_roots -> thư mục con cấp 1
    if proj_dir is not None:
        cand = proj_dir / norm
        if cand.exists():
            return cand
    for root in search_roots:
        cand = root / norm
        if cand.exists():
            return cand
    sub_dirs = _iter_first_level_dirs(search_roots)
    for sub in sub_dirs:
        cand = sub / norm
        if cand.exists():
            return cand

    # 2. Fallback khi thư mục con cuối chưa tạo (vd: Video 25\thu-am\) nhưng thư mục cha đã tồn tại
    if proj_dir is not None:
        cand = proj_dir / norm
        if cand.parent.exists():
            return cand
    for root in search_roots:
        cand = root / norm
        if cand.parent.exists():
            return cand
    for sub in sub_dirs:
        cand = sub / norm
        if cand.parent.exists():
            return cand

    return (proj_dir / norm) if proj_dir is not None else (base / norm)


def _is_path_within_allowed_roots(target: Path) -> bool:
    """Chỉ cho phép mở đường dẫn nằm trong các thư mục Workspace/md_path/AppData đã cấu hình."""
    try:
        resolved = target.resolve()
    except OSError:
        return False
    roots: list[Path] = [APPDATA_DIR]
    md_parent = get_md_path().parent
    roots.append(md_parent)
    if md_parent.parent != md_parent:
        roots.append(md_parent.parent)
    settings = load_settings()
    for ws in settings.get("workspaces") or []:
        if ws.get("folder"):
            roots.append(Path(ws["folder"]))
        for fstr in ws.get("files") or []:
            roots.append(Path(fstr).parent)
    for root in roots:
        try:
            r_res = root.resolve()
            if resolved == r_res or r_res in resolved.parents:
                return True
        except OSError:
            continue
    return False


def open_in_explorer(raw_path: str, project_name: str = "") -> dict:
    """Mở thư mục hoặc chọn file trong Trình quản lý tệp (không tự thực thi file)."""
    target = resolve_local_path(raw_path, project_name)
    if not target.exists():
        parent = target.parent
        if parent.exists():
            target = parent
        else:
            return {"ok": False, "error": f"Không tìm thấy đường dẫn: {target}"}

    if not _is_path_within_allowed_roots(target):
        return {"ok": False, "error": "Đường dẫn nằm ngoài thư mục Workspace được cấp phép."}

    resolved = target.resolve()
    if sys.platform == "win32":
        norm_win = os.path.normpath(str(resolved))
        if resolved.is_file():
            subprocess.Popen(["explorer.exe", "/select,", norm_win])
        else:
            subprocess.Popen(["explorer.exe", norm_win])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(resolved)] if resolved.is_file() else ["open", str(resolved)])
    else:
        subprocess.Popen(["xdg-open", str(resolved if resolved.is_dir() else resolved.parent)])
    return {"ok": True, "path": str(resolved)}
