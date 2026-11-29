#!/usr/bin/env python3
"""Print the review rows a fix or a re-review works on, as CSV on stdout.

    --purpose fix        status OPEN; the columns Agent A needs to fix the document
    --purpose re-review  status FIX_APPLIED / DISPUTED; only review_id, status, section,
                         issue, failure_scenario. fix_summary is never printed, because
                         Agent B must judge the fix without Agent A's explanation.

Deterministic, non-LLM. Only rows whose document column is --document are printed.

Usage:
    python3 scripts/review-management/list_open.py \
        --reviews reviews/<project>/<document>.review.csv --document <document>.md \
        [--purpose fix|re-review]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import REVIEW_CSV_COLUMNS, SchemaViolation, read_csv_strict  # noqa: E402

PURPOSES = {
    "fix": ({"OPEN"}, ["review_id", "section", "severity", "category", "issue",
                       "failure_scenario", "recommendation", "related_req_id",
                       "related_des_id", "requires_human"]),
    "re-review": ({"FIX_APPLIED", "DISPUTED"}, ["review_id", "status", "section", "issue",
                                                "failure_scenario"]),
}


def select(rows: list[dict[str, str]], document: str, purpose: str) -> list[dict[str, str]]:
    statuses, columns = PURPOSES[purpose]
    return [{c: r[c] for c in columns} for r in rows
            if r["document"] == document and r["status"] in statuses]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--document", required=True)
    parser.add_argument("--purpose", choices=sorted(PURPOSES), default="fix")
    args = parser.parse_args()
    try:
        rows = read_csv_strict(args.reviews, REVIEW_CSV_COLUMNS)
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1
    writer = csv.DictWriter(sys.stdout, fieldnames=PURPOSES[args.purpose][1], lineterminator="\n")
    writer.writeheader()
    writer.writerows(select(rows, args.document, args.purpose))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
