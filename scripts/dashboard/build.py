#!/usr/bin/env python3
"""Writes the progress dashboard to one HTML file.

    python3 scripts/dashboard/build.py [--root DIR] [--out FILE]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from collect import collect  # noqa: E402
from render import render  # noqa: E402

REPO_ROOT = _HERE.parents[1]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="進捗ダッシュボードの HTML を生成する")
    ap.add_argument("--root", type=Path, default=REPO_ROOT, help="集計するリポジトリのルート")
    ap.add_argument("--out", type=Path, default=None, help="出力先（既定: <root>/build/dashboard.html）")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    out = args.out or root / "build" / "dashboard.html"

    now = datetime.now()
    d = collect(root, now)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(d, now.date()), encoding="utf-8")

    print(f"出力: {out}")
    for w in d.warnings:
        print(f"警告: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
