#!/usr/bin/env python3
"""Validate reviews/<project>/<document>.review.csv against the framework's schema.

Deterministic, non-LLM. Exit code 0 = valid, 1 = violations found.

Usage:
    python3 scripts/review-management/validate_csv.py reviews/<project>/<document>.review.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import (  # noqa: E402
    REVIEW_CSV_COLUMNS,
    VALID_COMMON_OR_SPECIFIC,
    VALID_RE_REVIEW_VERDICTS,
    VALID_REQUIRES_HUMAN,
    VALID_SEVERITIES,
    VALID_STATUSES,
    SchemaViolation,
    read_csv_strict,
)


def validate(rows: list[dict[str, str]]) -> list[str]:
    """Return a list of human-readable violation messages (empty = valid)."""
    errors: list[str] = []
    seen_ids: set[str] = set()

    for i, row in enumerate(rows, start=2):
        rid = row["review_id"]
        if not rid:
            errors.append(f"line {i}: review_id is empty")
        elif rid in seen_ids:
            errors.append(f"line {i}: duplicate review_id '{rid}'")
        else:
            seen_ids.add(rid)

        if row["severity"] not in VALID_SEVERITIES:
            errors.append(
                f"line {i} ({rid}): invalid severity '{row['severity']}', "
                f"expected one of {sorted(VALID_SEVERITIES)}"
            )

        if row["status"] not in VALID_STATUSES:
            errors.append(
                f"line {i} ({rid}): invalid status '{row['status']}', "
                f"expected one of {sorted(VALID_STATUSES)}"
            )

        if row["common_or_specific"] not in VALID_COMMON_OR_SPECIFIC:
            errors.append(
                f"line {i} ({rid}): invalid common_or_specific "
                f"'{row['common_or_specific']}'"
            )

        if row["requires_human"] not in VALID_REQUIRES_HUMAN:
            errors.append(
                f"line {i} ({rid}): invalid requires_human '{row['requires_human']}'"
            )

        if row["re_review_verdict"] not in VALID_RE_REVIEW_VERDICTS:
            errors.append(
                f"line {i} ({rid}): invalid re_review_verdict "
                f"'{row['re_review_verdict']}'"
            )

        if not row["failure_scenario"].strip():
            errors.append(
                f"line {i} ({rid}): failure_scenario is required and must not be empty"
            )

        if row["status"] == "ACCEPTED_RISK" and row["severity"] == "Critical":
            errors.append(
                f"line {i} ({rid}): a Critical item may not be ACCEPTED_RISK "
                f"without recorded human approval (see re_reviewed_by/re_review_date)"
            )
            if not row["re_reviewed_by"] or not row["re_review_date"]:
                errors.append(
                    f"line {i} ({rid}): ACCEPTED_RISK requires re_reviewed_by "
                    f"and re_review_date to be populated with a human identifier/date"
                )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()

    try:
        rows = read_csv_strict(args.csv_path, REVIEW_CSV_COLUMNS)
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
