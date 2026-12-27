#!/usr/bin/env python3
"""List plan Steps that are still unchecked although the PR they name is already merged.

A Step that ends in a PR names it in its text (e.g. "PR #12" or "（#13・#14）").
Checking a Step off is easy to forget after the merge; this finds the ones that were forgotten.

    python3 scripts/status/check_plan_prs.py [<plan>...]   # default: docs/superpowers/plans/*.md
    # 1: some unchecked Step names a merged PR, 0: none (or gh is unavailable, which it says)

It calls `gh pr view`, so it needs the network. It is not part of scripts/check.py.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
UNCHECKED = re.compile(r"^\s*- \[ \]")
PR_NUMBER = re.compile(r"#(\d+)(?!\d)")


def unchecked_pr_steps(text: str) -> list[tuple[int, str, list[int]]]:
    steps = []
    for n, line in enumerate(text.splitlines(), start=1):
        if UNCHECKED.match(line):
            numbers = [int(m) for m in PR_NUMBER.findall(line)]
            if numbers:
                steps.append((n, line.strip(), numbers))
    return steps


def gh_pr_state(number: int) -> Optional[str]:
    """MERGED / OPEN / CLOSED, NOT_FOUND when there is no such PR, or None when gh cannot be used."""
    try:
        result = subprocess.run(
            ["gh", "pr", "view", str(number), "--json", "state"],
            capture_output=True, text=True, timeout=30, cwd=REPO_ROOT,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return "NOT_FOUND" if "Could not resolve to a PullRequest" in result.stderr else None
    try:
        return json.loads(result.stdout)["state"]
    except (ValueError, KeyError):
        return None


def main(argv: list[str], pr_state: Callable[[int], Optional[str]] = gh_pr_state) -> int:
    plans = [Path(a) for a in argv] or sorted((REPO_ROOT / "docs" / "superpowers" / "plans").glob("*.md"))
    found = []
    for plan in plans:
        for n, line, numbers in unchecked_pr_steps(plan.read_text(encoding="utf-8")):
            for number in numbers:
                state = pr_state(number)
                if state is None:
                    print(f"gh で PR #{number} の状態を調べられないので、検査を飛ばしました（gh が入っていてログイン済みか確かめてください）")
                    return 0
                if state == "NOT_FOUND":
                    print(f"{plan}:{n}: #{number} という PR はありません（PR の番号でなければ無視してかまいません）")
                elif state == "MERGED":
                    found.append(f"{plan}:{n}: PR #{number} はマージ済みですが、チェックが付いていません: {line}")
    if found:
        print("\n".join(found))
        return 1
    print("マージ済みの PR でチェック漏れの Step はありません")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
