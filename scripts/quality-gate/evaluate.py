#!/usr/bin/env python3
"""Evaluate Quality Gate CLOSE conditions for a document
(docs/ai-design-review-framework.md §7 / .claude/skills/review-management/
close-criteria-default.yaml). Deterministic, non-LLM, except condition 6
(ledger transcription) which is inherently a natural-language judgment and
is explicitly NOT evaluated here -- see --ledger-verified-by below.

Exit code 0 = PASS (COMPLETED), 1 = FAIL (still BLOCKED/OPEN work remains).

Paths are project-scoped: reviews/<project>/<document>.review.csv and
traceability/<project>.csv (docs/ai-design-review-framework.md
ARCHITECTURE.md "多重プロジェクト" follow-up).

Usage:
    python3 scripts/quality-gate/evaluate.py \
        --reviews reviews/example/system-architecture.review.csv \
        --traceability traceability/example.csv \
        --document system-architecture.md \
        [--ledger-verified-by agent_b] \
        [--document-type requirements_spec]

--document-type reads skip_close_conditions from the matching
config/document-types/*.yaml. Only SKIPPABLE_CONDITIONS may be listed there:
condition 6 (ledger) and the conditions about open items or human approval
are never skippable.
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
    read_csv_strict,
)
from simple_yaml import load_simple_yaml  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

# Condition ids from close-criteria-default.yaml that a document type may skip.
# Only traceability coverage: a requirements spec has no DES-ids yet.
SKIPPABLE_CONDITIONS = frozenset({"requirement_coverage_100"})


def skip_conditions_for(root: Path, document_type: str) -> set[str]:
    """skip_close_conditions of the config/document-types/*.yaml whose
    document_type is `document_type`. ValueError if no such type."""
    for path in sorted((root / "config" / "document-types").glob("*.yaml")):
        data = load_simple_yaml(path)
        if data.get("document_type") == document_type:
            skip = data.get("skip_close_conditions") or []
            if not isinstance(skip, list):
                raise ValueError(f"{path.name}: skip_close_conditions must be a list")
            return {str(s) for s in skip}
    raise ValueError(f"unknown document type: {document_type}")


def check_no_open_severity(rows: list[dict[str, str]], severity: str) -> list[str]:
    return [
        r["review_id"]
        for r in rows
        if r["severity"] == severity and r["status"] == "OPEN"
    ]


def check_medium_resolved(rows: list[dict[str, str]]) -> list[str]:
    return [
        r["review_id"]
        for r in rows
        if r["severity"] == "Medium" and r["status"] not in ("CLOSED", "ACCEPTED_RISK")
    ]


def check_no_dangling_fix_applied(rows: list[dict[str, str]]) -> list[str]:
    return [r["review_id"] for r in rows if r["status"] in ("FIX_APPLIED", "DISPUTED")]


def check_no_blocked_human(rows: list[dict[str, str]]) -> list[str]:
    return [
        r["review_id"]
        for r in rows
        if r["requires_human"] == "yes" and r["status"] == "BLOCKED_HUMAN"
    ]


def check_accepted_risk_has_human_approval(rows: list[dict[str, str]]) -> list[str]:
    bad = []
    for r in rows:
        if r["status"] == "ACCEPTED_RISK":
            if not r["re_reviewed_by"].startswith("human:") or not r["re_review_date"]:
                bad.append(r["review_id"])
    return bad


def check_requirement_coverage(trace_rows: list[dict[str, str]]) -> list[str]:
    """Return REQ-ids for which every row has an empty des_id."""
    by_req: dict[str, list[dict[str, str]]] = {}
    for row in trace_rows:
        if row["req_id"]:
            by_req.setdefault(row["req_id"], []).append(row)
    uncovered = [
        req for req, group in by_req.items() if all(not g["des_id"] for g in group)
    ]
    return sorted(uncovered)


def check_orphan_designs(trace_rows: list[dict[str, str]]) -> list[str]:
    """Return DES-ids for which every row has an empty req_id (design with
    no traceable requirement basis -- not necessarily wrong, but must be
    flagged for review).
    """
    by_des: dict[str, list[dict[str, str]]] = {}
    for row in trace_rows:
        if row["des_id"]:
            by_des.setdefault(row["des_id"], []).append(row)
    orphans = [
        des for des, group in by_des.items() if all(not g["req_id"] for g in group)
    ]
    return sorted(orphans)


def evaluate(
    review_rows: list[dict[str, str]],
    trace_rows: list[dict[str, str]],
    ledger_verified_by: str | None,
    skip_conditions: set[str] | frozenset[str] = frozenset(),
) -> tuple[bool, list[str]]:
    not_skippable = sorted(set(skip_conditions) - SKIPPABLE_CONDITIONS)
    if not_skippable:
        raise ValueError(
            f"these conditions cannot be skipped: {not_skippable} "
            f"(skippable: {sorted(SKIPPABLE_CONDITIONS)})"
        )
    failures: list[str] = []

    open_critical = check_no_open_severity(review_rows, "Critical")
    if open_critical:
        failures.append(f"OPEN Critical items remain: {open_critical}")

    open_high = check_no_open_severity(review_rows, "High")
    if open_high:
        failures.append(f"OPEN High items remain: {open_high}")

    unresolved_medium = check_medium_resolved(review_rows)
    if unresolved_medium:
        failures.append(
            f"Medium items not CLOSED/ACCEPTED_RISK: {unresolved_medium}"
        )

    dangling = check_no_dangling_fix_applied(review_rows)
    if dangling:
        failures.append(
            f"FIX_APPLIED/DISPUTED rows awaiting re-review: {dangling}"
        )

    bad_accepted_risk = check_accepted_risk_has_human_approval(review_rows)
    if bad_accepted_risk:
        failures.append(
            f"ACCEPTED_RISK rows missing human approval fields: {bad_accepted_risk}"
        )

    blocked = check_no_blocked_human(review_rows)
    if blocked:
        failures.append(f"BLOCKED_HUMAN rows awaiting human decision: {blocked}")

    uncovered_req = (
        [] if "requirement_coverage_100" in skip_conditions
        else check_requirement_coverage(trace_rows)
    )
    if uncovered_req:
        failures.append(f"REQ-ids with no corresponding DES-id: {uncovered_req}")

    orphan_des = check_orphan_designs(trace_rows)
    if orphan_des:
        failures.append(
            f"DES-ids with no corresponding REQ-id (review whether intentional): {orphan_des}"
        )

    if not ledger_verified_by:
        failures.append(
            "ledger transcription (condition 6) not verified: this cannot be "
            "checked deterministically; pass --ledger-verified-by agent_b "
            "after Agent B has confirmed ledger.csv OPEN_ISSUE entries are "
            "transcribed into the document body"
        )

    return (len(failures) == 0, failures)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--traceability", type=Path, required=True)
    parser.add_argument("--document", required=True)
    parser.add_argument(
        "--ledger-verified-by",
        default=None,
        help="Set to e.g. 'agent_b' once Agent B has confirmed ledger<->body "
        "transcription for this version. Not inferred automatically.",
    )
    parser.add_argument(
        "--document-type",
        default=None,
        help="document_type of the document (e.g. requirements_spec); its "
        "skip_close_conditions are not evaluated.",
    )
    args = parser.parse_args()

    try:
        review_rows = read_csv_strict(args.reviews, REVIEW_CSV_COLUMNS)
        trace_rows = read_csv_strict(args.traceability, TRACEABILITY_CSV_COLUMNS)
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1

    skip: set[str] = set()
    if args.document_type:
        try:
            skip = skip_conditions_for(REPO_ROOT, args.document_type)
            if skip - SKIPPABLE_CONDITIONS:
                raise ValueError(f"not skippable: {sorted(skip - SKIPPABLE_CONDITIONS)}")
        except ValueError as e:
            print(f"CONFIG ERROR: {e}", file=sys.stderr)
            return 1

    # One review CSV holds one document. A row whose `document` differs from
    # --document (e.g. "req" vs "req.md") would otherwise be dropped silently
    # and its open findings never judged, so it fails the gate instead.
    mismatched = sorted({r["document"] for r in review_rows} - {args.document})
    doc_rows = [r for r in review_rows if r["document"] == args.document]
    passed, failures = evaluate(doc_rows, trace_rows, args.ledger_verified_by, skip)
    if mismatched:
        passed = False
        failures.insert(0, f"document column is not {args.document!r} in some rows: {mismatched}")

    skipped = [f"  (not evaluated for {args.document_type}: {cid})" for cid in sorted(skip)]
    if passed:
        print(f"QUALITY GATE: PASS ({args.document} -> COMPLETED)")
        for line in skipped:
            print(line)
        return 0

    print(f"QUALITY GATE: FAIL ({args.document} remains BLOCKED/OPEN)")
    for line in skipped:
        print(line)
    for f in failures:
        print(f"  - {f}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
