#!/usr/bin/env python3
"""PreToolUse(Write|Bash) hook: in a copied project, blocks writing a plan (docs/superpowers/plans/*.md)
until README の「3. 決まったら、その場で書く」 is done (scripts/setup/setup_status.py decides).

- Write: any Write to a plan is judged.
- Bash: a command that writes a whole plan (`>`, `tee`, `cp`, `mv`) or creates a new one (`>>`, `tee -a`, `touch`)
  is judged. Reading a plan, or appending to / editing one that exists (like Edit), is not. As in guard_bash.py,
  `bash -c`, `$(...)`, `eval` and scripts are not looked into: this reminds, it does not sandbox.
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
# APFS (macOS) and NTFS (Windows) are case-insensitive by default: docs/Superpowers/Plans is the same folder.
CASE_INSENSITIVE = sys.platform in ("darwin", "win32")


def _root() -> Path:
    override = os.environ.get("AI_BASE_REPO_ROOT")
    return Path(override) if override else Path(__file__).resolve().parents[2]


def is_plan_path(root: Path, file_path: str) -> bool:
    """True for a .md (any case) under <root>/docs/superpowers/plans/. Relative paths are read from root.
    Both sides go through realpath, so a project opened through a symlink (or macOS /tmp) still matches."""
    path = os.path.realpath(os.path.join(str(root), file_path))
    plans = os.path.realpath(os.path.join(str(root), PLANS_DIR))
    if CASE_INSENSITIVE:
        path, plans = path.lower(), plans.lower()
    return path.lower().endswith(".md") and path.startswith(plans + os.sep)


def _is_plans_dir(root: Path, path: str) -> bool:
    a = os.path.realpath(os.path.join(str(root), path))
    b = os.path.realpath(os.path.join(str(root), PLANS_DIR))
    return a.lower() == b.lower() if CASE_INSENSITIVE else a == b


def _bash_plan_writes(root: Path, command: str, cwd: str) -> bool:
    """True when the command writes a whole plan, or creates a plan that does not exist yet."""
    from guard_bash import _drop_heredoc_bodies, _split_commands, _strip_prefix, _tokens

    def resolve(word: str) -> str:
        return os.path.join(cwd, os.path.expanduser(word))

    def hits(word: str, *, create_only: bool) -> bool:
        path = resolve(word)
        if not is_plan_path(root, path):
            return False
        return not (create_only and os.path.exists(path))

    for words in _split_commands(_drop_heredoc_bodies(_tokens(command))):
        rest: list[str] = []
        i = 0
        while i < len(words):  # redirections, wherever they sit in the command
            w = words[i]
            if w in (">", ">|", ">>", "&>", "&>>") and i + 1 < len(words):
                if hits(words[i + 1], create_only=w.endswith(">>")):
                    return True
                i += 2
                continue
            rest.append(w)
            i += 1
        rest = _strip_prefix(rest)
        if not rest:
            continue
        verb, args = os.path.basename(rest[0]), rest[1:]
        names = [a for a in args if not a.startswith("-")]
        flags = {a for a in args if a.startswith("-")}
        if verb == "cd":
            cwd = resolve(names[0]) if names else os.path.expanduser("~")
        elif verb == "tee":
            append = bool(flags & {"-a", "--append"})
            if any(hits(n, create_only=append) for n in names):
                return True
        elif verb == "touch":
            if any(hits(n, create_only=True) for n in names):
                return True
        elif verb in ("cp", "mv", "install", "ln") and len(names) >= 2:
            dest = names[-1]
            if hits(dest, create_only=False):
                return True
            if _is_plans_dir(root, resolve(dest)) and any(n.lower().endswith(".md") for n in names[:-1]):
                return True
    return False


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


def _writes_plan(data: dict, root: Path) -> bool:
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return False
    if data.get("tool_name") == "Write":
        file_path = tool_input.get("file_path")
        return isinstance(file_path, str) and is_plan_path(root, file_path)
    if data.get("tool_name") == "Bash":
        command = tool_input.get("command")
        if not isinstance(command, str) or "plans" not in command.lower():
            return False  # cheap exit: nearly every command never names the plans folder
        cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else str(root)
        return _bash_plan_writes(root, command, cwd)
    return False


def main() -> None:
    data = read_input()
    if not data:
        return
    root = _root()
    try:
        writes_plan = _writes_plan(data, root)
    except Exception as e:  # a bug in reading the command must not stop the work either
        print(f"guard_plan: コマンドの読み取りに失敗したので止めませんでした（{type(e).__name__}: {e}）", file=sys.stderr)
        return
    if not writes_plan:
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
