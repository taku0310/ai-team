"""Shared helpers for hook tests: puts .claude/hooks on sys.path and runs hooks as real processes."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / ".claude" / "hooks"

if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))


def run_hook(name: str, payload: dict | str, env: dict | None = None) -> subprocess.CompletedProcess:
    data = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run(
        [sys.executable, str(HOOKS_DIR / f"{name}.py")],
        input=data,
        text=True,
        capture_output=True,
        cwd=REPO_ROOT,
        env=env,
    )
