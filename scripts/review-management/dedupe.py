#!/usr/bin/env python3
"""Deterministic exact-match deduplication (§5.2 step 1 of the design doc).

This is intentionally NOT semantic similarity. It matches on
(section, category, normalized issue text) exact equality only. Anything
that does not match exactly is left for Agent B to optionally annotate
with related_review_id as a non-binding candidate (§5.2 step 2) -- this
script never performs that step and never claims to.

Behavior:
  - draft row matches an existing OPEN/FIX_APPLIED/DISPUTED row of the same
    key: skipped (already tracked, do not duplicate).
  - draft row matches an existing CLOSED row of the same key: treated as a
    recurrence. That row is reopened (status -> OPEN) in the target CSV.
  - draft row matches nothing: written to --unmatched-out for assign_ids.py
    to assign a fresh review_id.

Usage:
    python3 scripts/review-management/dedupe.py \
        --draft /tmp/new_findings.csv \
        --target reviews/example/system-architecture.review.csv \
        --unmatched-out /tmp/unmatched.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import (  # noqa: E402
    REVIEW_CSV_COLUMNS,
    SchemaViolation,
    normalize_for_exact_match,
    read_csv_strict,
    write_csv_strict,
)
from assign_ids import DRAFT_COLUMNS  # noqa: E402


def match_key(row: dict[str, str]) -> tuple[str, str, str]:
    return (row["section"], row["category"], normalize_for_exact_match(row["issue"]))


def dedupe(
    existing_rows: list[dict[str, str]], draft_rows: list[dict[str, str]]
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[str]]:
    """Return (updated_existing_rows, unmatched_draft_rows, notes)."""
    index: dict[tuple[str, str, str], int] = {
        match_key(r): i for i, r in enumerate(existing_rows)
    }
    unmatched: list[dict[str, str]] = []
    notes: list[str] = []

    for draft in draft_rows:
        key = match_key(draft)
        if key in index:
            i = index[key]
            existing = existing_rows[i]
            if existing["status"] == "CLOSED":
                # The prior close's fix_summary/re_review_verdict/etc. describe
                # a fix that evidently did not hold (the same issue recurred),
                # so they must not survive the reopen -- otherwise the row
                # would read "CONFIRMED_FIXED" and "OPEN" at the same time,
                # a self-contradictory record. Carry the stale values into the
                # printed note (and thus into caller logs / git history) so
                # they are not silently lost, then clear them on the row.
                stale = {
                    k: existing[k]
                    for k in ("fix_summary", "version_fixed", "re_review_verdict",
                              "re_reviewed_by", "re_review_date")
                    if existing.get(k)
                }
                reopened = {**existing, "status": "OPEN"}
                for k in stale:
                    reopened[k] = ""
                existing_rows[i] = reopened
                notes.append(
                    f"{existing['review_id']}: recurrence detected, reopened "
                    f"(was CLOSED, section={key[0]} category={key[1]}; "
                    f"cleared stale fields from prior close: {stale})"
                )
            else:
                notes.append(
                    f"{existing['review_id']}: exact-match duplicate skipped "
                    f"(already {existing['status']})"
                )
        else:
            unmatched.append(draft)

    return existing_rows, unmatched, notes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--unmatched-out", type=Path, required=True)
    args = parser.parse_args()

    try:
        existing = read_csv_strict(args.target, REVIEW_CSV_COLUMNS)
        draft = read_csv_strict(args.draft, DRAFT_COLUMNS)
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1

    updated_existing, unmatched, notes = dedupe(existing, draft)

    write_csv_strict(args.target, REVIEW_CSV_COLUMNS, updated_existing)
    write_csv_strict(args.unmatched_out, DRAFT_COLUMNS, unmatched)

    for n in notes:
        print(n)
    print(
        f"{len(draft) - len(unmatched)} matched (recurrence/duplicate), "
        f"{len(unmatched)} unmatched -> {args.unmatched_out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
