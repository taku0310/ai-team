#!/usr/bin/env python3
"""Has this copied project finished README の「3. 決まったら、その場で書く」?

    python3 scripts/setup/setup_status.py

Prints each missing item on its own line and exits 1, or prints 「準備は済んでいます」 and exits 0.
A file that cannot be read (not UTF-8, or a check.py that does not parse) is reported by name, exit 2.
.claude/hooks/guard_plan.py uses missing_items() to block writing a plan until setup is done.
The four checks (and why only these four) are in docs/superpowers/specs/2026-12-28-setup-gate-design.md.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

CLAUDE_PLACEHOLDER = "（何を作るか、誰のためか）"
CLAUDE_FIELDS = ("言語 / フレームワーク", "ビルド", "テスト", "lint")
CHECK_SLOTS = ("QUICK", "FULL")
BASE_PROJECT = "ai-team 個人開発ベース"
BASE_README_PHRASE = "個人開発用のベースリポジトリ"
README_HEAD_LINES = 10


class UnreadableFile(Exception):
    """One of the judged files exists but cannot be read or parsed. The message names the file."""


def _read(path: Path) -> str | None:
    """The file's text, or None when it does not exist. Undecodable text raises (callers decide)."""
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def _claude_items(text: str) -> list[str]:
    items = []
    if CLAUDE_PLACEHOLDER in text:
        items.append(f"CLAUDE.md: プロジェクト概要の「{CLAUDE_PLACEHOLDER}」が残っている")
    for field in CLAUDE_FIELDS:
        m = re.search(rf"^- {re.escape(field)}:(.*)$", text, re.MULTILINE)
        if m is None or not m.group(1).strip():
            items.append(f"CLAUDE.md: 「{field}:」が空")
    return items


def _is_empty_literal(value: ast.expr | None) -> bool:
    return value is None or (isinstance(value, (ast.List, ast.Tuple)) and not value.elts)


def _filled_slots(text: str) -> set[str]:
    """Names in CHECK_SLOTS whose top-level assignments, read in order, leave them filled.
    `=` and `: ... =` set the state (an empty list/tuple literal empties it); `+=` of anything else fills it;
    a bare annotation changes nothing. check.py is parsed, never run, so a name or a call counts as filled:
    check.py itself judges it at run time."""
    filled: set[str] = set()
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign):
            targets, value, augmented = node.targets, node.value, False
        elif isinstance(node, ast.AnnAssign):
            if node.value is None:
                continue
            targets, value, augmented = [node.target], node.value, False
        elif isinstance(node, ast.AugAssign):
            targets, value, augmented = [node.target], node.value, True
        else:
            continue
        for target in targets:
            if not (isinstance(target, ast.Name) and target.id in CHECK_SLOTS):
                continue
            if not _is_empty_literal(value):
                filled.add(target.id)
            elif not augmented:
                filled.discard(target.id)
    return filled


def _check_items(text: str) -> list[str]:
    filled = _filled_slots(text)
    return [f"scripts/check.py: {slot} が空" for slot in CHECK_SLOTS if slot not in filled]


def _yaml_scalar(raw: str) -> str:
    """A plain or quoted YAML scalar as text: a '#' comment outside quotes and the surrounding quotes removed."""
    raw = raw.strip()
    if raw[:1] in ("'", '"'):
        end = raw.find(raw[0], 1)
        if end != -1:
            return raw[1:end].strip()
    return re.split(r"\s#", " " + raw, maxsplit=1)[0].strip()


def _status_items(text: str) -> list[str]:
    m = re.search(r"^project:(.*)$", text, re.MULTILINE)
    value = _yaml_scalar(m.group(1)) if m else ""
    return [] if value and value != BASE_PROJECT else ["docs/status/status.yaml: project がベースのまま"]


def _readme_items(text: str) -> list[str]:
    head = "\n".join(text.splitlines()[:README_HEAD_LINES])
    return ["README.md: 冒頭がベースの説明のまま"] if BASE_README_PHRASE in head else []


CHECKS = (
    ("CLAUDE.md", _claude_items),
    ("scripts/check.py", _check_items),
    ("docs/status/status.yaml", _status_items),
    ("README.md", _readme_items),
)


def missing_items(root: Path) -> list[str]:
    """What is still missing, in the order of CHECKS. Empty when setup is done."""
    items: list[str] = []
    for rel, check in CHECKS:
        try:
            text = _read(root / rel)
            items.extend([f"{rel} がない"] if text is None else check(text))
        except (UnicodeDecodeError, SyntaxError, ValueError, OSError) as e:
            raise UnreadableFile(f"{rel} が読めない（{type(e).__name__}: {e}）") from e
    return items


def main(argv: list[str], root: Path | None = None) -> int:
    try:
        items = missing_items(root or Path(__file__).resolve().parents[2])
    except UnreadableFile as e:
        print(f"判定できませんでした: {e}")
        return 2
    for item in items:
        print(item)
    if not items:
        print("準備は済んでいます")
    return 1 if items else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
