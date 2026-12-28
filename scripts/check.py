#!/usr/bin/env python3
"""Single entry point for this project's checks.

    python3 scripts/check.py --quick   # BASE + QUICK          (run by the Stop hook when Claude finishes)
    python3 scripts/check.py           # BASE + QUICK + FULL   (run by CI)

After copying this base into a new project, add your own commands below:
  QUICK: fast things only (lint, fast unit tests). Keep the total well under 60 seconds,
         because the Stop hook gives up after that.
  FULL:  everything else (full build, integration tests). CI runs QUICK then FULL.
Each entry is one command as an argument list, run from the repository root.
Stops at the first failing command and returns its exit code.

A copied project must not leave QUICK (and, without --quick, FULL) empty: check.py fails
until they are filled, so "all checks passed" never means "nothing was checked".
Only the base repository itself is exempt: its .ai-base file names the GitHub repository
("owner/name"), and that must match the origin remote. A copy made from the template has
another origin, so a leftover .ai-base does not exempt it.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# The base's own tests. Keep them in copied projects too: they test the hooks and scripts you inherit.
BASE: list[list[str]] = [
    [sys.executable, "tests/run_tests.py", "tests/quality-framework/unit"],
    [sys.executable, "tests/run_tests.py", "tests/hooks"],
    [sys.executable, "tests/run_tests.py", "tests/dashboard"],
    [sys.executable, "scripts/quality/check_rules.py"],
    [sys.executable, "scripts/quality/check_layers.py"],
]

QUICK: list[list[str]] = [
    # e.g. ["npm", "run", "lint"], ["swift", "test"]
]

FULL: list[list[str]] = [
    # e.g. ["npm", "run", "build"], ["xcodebuild", "test", "-scheme", "App"]
]

EMPTY_MESSAGE = (
    "scripts/check.py の {slot} が空です。このプロジェクトのコマンド（{what}）を登録してください。"
    "README の「複製後にやること」を参照。"
    "何もしないコマンド（true など）で埋めてはいけない。登録するコマンドが決まっていなければ、ユーザーに確認する。"
)
_WHAT = {"QUICK": "lint や速いテスト", "FULL": "ビルドや時間のかかるテスト"}


GIT_TIMEOUT_SECONDS = 5


def repo_slug(root: Path) -> str | None:
    """'owner/name' of the origin remote, or None (also when git does not answer in time)."""
    try:
        r = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"],
                           capture_output=True, text=True, timeout=GIT_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return None
    if r.returncode != 0:
        return None
    m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?/?$", r.stdout.strip())
    return f"{m.group(1)}/{m.group(2)}" if m else None


def is_base_repo(root: Path) -> bool:
    marker = root / ".ai-base"
    if not marker.is_file():
        return False
    slug = repo_slug(root)
    return slug is not None and slug.lower() == marker.read_text(encoding="utf-8").strip().lower()


def plan(argv: list[str], root: Path, base: list[list[str]], quick: list[list[str]],
         full: list[list[str]]) -> tuple[list[list[str]], str | None]:
    """Commands to run, or ([], message) when a copied project left a slot empty."""
    quick_only = "--quick" in argv
    if not is_base_repo(root):
        for slot, commands in (("QUICK", quick), ("FULL", full)):
            if slot == "FULL" and quick_only:
                continue
            if not commands:
                return [], EMPTY_MESSAGE.format(slot=slot, what=_WHAT[slot])
    return base + quick + ([] if quick_only else full), None


def main(argv: list[str]) -> int:
    commands, error = plan(argv, REPO_ROOT, BASE, QUICK, FULL)
    if error:
        print(error, flush=True)
        return 1
    env = {**os.environ, "AI_BASE_IN_CHECK": "1"}
    for cmd in commands:
        print(f"$ {' '.join(cmd)}", flush=True)
        # stdin is always empty: some tools (astro check) wait forever on an inherited open stdin.
        result = subprocess.run(cmd, cwd=REPO_ROOT, env=env, stdin=subprocess.DEVNULL)
        if result.returncode != 0:
            print(f"FAILED ({result.returncode}): {' '.join(cmd)}", flush=True)
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
