"""assign_ids.link_reviews puts each finding's REQ/DES links into
traceability/<project>.csv as normalized rows (one relation per row), so the
rev_id column is filled by a deterministic step (found empty in the first copied project, 2026-12-06)."""
from qframework import REVIEW_CSV_COLUMNS, TRACEABILITY_CSV_COLUMNS, read_csv_strict, write_csv_strict
import assign_ids


def _trace(*rows):
    return [dict(zip(TRACEABILITY_CSV_COLUMNS, r)) for r in rows]


def _review(rid, req="", des=""):
    row = {c: "" for c in REVIEW_CSV_COLUMNS}
    row.update(review_id=rid, related_req_id=req, related_des_id=des)
    return row


def _tuples(rows):
    return [tuple(r[c] for c in TRACEABILITY_CSV_COLUMNS) for r in rows]


def test_req_links_become_one_row_each():
    trace = _trace(("REQ-001", "", "", ""), ("REQ-002", "", "", ""))
    out = assign_ids.link_reviews(trace, [_review("REV-001", req="REQ-001;REQ-002")])
    assert _tuples(out)[2:] == [("REQ-001", "", "REV-001", ""), ("REQ-002", "", "REV-001", "")]


def test_req_and_des_links_pair_up():
    trace = _trace(("REQ-001", "DES-001", "", ""))
    out = assign_ids.link_reviews(trace, [_review("REV-003", req="REQ-001", des="DES-001")])
    assert _tuples(out)[1:] == [("REQ-001", "DES-001", "REV-003", "")]


def test_des_only_link_takes_the_des_requirement():
    trace = _trace(("REQ-005", "DES-012", "", ""))
    out = assign_ids.link_reviews(trace, [_review("REV-004", des="DES-012")])
    assert _tuples(out)[1:] == [("REQ-005", "DES-012", "REV-004", "")]


def test_unlinked_finding_adds_nothing_and_rerun_is_idempotent():
    trace = _trace(("REQ-001", "", "", ""))
    reviews = [_review("REV-001"), _review("REV-002", req="REQ-001")]
    once = assign_ids.link_reviews(trace, reviews)
    assert _tuples(assign_ids.link_reviews(once, reviews)) == _tuples(once)
    assert len(once) == 2


def test_main_updates_traceability_file(tmp_path):
    target = tmp_path / "doc.review.csv"
    write_csv_strict(target, REVIEW_CSV_COLUMNS, [])
    draft = tmp_path / "draft.csv"
    row = {c: "" for c in assign_ids.DRAFT_COLUMNS}
    row.update(document="doc.md", severity="Low", issue="x", failure_scenario="y", related_req_id="REQ-001")
    write_csv_strict(draft, assign_ids.DRAFT_COLUMNS, [row])
    trace = tmp_path / "trace.csv"
    write_csv_strict(trace, TRACEABILITY_CSV_COLUMNS, _trace(("REQ-001", "", "", "")))
    import sys
    argv, sys.argv = sys.argv, ["assign_ids.py", "--draft", str(draft), "--target", str(target), "--traceability", str(trace)]
    try:
        assert assign_ids.main() == 0
    finally:
        sys.argv = argv
    assert _tuples(read_csv_strict(trace, TRACEABILITY_CSV_COLUMNS)) == [("REQ-001", "", "", ""), ("REQ-001", "", "REV-001", "")]
