"""Covers the traceability-auditor's deterministic first pass."""
from qframework import TRACEABILITY_CSV_COLUMNS
import check_coverage


def _row(**overrides):
    row = {c: "" for c in TRACEABILITY_CSV_COLUMNS}
    row.update(overrides)
    return row


def test_uncovered_req_detected():
    trace = [_row(req_id="REQ-001", des_id="")]
    assert check_coverage.check_req_coverage(trace) == ["REQ-001"]


def test_covered_req_not_flagged():
    trace = [_row(req_id="REQ-001", des_id="DES-001")]
    assert check_coverage.check_req_coverage(trace) == []


def test_orphan_des_detected():
    trace = [_row(des_id="DES-002", req_id="")]
    assert check_coverage.check_des_orphans(trace) == ["DES-002"]


def test_orphan_mentions_detected():
    trace = [_row(req_id="REQ-001", des_id="DES-001")]
    mentioned = {"REQ-001", "DES-001", "DES-099"}  # DES-099 mentioned in prose but never registered
    assert check_coverage.check_orphan_mentions(trace, mentioned) == ["DES-099"]


def test_no_orphan_mentions_when_fully_registered():
    trace = [_row(req_id="REQ-001", des_id="DES-001")]
    mentioned = {"REQ-001", "DES-001"}
    assert check_coverage.check_orphan_mentions(trace, mentioned) == []


def test_scan_ids_ignores_ids_inside_fenced_code_blocks(tmp_path):
    """Regression test: worked-example IDs shown inside ```csv fences (as
    in docs/ai-design-review-framework.md) must NOT be treated as real
    mentions, since they are illustrative sample data, not a citation of
    a tracked ID. Real prose citations (outside a fence) must still count.
    """
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "example.md").write_text(
        "This document cites REQ-777 in prose.\n\n"
        "```csv\n"
        "req_id,des_id\n"
        "REQ-005,DES-012\n"
        "```\n",
        encoding="utf-8",
    )

    found = check_coverage.scan_ids_in_docs(docs_dir)

    assert "REQ-777" in found
    assert "REQ-005" not in found
    assert "DES-012" not in found
