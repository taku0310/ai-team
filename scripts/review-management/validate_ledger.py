#!/usr/bin/env python3
"""Validate docs/<document>.ledger.csv (the ASSUMPTION / OPEN_ISSUE ledger).

Rules (.claude/skills/doc-quality-common/info-classification.md, id-scheme.md):
- columns are LEDGER_CSV_COLUMNS; no comma inside a field
- ledger_id is LED-<digits> and unique
- type is ASSUMPTION or OPEN_ISSUE; status is OPEN or RESOLVED
- statement is not empty

Deterministic, non-LLM. Exit code 0 = valid, 1 = violations found.

Usage:
    python3 scripts/review-management/validate_ledger.py docs/<document>.ledger.csv
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import LEDGER_CSV_COLUMNS, SchemaViolation, read_csv_strict  # noqa: E402

VALID_TYPES = {"ASSUMPTION", "OPEN_ISSUE"}
VALID_LEDGER_STATUSES = {"OPEN", "RESOLVED"}
_ID = re.compile(r"^LED-\d+$")


def validate(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows, start=2):
        lid = row["ledger_id"]
        if not _ID.match(lid):
            errors.append(f"line {i}: ledger_id '{lid}' is not LED-<number>")
        elif lid in seen:
            errors.append(f"line {i}: duplicate ledger_id '{lid}'")
        seen.add(lid)
        if row["type"] not in VALID_TYPES:
            errors.append(f"line {i} ({lid}): invalid type '{row['type']}', expected one of {sorted(VALID_TYPES)}")
        if row["status"] not in VALID_LEDGER_STATUSES:
            errors.append(f"line {i} ({lid}): invalid status '{row['status']}', "
                          f"expected one of {sorted(VALID_LEDGER_STATUSES)}")
        if not row["statement"].strip():
            errors.append(f"line {i} ({lid}): statement is required and must not be empty")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    try:
        rows = read_csv_strict(args.csv_path, LEDGER_CSV_COLUMNS)
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1
    errors = validate(rows)
    if errors:
        print(f"{len(errors)} violation(s) found in {args.csv_path}:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"OK: {args.csv_path} ({len(rows)} rows) conforms to schema")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
