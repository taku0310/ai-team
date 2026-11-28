"""Covers the A-priority improvement: related_review_id is only ever a
suggestion; an actual merge requires explicit human approval and neither
agent_a nor agent_b may perform one themselves."""
from qframework import REVIEW_CSV_COLUMNS
import merge


def _row(**overrides):
    row = {c: "" for c in REVIEW_CSV_COLUMNS}
    row.update(
        {
            "review_id": "REV-001",
            "status": "OPEN",
            "related_review_id": "",
            "fix_summary": "",
            "re_reviewed_by": "",
            "re_review_date": "",
        }
    )
    row.update(overrides)
    return row


def test_agent_b_cannot_perform_a_merge():
    rows = [_row(review_id="REV-005"), _row(review_id="REV-012")]
    try:
        merge.merge(rows, "REV-005", "REV-012", "agent_b")
        assert False, "expected MergeRejected"
    except merge.MergeRejected:
        pass


def test_agent_a_cannot_perform_a_merge():
    rows = [_row(review_id="REV-005"), _row(review_id="REV-012")]
    try:
        merge.merge(rows, "REV-005", "REV-012", "agent_a")
        assert False, "expected MergeRejected"
    except merge.MergeRejected:
        pass


def test_human_can_merge_and_duplicate_is_closed_with_paper_trail():
    rows = [_row(review_id="REV-005"), _row(review_id="REV-012")]
    result = merge.merge(rows, "REV-005", "REV-012", "human:taku")

    by_id = {r["review_id"]: r for r in result}
    assert by_id["REV-012"]["status"] == "CLOSED"
    assert by_id["REV-012"]["related_review_id"] == "REV-005"
    assert "REV-005" in by_id["REV-012"]["fix_summary"]
    assert by_id["REV-012"]["re_reviewed_by"] == "human:taku"
    assert by_id["REV-012"]["re_review_date"]
    # the canonical row is untouched
    assert by_id["REV-005"]["status"] == "OPEN"


def test_cannot_merge_an_already_closed_duplicate():
    rows = [_row(review_id="REV-005"), _row(review_id="REV-012", status="CLOSED")]
    try:
        merge.merge(rows, "REV-005", "REV-012", "human:taku")
        assert False, "expected MergeRejected"
    except merge.MergeRejected:
        pass


def test_unknown_review_id_is_rejected():
    rows = [_row(review_id="REV-005")]
    try:
        merge.merge(rows, "REV-005", "REV-999", "human:taku")
        assert False, "expected MergeRejected"
    except merge.MergeRejected:
        pass
