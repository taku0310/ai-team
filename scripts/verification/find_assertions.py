#!/usr/bin/env python3
"""List lines that contain sweeping words (だけ, 唯一, 最初 ...), for the /verify cross-document check.

Such claims ("the only flag with ...", "the first country to ...") are where documents contradict
each other. This only lists them; a verify-agent compares them with the other documents.

    python3 scripts/verification/find_assertions.py <file>...   # always exits 0
"""
from __future__ import annotations

import sys
from pathlib import Path

WORDS = ["だけ", "唯一", "最初", "初めて", "最も", "最大", "最古", "世界一"]


def find_assertions(path: Path) -> list[tuple[int, str, list[str]]]:
    hits = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        found = [w for w in WORDS if w in line]
        if found:
            hits.append((n, line.strip(), found))
    return hits


def main(argv: list[str]) -> int:
    if not argv:
        print("使い方: find_assertions.py <ファイル>...")
        return 0
    for arg in argv:
        path = Path(arg)
        try:
            hits = find_assertions(path)
        except (OSError, UnicodeDecodeError) as e:
            print(f"{path}: 読めません: {e}")
            continue
        for n, line, found in hits:
            print(f"{path}:{n}: [{','.join(found)}] {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
