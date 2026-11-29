"""Shared setup for dashboard tests: puts the script directories on sys.path."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

for _d in (REPO_ROOT / "scripts", REPO_ROOT / "scripts" / "dashboard", REPO_ROOT / "scripts" / "quality-gate"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))
