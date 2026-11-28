"""Shared schema and CSV helpers for the design-review-fix quality framework.

This module is the single source of truth for column names and allowed
enum values across review-management, quality-gate, and traceability
scripts. It performs NO LLM calls; everything here is deterministic.

CSV convention (see docs/ai-design-review-rules.md / docs/ai-design-review-framework.md §4.3):
  - Fields never contain a literal comma. No quoting/escaping is used.
  - A row whose field count does not match the header is treated as a
    schema violation (most likely an embedded comma), not silently parsed.
"""
from __future__ import annotations

import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

REVIEW_CSV_COLUMNS = [
    "review_id",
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
    "status",
    "version_fixed",
    "fix_summary",
    "re_review_verdict",
    "re_reviewed_by",
    "re_review_date",
]

TRACEABILITY_CSV_COLUMNS = ["req_id", "des_id", "rev_id", "test_id"]

LEDGER_CSV_COLUMNS = [
    "ledger_id",
    "document",
    "section",
    "type",
    "statement",
    "source_or_reason",
    "status",
]

VALID_SEVERITIES = {"Critical", "High", "Medium", "Low", "Info"}

VALID_STATUSES = {
    "OPEN",
    "FIX_APPLIED",
    "DISPUTED",
    "CLOSED",
    "ACCEPTED_RISK",
    "WONT_FIX",
    "BLOCKED_HUMAN",
}

VALID_COMMON_OR_SPECIFIC = {"common", "specific"}

VALID_REQUIRES_HUMAN = {"yes", "no"}

VALID_RE_REVIEW_VERDICTS = {
    "",
    "CONFIRMED_FIXED",
    "STILL_PRESENT",
    "PARTIALLY_FIXED",
    "NEW_ISSUE_INTRODUCED",
    "DISPUTE_ACCEPTED",
    "DISPUTE_REJECTED",
}

VALID_LEDGER_TYPES = {"ASSUMPTION", "OPEN_ISSUE"}
VALID_LEDGER_STATUSES = {"OPEN", "RESOLVED"}

# Status transitions that Agent A (the design agent) is permitted to write.
# Agent A must NEVER be able to move a row into CLOSED directly. Per docs/ai-design-review-rules.md's
# Status-transition diagram and .claude/agents/design-agent.md ("あなたが変更して
# よいのは OPEN → FIX_APPLIED または OPEN → DISPUTED のみ"), Agent A may NOT
# withdraw its own dispute (DISPUTED -> OPEN is Agent B's call, see
# REVIEWER_OR_HUMAN_ONLY_TRANSITIONS below) -- do not add it back here without
# updating both of those documents first.
AGENT_A_ALLOWED_TRANSITIONS = {
    ("OPEN", "FIX_APPLIED"),
    ("OPEN", "DISPUTED"),
}

# Status transitions that only Agent B (re-review) or a human may write.
REVIEWER_OR_HUMAN_ONLY_TRANSITIONS = {
    ("FIX_APPLIED", "CLOSED"),
    ("FIX_APPLIED", "OPEN"),
    ("DISPUTED", "CLOSED"),
    ("DISPUTED", "OPEN"),
    ("OPEN", "BLOCKED_HUMAN"),
    ("OPEN", "ACCEPTED_RISK"),
    ("BLOCKED_HUMAN", "ACCEPTED_RISK"),
    ("BLOCKED_HUMAN", "OPEN"),
}


class SchemaViolation(Exception):
    """Raised when a CSV file does not conform to the framework's rules."""


@dataclass
class CsvValidationError:
    line_number: int
    message: str


def read_csv_strict(path: Path, expected_columns: list[str]) -> list[dict[str, str]]:
    """Read a CSV file, enforcing that every row has exactly the expected
    columns (no more, no fewer) and that the header matches exactly.

    A row with too many fields almost always means a literal comma leaked
    into a field value, which this framework forbids outright.
    """
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        return []
    header = rows[0]
    if header != expected_columns:
        raise SchemaViolation(
            f"{path}: header mismatch\n  expected: {expected_columns}\n  actual:   {header}"
        )
    out = []
    for i, row in enumerate(rows[1:], start=2):
        if len(row) != len(expected_columns):
            raise SchemaViolation(
                f"{path}: line {i} has {len(row)} fields, expected {len(expected_columns)} "
                f"(a comma inside a field value is the most likely cause): {row}"
            )
        out.append(dict(zip(expected_columns, row)))
    return out


def write_csv_strict(path: Path, columns: list[str], rows: Iterable[dict[str, str]]) -> None:
    """Write rows back out, refusing any field that contains a comma."""
    rows = list(rows)
    for row in rows:
        for col in columns:
            value = row.get(col, "")
            if "," in value:
                raise SchemaViolation(
                    f"refusing to write {path}: field '{col}' contains a comma: {value!r}"
                )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([row.get(c, "") for c in columns])


_WS_PUNCT_RE = re.compile(r"[\s、。・;:.]+")


def normalize_for_exact_match(text: str) -> str:
    """Deterministic normalization used ONLY for exact-match deduplication
    (§5.2 step 1). This does NOT attempt semantic similarity; it merely
    collapses whitespace and common Japanese punctuation so that trivial
    formatting differences do not defeat an otherwise identical match.
    """
    return _WS_PUNCT_RE.sub("", text.strip())


def next_id(existing_ids: Iterable[str], prefix: str) -> str:
    """Deterministically compute the next zero-padded 3-digit ID for a
    given prefix (e.g. REV-, DES-, REQ-, TEST-, LED-). Never reuses a
    previously issued number, even if that row was later removed.
    """
    max_n = 0
    pat = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
    for existing in existing_ids:
        m = pat.match(existing)
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"{prefix}-{max_n + 1:03d}"


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)
