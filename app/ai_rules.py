"""Danh mục công cụ AI, mẫu Rule dạy AI và mẫu câu báo cáo hoàn thành cho TickNeo."""

from __future__ import annotations

AI_CATALOG: dict[str, dict] = {
    "antigravity": {
        "id": "antigravity",
        "name": "Antigravity",
        "badge": "Antigravity",
        "color": "#f5c96b",
        "rule_file": "GEMINI.md / .agents/rules/",
        "report_prefix": "Đã xong các việc sau trên TickNeo, em kiểm tra và làm tiếp bước kế tiếp nhé:",
        "rule_snippet": (
            "# Quy tắc đồng bộ TickNeo (Antigravity)\n"
            "- Khi phát sinh việc người dùng cần tự làm tay (thu âm, quay phim, duyệt, cung cấp file), "
            "hãy ghi rõ vào file danh sách việc Markdown của dự án theo định dạng checkbox `- [ ] [Ưu tiên] Tên việc — Hướng dẫn ngắn` "
            "hoặc bảng việc chuẩn của dự án.\n"
            "- Khi người dùng dán báo cáo đã xong từ TickNeo, hãy đánh dấu hoàn thành và thực hiện ngay bước tiếp theo."
        ),
    },
    "claude": {
        "id": "claude",
        "name": "Claude / Claude Code",
        "badge": "Claude",
        "color": "#d97757",
        "rule_file": "CLAUDE.md",
        "report_prefix": "I completed these tasks (tracked in TickNeo). Please verify and proceed to the next step:",
        "rule_snippet": (
            "## TickNeo Task Sync (CLAUDE.md)\n"
            "- Whenever a task requires human action (recording, review, manual approval, credentials), "
            "append it to `TODO.md` (or the project's Markdown task file) using `- [ ] [High|Medium|Low] Task title — brief note`.\n"
            "- When I report completed tasks from TickNeo, check the files and continue the next milestone."
        ),
    },
    "chatgpt": {
        "id": "chatgpt",
        "name": "ChatGPT / Codex",
        "badge": "ChatGPT",
        "color": "#10b981",
        "rule_file": "AGENTS.md / Custom Instructions",
        "report_prefix": "Mình đã hoàn thành các đầu việc sau (từ TickNeo), tiếp tục triển khai bước tiếp theo nhé:",
        "rule_snippet": (
            "## TickNeo Workflow (ChatGPT / Codex)\n"
            "- Any manual action needed from me must be listed in `TODO.md` using Markdown checklists `- [ ] Task title — short instruction`.\n"
            "- When I paste a completion report from TickNeo, acknowledge the done items and proceed immediately."
        ),
    },
    "cursor": {
        "id": "cursor",
        "name": "Cursor",
        "badge": "Cursor",
        "color": "#38bdf8",
        "rule_file": ".cursorrules / .cursor/rules/",
        "report_prefix": "Done with these tasks (from TickNeo). Please inspect and continue the implementation:",
        "rule_snippet": (
            "# TickNeo Task Sync (.cursorrules)\n"
            "- Track human-in-the-loop tasks in `TODO.md` with standard Markdown checkboxes `- [ ] [Priority] Task — details`.\n"
            "- When the user reports completed items from TickNeo, update context and move to the next step."
        ),
    },
    "other": {
        "id": "other",
        "name": "AI khác",
        "badge": "AI",
        "color": "#a855f7",
        "rule_file": "System Prompt / TODO.md",
        "report_prefix": "Đã hoàn thành các việc sau (từ TickNeo), mời tiếp tục bước kế tiếp:",
        "rule_snippet": (
            "# Quy tắc TickNeo\n"
            "- Ghi mọi việc cần người dùng thao tác thủ công vào file Markdown dự án dạng `- [ ] Tên việc — ghi chú`."
        ),
    },
}


def get_ai_catalog() -> list[dict]:
    return list(AI_CATALOG.values())


def get_ai_meta(ai_id: str) -> dict:
    return AI_CATALOG.get((ai_id or "antigravity").lower(), AI_CATALOG["antigravity"])
