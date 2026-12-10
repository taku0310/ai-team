#!/usr/bin/env python3
"""Deterministic traceability coverage check (used by the
traceability-auditor agent as its first, mechanical pass before any
LLM-based semantic audit).

Paths are project-scoped (docs/ai-design-review-framework.md's ARCHITECTURE.md
"future work" item on multi-project separation): each project has its own
traceability/<project>.csv and reviews/<project>/*.review.csv. This lets
multiple projects share one repository without their REQ/DES/REV IDs or
review_id numbering colliding.

Checks (per project):
  1. REQ-ids in traceability/<project>.csv with no corresponding DES-id
     (grouped by req_id; covered if ANY row for that req_id has a
     non-empty des_id).
  2. DES-ids with no corresponding REQ-id.
  3. IDs (REQ-xxx / DES-xxx / TEST-xxx) that appear in docs/**/*.md but
     never appear in traceability/<project>.csv at all (orphan mentions).
     NOTE: docs/ is not currently project-scoped, so this check runs
     against the whole docs/ tree for every project; if multiple projects
     ever share one docs/ tree, an ID mentioned by one project's docs but
     tracked only in another project's traceability file would misreport
     as orphaned. This is a known limitation, not silently hidden.
  4. Duplicate or malformed review_id values within
     reviews/<project>/*.review.csv (uniqueness is per-project, not global,
     since two projects may independently number REV-001).

With --document-type, the conditions that document type lists in
skip_close_conditions are not evaluated (same rule as
scripts/quality-gate/evaluate.py). A requirements spec skips check 1,
because it has no DES-ids yet.

Usage:
    python3 scripts/traceability/check_coverage.py --project-root . --project example
    python3 scripts/traceability/check_coverage.py --project example --document-type requirements_spec
    python3 scripts/traceability/check_coverage.py --project-root .   # audits every project found
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "quality-gate"))
from qframework import (  # noqa: E402
    REVIEW_CSV_COLUMNS,
    TRACEABILITY_CSV_COLUMNS,
    SchemaViolation,
    read_csv_strict,
)
from evaluate import skip_conditions_for  # noqa: E402

ID_PATTERN = re.compile(r"\b(REQ|DES|TEST)-(\d{3})\b")

# Fenced code blocks (```...```) are where worked examples / illustrative
# CSV samples live (e.g. docs/ai-design-review-framework.md's sample
# traceability.csv rows). IDs inside a fence are example data, not a real
# citation of a tracked ID -- a genuine reference to an ID in a document's
# prose is never fenced. This is a SYNTACTIC distinction (not a per-file
# exclusion list), so it holds for any current or future meta-document
# without needing to remember to add its filename somewhere.
_FENCED_CODE_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)


def _strip_fenced_code_blocks(text: str) -> str:
    return _FENCED_CODE_BLOCK_RE.sub("", text)


def scan_ids_in_docs(docs_dir: Path) -> set[str]:
    found: set[str] = set()
    for md_file in docs_dir.rglob("*.md"):
        text = _strip_fenced_code_blocks(md_file.read_text(encoding="utf-8", errors="ignore"))
        for m in ID_PATTERN.finditer(text):
            found.add(f"{m.group(1)}-{m.group(2)}")
    return found


def check_req_coverage(trace_rows: list[dict[str, str]]) -> list[str]:
    by_req: dict[str, list[dict[str, str]]] = {}
    for row in trace_rows:
        if row["req_id"]:
            by_req.setdefault(row["req_id"], []).append(row)
    return sorted(req for req, group in by_req.items() if all(not g["des_id"] for g in group))


def check_des_orphans(trace_rows: list[dict[str, str]]) -> list[str]:
    by_des: dict[str, list[dict[str, str]]] = {}
    for row in trace_rows:
        if row["des_id"]:
            by_des.setdefault(row["des_id"], []).append(row)
    return sorted(des for des, group in by_des.items() if all(not g["req_id"] for g in group))


def check_orphan_mentions(trace_rows: list[dict[str, str]], mentioned_ids: set[str]) -> list[str]:
    known_ids: set[str] = set()
    for row in trace_rows:
        for key in ("req_id", "des_id", "test_id"):
            if row[key]:
                known_ids.add(row[key])
    return sorted(mentioned_ids - known_ids)


def check_review_id_hygiene(reviews_dir: Path) -> list[str]:
    problems: list[str] = []
    for csv_path in sorted(reviews_dir.glob("*.review.csv")):
        try:
            rows = read_csv_strict(csv_path, REVIEW_CSV_COLUMNS)
        except SchemaViolation as e:
            problems.append(f"{csv_path}: SCHEMA VIOLATION: {e}")
            continue
        seen: set[str] = set()
        for row in rows:
            rid = row["review_id"]
            if not re.fullmatch(r"REV-\d{3}", rid):
                problems.append(f"{csv_path}: malformed review_id '{rid}'")
            if rid in seen:
                problems.append(f"{csv_path}: duplicate review_id '{rid}'")
            seen.add(rid)
    return problems


def discover_projects(root: Path) -> list[str]:
    trace_dir = root / "traceability"
    if not trace_dir.exists():
        return []
    return sorted(p.stem for p in trace_dir.glob("*.csv"))


def check_project(root: Path, project: str, document_type: str | None = None) -> bool:
    """Run all checks for a single project. Returns True if OK.
    document_type: skip the conditions that type lists in skip_close_conditions."""
    skip = skip_conditions_for(root, document_type) if document_type else set()
    trace_path = root / "traceability" / f"{project}.csv"
    reviews_dir = root / "reviews" / project

    try:
        trace_rows = read_csv_strict(trace_path, TRACEABILITY_CSV_COLUMNS)
    except SchemaViolation as e:
        print(f"[{project}] SCHEMA VIOLATION: {e}", file=sys.stderr)
        return False

    mentioned = scan_ids_in_docs(root / "docs")
    uncovered_req = check_req_coverage(trace_rows)
    orphan_des = check_des_orphans(trace_rows)
    orphan_mentions = check_orphan_mentions(trace_rows, mentioned)
    review_id_problems = check_review_id_hygiene(reviews_dir) if reviews_dir.exists() else []

    ok = True
    if uncovered_req and "requirement_coverage_100" in skip:
        print(f"[{project}] REQ-ids with no corresponding DES-id: not evaluated for {document_type}")
    elif uncovered_req:
        ok = False
        print(f"[{project}] REQ-ids with no corresponding DES-id: {uncovered_req}")
    if orphan_des:
        ok = False
        print(f"[{project}] DES-ids with no corresponding REQ-id: {orphan_des}")
    if orphan_mentions:
        ok = False
        print(
            f"[{project}] IDs mentioned in docs/ but absent from "
            f"traceability/{project}.csv: {orphan_mentions}"
        )
    if review_id_problems:
        ok = False
        for p in review_id_problems:
            print(f"[{project}] {p}")

    if ok:
        print(f"[{project}] TRACEABILITY: OK (no mechanically-detectable gaps)")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path("."))
    parser.add_argument(
        "--project",
        default=None,
        help="Audit only this project (traceability/<project>.csv). "
        "Omit to audit every project found under traceability/.",
    )
    parser.add_argument(
        "--document-type",
        default=None,
        help="Skip the conditions this document type lists in skip_close_conditions "
        "(config/document-types/*.yaml), as evaluate.py does.",
    )
    args = parser.parse_args()
    root = args.project_root

    projects = [args.project] if args.project else discover_projects(root)
    if not projects:
        print("no projects found under traceability/", file=sys.stderr)
        return 1

    all_ok = True
    for project in projects:
        if not check_project(root, project, args.document_type):
            all_ok = False

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
