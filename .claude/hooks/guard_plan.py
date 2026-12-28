#!/usr/bin/env python3
"""PreToolUse(Write) hook: in a copied project, blocks writing a plan (docs/superpowers/plans/*.md)
until README の「3. 決まったら、その場で書く」 is done (scripts/setup/setup_status.py decides).

- Does nothing in the base repository itself (scripts/check.py's is_base_repo).
- Paths other than a plan, and Edit, return before any file is read or git is run.
- A bug while judging never blocks: it warns on stderr and lets the write through.
Test override: AI_BASE_REPO_ROOT (the repository to judge).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from hooklib import block, read_input

PLANS_DIR = os.path.join("docs", "superpowers", "plans")


def _root() -> Path:
    override = os.environ.get("AI_BASE_REPO_ROOT")
    return Path(override) if override else Path(__file__).resolve().parents[2]


def is_plan_path(root: Path, file_path: str) -> bool:
    """True for a .md (any case) under <root>/docs/superpowers/plans/. Relative paths are read from root.
    Both sides go through realpath, so a project opened through a symlink (or macOS /tmp) still matches."""
    path = os.path.realpath(os.path.join(str(root), file_path))
    plans = os.path.realpath(os.path.join(str(root), PLANS_DIR))
    return path.lower().endswith(".md") and path.startswith(plans + os.sep)


def _message(items: list[str]) -> str:
    lines = ["計画書を書く前に、複製後の準備を済ませてください（README の「3. 決まったら、その場で書く」）。", "足りないもの:"]
    lines += [f"- {item}" for item in items]
    lines += [
        "承認済みの設計書（docs/superpowers/specs/）を読んで書いてください。"
        "設計書にない値はユーザーに聞いてください。ダミーの値で埋めないでください。",
        "いま何が足りないかは python3 scripts/setup/setup_status.py で確かめられます。",
    ]
    return "\n".join(lines)


def _missing(root: Path) -> list[str]:
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    for folder in (scripts, scripts / "setup"):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    from check import is_base_repo
    from setup_status import missing_items
    return [] if is_base_repo(root) else missing_items(root)


def main() -> None:
    data = read_input()
    if not data or data.get("tool_name") != "Write":
        return
    tool_input = data.get("tool_input")
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    root = _root()
    if not isinstance(file_path, str) or not is_plan_path(root, file_path):
        return
    try:
        items = _missing(root)
    except Exception as e:  # a bug in judging must not stop the work (hooklib's contract)
        print(f"guard_plan: 準備の判定に失敗したので止めませんでした（{type(e).__name__}: {e}）", file=sys.stderr)
        return
    if items:
        block(_message(items))


if __name__ == "__main__":
    main()
