#!/usr/bin/env python3
"""Enforce and apply Status transitions for a single review_id.

This is the mechanical enforcement of the framework's most important rule:

    Agent A can never set status to CLOSED.

Agent A may only write OPEN -> FIX_APPLIED or OPEN -> DISPUTED. Every other
transition (including DISPUTED -> OPEN, which is Agent B's call, not a
dispute withdrawal Agent A can make itself) requires actor "agent_b",
"system", or "human:<identifier>", and must additionally appear in
qframework.REVIEWER_OR_HUMAN_ONLY_TRANSITIONS -- that actor class is not
granted an unconditional pass. ACCEPTED_RISK always requires a human actor,
regardless of severity (docs/ai-design-review-framework.md §7.1/§7.2).

Usage:
    python3 scripts/review-management/transition.py \
        --target reviews/example/system-architecture.review.csv \
        --review-id REV-003 \
        --actor agent_a \
        --new-status FIX_APPLIED \
        --fix-summary "..." \
        --version-fixed <git-sha>
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qframework import (  # noqa: E402
    AGENT_A_ALLOWED_TRANSITIONS,
    REVIEW_CSV_COLUMNS,
    REVIEWER_OR_HUMAN_ONLY_TRANSITIONS,
    SchemaViolation,
    read_csv_strict,
    write_csv_strict,
)


class TransitionRejected(Exception):
    pass


def validate_transition(old_status: str, new_status: str, actor: str, severity: str) -> None:
    """Raise TransitionRejected if the (old, new, actor) combination is not
    permitted. Returns None if permitted.
    """
    if old_status == new_status:
        raise TransitionRejected(f"no-op transition {old_status} -> {new_status}")

    if new_status == "ACCEPTED_RISK" and not actor.startswith("human:"):
        raise TransitionRejected(
            "ACCEPTED_RISK may only be set by a human actor "
            "(pass --actor human:<identifier>), regardless of severity"
        )

    if actor == "agent_a":
        if (old_status, new_status) not in AGENT_A_ALLOWED_TRANSITIONS:
            raise TransitionRejected(
                f"agent_a is not permitted to change status {old_status} -> {new_status}. "
                f"agent_a may only do: {sorted(AGENT_A_ALLOWED_TRANSITIONS)}"
            )
        return

    if actor == "agent_b" or actor.startswith("human:") or actor == "system":
        # Unlike agent_a, this branch is not restricted to a short list of
        # safe starting points, so it MUST be checked against an explicit
        # whitelist rather than permitted unconditionally -- otherwise this
        # is indistinguishable from "any actor may perform any transition",
        # which defeats the Human Gate (e.g. BLOCKED_HUMAN -> CLOSED with no
        # human ever involved). See docs/ai-design-review-framework.md §7.1/
        # §7.2 and docs/ai-design-review-rules.md's Status-transition diagram, which is what
        # REVIEWER_OR_HUMAN_ONLY_TRANSITIONS encodes.
        if (old_status, new_status) not in REVIEWER_OR_HUMAN_ONLY_TRANSITIONS:
            raise TransitionRejected(
                f"{actor} is not permitted to change status {old_status} -> {new_status}. "
                f"permitted transitions for agent_b/human/system are: "
                f"{sorted(REVIEWER_OR_HUMAN_ONLY_TRANSITIONS)}"
            )
        return

    raise TransitionRejected(f"unknown actor '{actor}'")


def apply_transition(
    rows: list[dict[str, str]],
    review_id: str,
    new_status: str,
    actor: str,
    extra_fields: dict[str, str],
) -> list[dict[str, str]]:
    found = False
    for row in rows:
        if row["review_id"] != review_id:
            continue
        found = True
        validate_transition(row["status"], new_status, actor, row["severity"])
        row["status"] = new_status
        for k, v in extra_fields.items():
            if v is not None:
                row[k] = v
        if actor != "agent_a" and "re_reviewed_by" not in extra_fields:
            row["re_reviewed_by"] = actor
        if actor != "agent_a" and "re_review_date" not in extra_fields and not row.get(
            "re_review_date"
        ):
            row["re_review_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not found:
        raise TransitionRejected(f"review_id '{review_id}' not found")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--review-id", required=True)
    parser.add_argument("--actor", required=True, help="agent_a | agent_b | system | human:<id>")
    parser.add_argument("--new-status", required=True)
    parser.add_argument("--fix-summary")
    parser.add_argument("--version-fixed")
    parser.add_argument("--re-review-verdict")
    parser.add_argument("--reason-for-accepted-risk")
    args = parser.parse_args()

    try:
        rows = read_csv_strict(args.target, REVIEW_CSV_COLUMNS)
    except SchemaViolation as e:
        print(f"SCHEMA VIOLATION: {e}", file=sys.stderr)
        return 1

    extra = {}
    if args.fix_summary is not None:
        extra["fix_summary"] = args.fix_summary
    if args.version_fixed is not None:
        extra["version_fixed"] = args.version_fixed
    if args.re_review_verdict is not None:
        extra["re_review_verdict"] = args.re_review_verdict
    if args.reason_for_accepted_risk is not None:
        extra["reason"] = args.reason_for_accepted_risk

    try:
        rows = apply_transition(rows, args.review_id, args.new_status, args.actor, extra)
    except TransitionRejected as e:
        print(f"TRANSITION REJECTED: {e}", file=sys.stderr)
        return 1

    write_csv_strict(args.target, REVIEW_CSV_COLUMNS, rows)
    print(f"{args.review_id}: -> {args.new_status} (actor={args.actor})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
