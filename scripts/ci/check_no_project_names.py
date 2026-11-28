#!/usr/bin/env python3
"""CI (base repository only): make sure no project-specific names leaked into the base.

Delete this script, its test, and its CI step after copying the base into a new project.
docs/superpowers/ (the base's own design records) is not scanned.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

NAMES = ["softplc", "soft-program-app", "digital-twin", "ethernet", "opener", "検定対策盤"]
PATTERN = re.compile("|".join(re.escape(n) for n in NAMES), re.IGNORECASE)
SKIP_DIRS = {".git", ".superpowers", "__pycache__"}
SKIP_PREFIXES = (("docs", "superpowers"),)
SKIP_FILES = {("scripts", "ci", "check_no_project_names.py"), ("tests", "hooks", "test_project_names.py")}


def _skipped(rel: Path) -> bool:
    parts = rel.parts
    return (
        any(p in SKIP_DIRS for p in parts)
        or any(parts[: len(pre)] == pre for pre in SKIP_PREFIXES)
        or parts in SKIP_FILES
    )


def _files(root: Path) -> list[Path]:
    """Tracked files when root is a git work tree (so a local .venv etc. is ignored), else every file."""
    r = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True)
    top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode == 0 and top.returncode == 0 and Path(top.stdout.strip()).resolve() == root.resolve():
        return sorted(root / f for f in r.stdout.split("\0") if f)
    return sorted(root.rglob("*"))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    root = parser.parse_args(argv).root
    hits = 0
    for path in _files(root):
        rel = path.relative_to(root)
        if not path.is_file() or _skipped(rel):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for no, line in enumerate(lines, 1):
            if PATTERN.search(line):
                print(f"{rel}:{no}: {line.strip()[:120]}")
                hits += 1
    if hits:
        print(f"プロジェクト固有名が {hits} 箇所に残っています")
        return 1
    print("プロジェクト固有名なし")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
