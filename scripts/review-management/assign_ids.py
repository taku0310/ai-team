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

With --traceability, every finding's related_req_id / related_des_id
(several ids separated by ";") is also written into
traceability/<project>.csv as normalized rows (req_id,des_id,rev_id,test_id;
one relation per row). Rows that already exist are not added again, so
re-running is safe and also back-fills findings added earlier.

Usage:
    python3 scripts/review-management/assign_ids.py \
        --draft /tmp/new_findings.csv \
        --target reviews/example/system-architecture.review.csv \
        --traceability traceability/example.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import (  # noqa: E402
    REVIEW_CSV_COLUMNS,
    TRACEABILITY_CSV_COLUMNS,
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


def _ids(value: str) -> list[str]:
    return [v.strip() for v in value.split(";") if v.strip()]


def link_reviews(trace_rows: list[dict[str, str]], review_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """trace_rows plus one row per (REQ, DES, REV) relation the findings name
    that is not already there. A finding that names only a DES takes that DES's
    REQs from trace_rows. A finding that names nothing adds nothing."""
    out = list(trace_rows)
    seen = {tuple(r[c] for c in TRACEABILITY_CSV_COLUMNS) for r in out}
    for review in review_rows:
        reqs, deses = _ids(review["related_req_id"]), _ids(review["related_des_id"])
        if reqs and deses:
            pairs = [(q, d) for q in reqs for d in deses]
        elif reqs:
            pairs = [(q, "") for q in reqs]
        else:
            pairs = []
            for d in deses:
                owners = sorted({r["req_id"] for r in trace_rows if r["des_id"] == d and r["req_id"]})
                pairs += [(q, d) for q in owners] or [("", d)]
        for q, d in pairs:
            key = (q, d, review["review_id"], "")
            if key not in seen:
                seen.add(key)
                out.append(dict(zip(TRACEABILITY_CSV_COLUMNS, key)))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--traceability", type=Path, default=None,
                        help="traceability/<project>.csv to receive the findings' REQ/DES links")
    args = parser.parse_args()

    try:
        existing = read_csv_strict(args.target, REVIEW_CSV_COLUMNS)
        draft = read_csv_strict(args.draft, DRAFT_COLUMNS)
        trace = read_csv_strict(args.traceability, TRACEABILITY_CSV_COLUMNS) if args.traceability else None
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1

    merged = assign(existing, draft)
    write_csv_strict(args.target, REVIEW_CSV_COLUMNS, merged)
    print(f"Appended {len(draft)} new finding(s) to {args.target} (total {len(merged)} rows)")
    if trace is not None:
        linked = link_reviews(trace, merged)
        write_csv_strict(args.traceability, TRACEABILITY_CSV_COLUMNS, linked)
        print(f"Linked {len(linked) - len(trace)} new relation row(s) into {args.traceability}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
