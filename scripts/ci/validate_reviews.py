#!/usr/bin/env python3
"""CI: validate the format of every review CSV under reviews/.

Only the format is checked. Open findings do not fail CI: completion is judged
by the /quality-gate command, not by CI. No CSVs at all is a pass (skipped).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

VALIDATE = Path(__file__).resolve().parents[1] / "review-management" / "validate_csv.py"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    root = parser.parse_args(argv).root
    csvs = sorted((root / "reviews").rglob("*.csv")) if (root / "reviews").is_dir() else []
    if not csvs:
        print("レビューCSVなし、スキップ")
        return 0
    failed = 0
    for csv in csvs:
        r = subprocess.run([sys.executable, str(VALIDATE), str(csv)], capture_output=True, text=True)
        print((r.stdout + r.stderr).strip())
        failed += r.returncode != 0
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
