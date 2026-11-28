#!/usr/bin/env python3
"""Assign review_id to new findings and append them to a review CSV.

Agent B never assigns review_id itself (docs/ai-design-review-framework.md
§2.3: ID issuance is Review Management's job, kept deterministic). This
script takes a "draft" CSV of new findings (no review_id yet) and appends
them to reviews/<project>/<document>.review.csv with freshly assigned, never-reused
IDs.

Draft CSV columns (no header row differences allowed, same comma rule):
    document,version_detected,section,common_or_specific,category,severity,
    issue,failure_scenario,reason,recommendation,related_req_id,
    related_des_id,related_review_id,requires_human

Usage:
    python3 scripts/review-management/assign_ids.py \
        --draft /tmp/new_findings.csv \
        --target reviews/example/system-architecture.review.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import (  # noqa: E402
    REVIEW_CSV_COLUMNS,
    SchemaViolation,
    next_id,
    read_csv_strict,
    write_csv_strict,
)

DRAFT_COLUMNS = [
    "document",
    "version_detected",
    "section",
    "common_or_specific",
    "category",
    "severity",
    "issue",
    "failure_scenario",
    "reason",
    "recommendation",
    "related_req_id",
    "related_des_id",
    "related_review_id",
    "requires_human",
]


def assign(existing_rows: list[dict[str, str]], draft_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Return the full list of rows (existing + newly-appended) with
    fresh review_id values assigned to the draft rows, in draft order.
    """
    existing_ids = [r["review_id"] for r in existing_rows]
    new_rows = []
    for draft in draft_rows:
        rid = next_id(existing_ids + [r["review_id"] for r in new_rows], "REV")
        full = {col: "" for col in REVIEW_CSV_COLUMNS}
        full.update(draft)
        full["review_id"] = rid
        full["status"] = "OPEN"
        new_rows.append(full)
    return existing_rows + new_rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    args = parser.parse_args()

    try:
        existing = read_csv_strict(args.target, REVIEW_CSV_COLUMNS)
        draft = read_csv_strict(args.draft, DRAFT_COLUMNS)
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1

    merged = assign(existing, draft)
    write_csv_strict(args.target, REVIEW_CSV_COLUMNS, merged)
    print(f"Appended {len(draft)} new finding(s) to {args.target} (total {len(merged)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
