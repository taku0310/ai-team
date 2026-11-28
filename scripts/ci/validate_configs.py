#!/usr/bin/env python3
"""CI: every JSON under .claude/ and every YAML under config/ and .claude/ must load. Exit 1 on any failure."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simple_yaml import load_simple_yaml  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    root = parser.parse_args(argv).root
    errors: list[str] = []
    checked = 0
    for path in sorted((root / ".claude").rglob("*.json")):
        checked += 1
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"{path.relative_to(root)}: {e}")
    for base in (root / "config", root / ".claude"):
        for path in sorted(p for ext in ("*.yaml", "*.yml") for p in base.rglob(ext)):
            checked += 1
            try:
                load_simple_yaml(path)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{path.relative_to(root)}: {e}")
    for e in errors:
        print(f"NG  {e}")
    print(f"{checked - len(errors)}/{checked} config files OK")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
