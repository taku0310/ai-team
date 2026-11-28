#!/usr/bin/env python3
"""Stop hook: runs `scripts/check.py --quick` when Claude is about to finish.

- On failure, the tail of the output goes back to Claude (exit 2) so it fixes it.
- When Claude is already continuing because of this hook (stop_hook_active), never block again.
- On timeout, warn and let Claude stop: a slow build must not hold the session hostage.
Test overrides: AI_BASE_CHECK_CMD (command line), AI_BASE_CHECK_TIMEOUT (seconds).
"""
from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
from pathlib import Path

from hooklib import block, read_input

TIMEOUT_SECONDS = 60
TAIL_LINES = 50
REPO_ROOT = Path(__file__).resolve().parents[2]


def _command() -> list[str]:
    override = os.environ.get("AI_BASE_CHECK_CMD")
    if override:
        return shlex.split(override)
    return [sys.executable, str(REPO_ROOT / "scripts" / "check.py"), "--quick"]


def _kill_tree(proc: subprocess.Popen) -> None:
    if hasattr(os, "killpg"):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        proc.kill()
    proc.communicate()


def main() -> None:
    data = read_input()
    if data is None or data.get("stop_hook_active"):
        return
    timeout = float(os.environ.get("AI_BASE_CHECK_TIMEOUT") or TIMEOUT_SECONDS)
    # Own process group, so a timeout can stop grandchildren too (POSIX). Windows falls back to kill().
    proc = subprocess.Popen(_command(), cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        print(f"時間切れでチェックを打ち切りました（{timeout:g} 秒）。scripts/check.py の QUICK を軽くしてください。", file=sys.stderr)
        return
    if proc.returncode != 0:
        tail = "\n".join(out.splitlines()[-TAIL_LINES:])
        block(f"scripts/check.py --quick が失敗しました。直してから終えてください:\n{tail}")


if __name__ == "__main__":
    main()
