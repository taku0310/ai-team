#!/usr/bin/env python3
"""Infinite-loop guard (docs/ai-design-review-framework.md §1.3).

Reads an append-only iteration log and decides whether the DESIGNING<->
REVIEWING cycle must move to BLOCKED instead of continuing, based on:
  - max_iterations reached
  - the same review_id being reopened >= recurrence_threshold times
  - a run of new Critical/High findings in the same section for
    >= new_critical_high_same_section_threshold consecutive iterations

The /run-cycle command is responsible for appending one row to the log
per iteration (see reviews/<project>/<document>.iteration-log.csv format below).
This script never runs Agent A/B itself; it only inspects the log.

Iteration log CSV columns (append-only, one row per notable event):
    iteration,event,review_id,section,severity

event is one of: REOPENED, NEW_CRITICAL_HIGH

Thresholds are resolved from config, not hardcoded, in this order
(highest priority first):
  1. explicit --max-iterations / --recurrence-threshold /
     --new-critical-high-threshold flags on this invocation
  2. loop_guard_overrides in config/projects/<project>.yaml, if --project
     is given and the project defines an override
  3. loop_guard_defaults in
     .claude/skills/review-management/close-criteria-default.yaml

This lets a project tune the guard (docs/ai-design-review-framework.md
§1.3 explicitly calls the shipped defaults an ASSUMPTION to be adjusted
from observed behavior) without editing this script or the shared
default file.

Usage:
    python3 scripts/quality-gate/loop_guard.py \
        --log reviews/example/system-architecture.iteration-log.csv \
        --current-iteration 3 \
        --project example
    # or, to bypass config entirely:
    python3 scripts/quality-gate/loop_guard.py \
        --log reviews/example/system-architecture.iteration-log.csv \
        --current-iteration 3 \
        --max-iterations 5 --recurrence-threshold 2 --new-critical-high-threshold 3
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simple_yaml import load_simple_yaml  # noqa: E402

LOG_COLUMNS = ["iteration", "event", "review_id", "section", "severity"]

DEFAULT_CLOSE_CRITERIA_PATH = (
    Path(__file__).resolve().parents[2]
    / ".claude"
    / "skills"
    / "review-management"
    / "close-criteria-default.yaml"
)


def resolve_thresholds(
    project: str | None,
    repo_root: Path,
    cli_overrides: dict[str, int | None],
) -> dict[str, int]:
    """Merge thresholds from close-criteria-default.yaml (base), an
    optional project's loop_guard_overrides (project-specific tuning),
    and explicit CLI flags (highest priority), in that order.
    """
    base = load_simple_yaml(DEFAULT_CLOSE_CRITERIA_PATH)["loop_guard_defaults"]
    resolved = dict(base)

    if project:
        project_path = repo_root / "config" / "projects" / f"{project}.yaml"
        project_config = load_simple_yaml(project_path)
        # max_iterations is already an established top-level field in the
        # project config schema (docs/ai-design-review-framework.md §9.4);
        # the other two thresholds are not, so they live under the optional
        # loop_guard_overrides mapping instead of inventing new top-level keys.
        if project_config.get("max_iterations") is not None:
            resolved["max_iterations"] = project_config["max_iterations"]
        overrides = project_config.get("loop_guard_overrides") or {}
        resolved.update(overrides)

    for key, value in cli_overrides.items():
        if value is not None:
            resolved[key] = value

    return resolved


def read_log(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def check_max_iterations(current_iteration: int, max_iterations: int) -> str | None:
    if current_iteration >= max_iterations:
        return (
            f"max_iterations reached ({current_iteration}/{max_iterations}); "
            f"BLOCKED regardless of remaining OPEN items"
        )
    return None


def check_recurrence(log: list[dict[str, str]], threshold: int) -> list[str]:
    counts: dict[str, int] = {}
    for row in log:
        if row["event"] == "REOPENED":
            counts[row["review_id"]] = counts.get(row["review_id"], 0) + 1
    return [
        f"{rid} reopened {n} time(s) (threshold {threshold}): Agent A appears "
        f"structurally unable to resolve this; BLOCKED"
        for rid, n in counts.items()
        if n >= threshold
    ]


def check_new_critical_high_streak(log: list[dict[str, str]], threshold: int) -> list[str]:
    events = sorted(
        (e for e in log if e["event"] == "NEW_CRITICAL_HIGH"),
        key=lambda e: int(e["iteration"]),
    )
    by_section: dict[str, list[int]] = {}
    for e in events:
        by_section.setdefault(e["section"], []).append(int(e["iteration"]))

    problems = []
    for section, iterations in by_section.items():
        iterations = sorted(set(iterations))
        run = 1
        best = 1
        for i in range(1, len(iterations)):
            if iterations[i] == iterations[i - 1] + 1:
                run += 1
                best = max(best, run)
            else:
                run = 1
        if best >= threshold:
            problems.append(
                f"section {section}: {best} consecutive iterations introduced new "
                f"Critical/High findings (threshold {threshold}); BLOCKED"
            )
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--current-iteration", type=int, required=True)
    parser.add_argument(
        "--project",
        default=None,
        help="Project name (config/projects/<project>.yaml) to resolve "
        "loop_guard_overrides from. Omit to use close-criteria-default.yaml as-is.",
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument(
        "--max-iterations", type=int, default=None, help="overrides config if set"
    )
    parser.add_argument(
        "--recurrence-threshold", type=int, default=None, help="overrides config if set"
    )
    parser.add_argument(
        "--new-critical-high-threshold",
        type=int,
        default=None,
        help="overrides config if set",
    )
    args = parser.parse_args()

    thresholds = resolve_thresholds(
        args.project,
        args.repo_root,
        {
            "max_iterations": args.max_iterations,
            "recurrence_threshold": args.recurrence_threshold,
            "new_critical_high_same_section_threshold": args.new_critical_high_threshold,
        },
    )
    print(
        f"thresholds: max_iterations={thresholds['max_iterations']} "
        f"recurrence_threshold={thresholds['recurrence_threshold']} "
        f"new_critical_high_same_section_threshold="
        f"{thresholds['new_critical_high_same_section_threshold']} "
        f"(project={args.project or 'none, using close-criteria-default.yaml'})"
    )

    log = read_log(args.log)
    reasons: list[str] = []

    max_iter_reason = check_max_iterations(
        args.current_iteration, thresholds["max_iterations"]
    )
    if max_iter_reason:
        reasons.append(max_iter_reason)

    reasons.extend(check_recurrence(log, thresholds["recurrence_threshold"]))
    reasons.extend(
        check_new_critical_high_streak(
            log, thresholds["new_critical_high_same_section_threshold"]
        )
    )

    if reasons:
        print("LOOP GUARD: BLOCKED")
        for r in reasons:
            print(f"  - {r}")
        return 1

    print("LOOP GUARD: OK (continue DESIGNING/REVIEWING cycle)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
