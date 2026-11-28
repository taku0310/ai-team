"""Covers scenario Test 6 (same issue recurs) and general ID assignment."""
from pathlib import Path

from qframework import REVIEW_CSV_COLUMNS, write_csv_strict
import assign_ids
import dedupe


def _empty_review_csv(path: Path):
    write_csv_strict(path, REVIEW_CSV_COLUMNS, [])


def _draft_row(**overrides):
    row = {
        "document": "sample.md",
        "version_detected": "abc0001",
        "section": "§6",
        "common_or_specific": "specific",
        "category": "DataFlow",
        "severity": "Critical",
        "issue": "point mapping is undefined",
        "failure_scenario": "input selection cannot resolve which byte belongs to which point",
        "reason": "no correspondence table exists",
        "recommendation": "add a point map",
        "related_req_id": "",
        "related_des_id": "",
        "related_review_id": "",
        "requires_human": "no",
    }
    row.update(overrides)
    return row


def test_assign_ids_never_reuses_numbers(tmp_path):
    target = tmp_path / "sample.review.csv"
    _empty_review_csv(target)

    existing = []
    draft = [_draft_row(), _draft_row(issue="second distinct issue")]
    merged = assign_ids.assign(existing, draft)

    ids = [r["review_id"] for r in merged]
    assert ids == ["REV-001", "REV-002"]
    assert all(r["status"] == "OPEN" for r in merged)


def test_dedupe_skips_exact_duplicate_of_open_row():
    existing = [
        {**{c: "" for c in REVIEW_CSV_COLUMNS}, "review_id": "REV-001",
         "section": "§6", "category": "DataFlow", "issue": "point mapping is undefined",
         "status": "OPEN"},
    ]
    draft = [_draft_row()]  # same section/category/issue

    updated_existing, unmatched, notes = dedupe.dedupe(existing, draft)

    assert unmatched == []
    assert updated_existing[0]["status"] == "OPEN"  # unchanged
    assert "duplicate" in notes[0]


def test_dedupe_reopens_closed_row_on_recurrence():
    """Test 6: the same issue reappears after it was CLOSED. It must be
    reopened under its ORIGINAL review_id, not double-counted as new."""
    existing = [
        {**{c: "" for c in REVIEW_CSV_COLUMNS}, "review_id": "REV-001",
         "section": "§6", "category": "DataFlow", "issue": "point mapping is undefined",
         "status": "CLOSED"},
    ]
    draft = [_draft_row()]

    updated_existing, unmatched, notes = dedupe.dedupe(existing, draft)

    assert unmatched == []
    assert updated_existing[0]["review_id"] == "REV-001"
    assert updated_existing[0]["status"] == "OPEN"
    assert "recurrence" in notes[0]


def test_dedupe_reopen_clears_stale_close_metadata():
    """A row CLOSED with fix_summary/re_review_verdict populated must not
    carry those into its reopened state -- status=OPEN together with
    re_review_verdict=CONFIRMED_FIXED is a self-contradictory record."""
    existing = [
        {**{c: "" for c in REVIEW_CSV_COLUMNS}, "review_id": "REV-001",
         "section": "§6", "category": "DataFlow", "issue": "point mapping is undefined",
         "status": "CLOSED", "fix_summary": "fixed in v3",
         "version_fixed": "abc1234", "re_review_verdict": "CONFIRMED_FIXED",
         "re_reviewed_by": "agent_b", "re_review_date": "2026-01-01"},
    ]
    draft = [_draft_row()]

    updated_existing, unmatched, notes = dedupe.dedupe(existing, draft)

    row = updated_existing[0]
    assert row["status"] == "OPEN"
    assert row["fix_summary"] == ""
    assert row["version_fixed"] == ""
    assert row["re_review_verdict"] == ""
    assert row["re_reviewed_by"] == ""
    assert row["re_review_date"] == ""
    assert "cleared stale fields" in notes[0]


def test_dedupe_normalizes_whitespace_but_not_meaning():
    """Exact matching tolerates whitespace/punctuation noise but is NOT a
    semantic matcher: a materially different issue text must not merge."""
    existing = [
        {**{c: "" for c in REVIEW_CSV_COLUMNS}, "review_id": "REV-001",
         "section": "§6", "category": "DataFlow",
         "issue": "point mapping is undefined.", "status": "OPEN"},
    ]
    same_meaning_diff_punct = [_draft_row(issue="point mapping is undefined")]
    truly_different = [_draft_row(issue="scan budget is not defined for dual mode")]

    _, unmatched1, _ = dedupe.dedupe([dict(r) for r in existing], same_meaning_diff_punct)
    _, unmatched2, _ = dedupe.dedupe([dict(r) for r in existing], truly_different)

    assert unmatched1 == []  # matched despite trailing period
    assert len(unmatched2) == 1  # genuinely different issue is NOT merged
