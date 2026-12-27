#!/usr/bin/env python3
"""PostToolUse(Edit|Write) hook: validates review CSVs and config YAML right after they are edited.

- reviews/**/*.csv   -> scripts/review-management/validate_csv.py
- config/**/*.yaml   -> scripts/simple_yaml.load_simple_yaml
- docs/status/status.yaml -> scripts/dashboard/collect.load_status (goals/risks ledger)
- docs/**/*.ledger.csv     -> scripts/review-management/validate_ledger.py (ASSUMPTION/OPEN_ISSUE ledger)
- docs/verification/YYYY-MM-DD-*.md (directly under it) -> scripts/verification/check_record.py --format-only (/verify record)
Violations go back to Claude (exit 2) so it fixes them immediately. Any other file is ignored.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from hooklib import block, read_input

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"


def _relative(path: Path, repo_root: Path) -> Path | None:
    try:
        return path.resolve().relative_to(repo_root.resolve())
    except ValueError:
        return None


def check_file(path: Path, repo_root: Path) -> str | None:
    rel = _relative(path, repo_root)
    if rel is None or not path.is_file() or not rel.parts:
        return None
    top = rel.parts[0]
    if top == "reviews" and path.suffix == ".csv":
        r = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "review-management" / "validate_csv.py"), str(path)],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            return f"レビューCSV {rel} が形式に違反しています。直してください:\n{(r.stderr or r.stdout).strip()}"
    elif top == "config" and path.suffix in {".yaml", ".yml"}:
        sys.path.insert(0, str(SCRIPTS_DIR))
        from simple_yaml import load_simple_yaml

        try:
            load_simple_yaml(path)
        except Exception as e:  # noqa: BLE001 - any parse failure is a violation
            return f"設定ファイル {rel} を読み込めません（simple_yaml で扱えない書き方です）。直してください: {e}"
    elif top == "docs" and path.name.endswith(".ledger.csv"):
        r = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "review-management" / "validate_ledger.py"), str(path)],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            return f"台帳 CSV {rel} が形式に違反しています。直してください:\n{(r.stderr or r.stdout).strip()}"
    elif (len(rel.parts) == 3 and rel.parts[:2] == ("docs", "verification")
          and re.match(r"^\d{4}-\d{2}-\d{2}-.+\.md$", path.name)):
        r = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "verification" / "check_record.py"), str(path), "--format-only"],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            return f"照合の記録 {rel} が形式に違反しています。直してください:\n{(r.stderr or r.stdout).strip()}"
    elif rel == Path("docs/status/status.yaml"):
        dashboard_dir = str(SCRIPTS_DIR / "dashboard")
        if dashboard_dir not in sys.path:
            sys.path.insert(0, dashboard_dir)
        from collect import load_status

        _, warnings = load_status(path)
        if warnings:
            return f"台帳 {rel} に問題があります。直してください:\n" + "\n".join(f"- {w}" for w in warnings)
    return None


def main() -> None:
    data = read_input()
    if not data:
        return
    tool_input = data.get("tool_input")
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file_path, str):
        return
    repo_root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    reason = check_file(Path(file_path), repo_root)
    if reason:
        block(reason)


if __name__ == "__main__":
    main()
