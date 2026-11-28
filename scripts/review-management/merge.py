#!/usr/bin/env python3
"""Merge two review rows that Agent B flagged as the same root cause via
related_review_id (docs/ai-design-review-framework.md §5.2 step 2).

Agent B's related_review_id is a non-binding SUGGESTION, not an automatic
merge (the framework explicitly forbids Review Management from auto-
merging on semantic grounds). This script is the human-approval gate that
actually performs a merge, and it refuses to run under any actor other
than a human identifier -- neither agent_a nor agent_b may execute a merge
themselves.

A merge does not delete the duplicate row (CSV rows are never deleted, to
preserve the audit trail). Instead the duplicate is marked CLOSED with a
fix_summary explaining it was merged, and re_reviewed_by/re_review_date
record who approved the merge and when. No new `status` enum value is
introduced -- CLOSED already means "no further action needed on this row",
and the fix_summary is where the merge is explained for anyone reading
the CSV later.

Usage:
    python3 scripts/review-management/merge.py \
        --target reviews/<project>/<document>.review.csv \
        --keep REV-005 \
        --duplicate-of REV-012 \
        --actor human:taku
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import (  # noqa: E402
    REVIEW_CSV_COLUMNS,
    SchemaViolation,
    read_csv_strict,
    write_csv_strict,
)


class MergeRejected(Exception):
    pass


def merge(
    rows: list[dict[str, str]], keep_id: str, duplicate_id: str, actor: str
) -> list[dict[str, str]]:
    if not actor.startswith("human:"):
        raise MergeRejected(
            "merging review rows requires human approval "
            "(pass --actor human:<identifier>); agent_a and agent_b may "
            "only SUGGEST a merge via related_review_id, never perform one"
        )
    if keep_id == duplicate_id:
        raise MergeRejected("--keep and --duplicate-of must be different review_id values")

    by_id = {r["review_id"]: r for r in rows}
    if keep_id not in by_id:
        raise MergeRejected(f"--keep review_id '{keep_id}' not found")
    if duplicate_id not in by_id:
        raise MergeRejected(f"--duplicate-of review_id '{duplicate_id}' not found")

    duplicate = by_id[duplicate_id]
    if duplicate["status"] == "CLOSED":
        raise MergeRejected(
            f"'{duplicate_id}' is already CLOSED; refusing to overwrite its history"
        )

    duplicate["status"] = "CLOSED"
    duplicate["related_review_id"] = keep_id
    duplicate["fix_summary"] = (
        f"merged into {keep_id} as a duplicate; approved by {actor}"
    )
    duplicate["re_reviewed_by"] = actor
    duplicate["re_review_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--keep", required=True, help="review_id to keep as the canonical one")
    parser.add_argument("--duplicate-of", required=True, help="review_id to close as a duplicate")
    parser.add_argument("--actor", required=True, help="must be human:<identifier>")
    args = parser.parse_args()

    try:
        rows = read_csv_strict(args.target, REVIEW_CSV_COLUMNS)
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1

    try:
        rows = merge(rows, args.keep, args.duplicate_of, args.actor)
    except MergeRejected as e:
        print(f"MERGE REJECTED: {e}", file=sys.stderr)
        return 1

    write_csv_strict(args.target, REVIEW_CSV_COLUMNS, rows)
    print(f"{args.duplicate_of} merged into {args.keep} (approved by {args.actor})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
