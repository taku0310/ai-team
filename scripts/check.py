#!/usr/bin/env python3
"""Single entry point for this project's checks.

    python3 scripts/check.py --quick   # QUICK only   (run by the Stop hook when Claude finishes)
    python3 scripts/check.py           # QUICK + FULL (run by CI)

After copying this base into a new project, add your own commands below:
  QUICK: fast things only (lint, fast unit tests). Keep the total well under 60 seconds,
         because the Stop hook gives up after that.
  FULL:  everything else (full build, integration tests). CI runs QUICK then FULL.
Each entry is one command as an argument list, run from the repository root.
Stops at the first failing command and returns its exit code.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

QUICK: list[list[str]] = [
    [sys.executable, "tests/run_tests.py", "tests/quality-framework/unit"],
    [sys.executable, "tests/run_tests.py", "tests/hooks"],
    [sys.executable, "tests/run_tests.py", "tests/dashboard"],
    # e.g. ["npm", "run", "lint"], ["swift", "test"]
]

FULL: list[list[str]] = [
    # e.g. ["npm", "run", "build"], ["xcodebuild", "test", "-scheme", "App"]
]


def main(argv: list[str]) -> int:
    commands = QUICK if "--quick" in argv else QUICK + FULL
    env = {**os.environ, "AI_BASE_IN_CHECK": "1"}
    for cmd in commands:
        print(f"$ {' '.join(cmd)}", flush=True)
        result = subprocess.run(cmd, cwd=REPO_ROOT, env=env)
        if result.returncode != 0:
            print(f"FAILED ({result.returncode}): {' '.join(cmd)}", flush=True)
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
