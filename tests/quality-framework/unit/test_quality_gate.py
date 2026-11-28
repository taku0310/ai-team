"""Covers scenario Test 2 (Critical detected -> gate fails), Test 9 (gate
passes once Critical/High are gone), and Test 10 (traceability gap)."""
from qframework import REVIEW_CSV_COLUMNS, TRACEABILITY_CSV_COLUMNS
import evaluate


def _row(**overrides):
    row = {c: "" for c in REVIEW_CSV_COLUMNS}
    row.update(
        {
            "review_id": "REV-001",
            "document": "sample.md",
            "severity": "Medium",
            "status": "CLOSED",
            "requires_human": "no",
            "re_reviewed_by": "human:taku",
            "re_review_date": "2026-09-13",
        }
    )
    row.update(overrides)
    return row


def _trace_row(**overrides):
    row = {c: "" for c in TRACEABILITY_CSV_COLUMNS}
    row.update(overrides)
    return row


def test_open_critical_fails_gate():
    rows = [_row(severity="Critical", status="OPEN")]
    passed, failures = evaluate.evaluate(rows, [], ledger_verified_by="agent_b")
    assert not passed
    assert any("Critical" in f for f in failures)


def test_open_high_fails_gate():
    rows = [_row(severity="High", status="OPEN")]
    passed, failures = evaluate.evaluate(rows, [], ledger_verified_by="agent_b")
    assert not passed
    assert any("High" in f for f in failures)


def test_gate_passes_when_everything_closed_and_covered():
    rows = [_row(severity="Critical", status="CLOSED")]
    trace = [_trace_row(req_id="REQ-001", des_id="DES-001")]
    passed, failures = evaluate.evaluate(rows, trace, ledger_verified_by="agent_b")
    assert passed, failures


def test_gate_fails_without_ledger_verification():
    """Condition 6 cannot be checked mechanically; the gate must not
    silently pass without an explicit Agent B confirmation."""
    rows = [_row(severity="Critical", status="CLOSED")]
    passed, failures = evaluate.evaluate(rows, [], ledger_verified_by=None)
    assert not passed
    assert any("ledger" in f for f in failures)


def test_traceability_gap_fails_gate():
    """Test 10: a REQ with no corresponding DES must block the gate."""
    rows = [_row(severity="Critical", status="CLOSED")]
    trace = [_trace_row(req_id="REQ-001", des_id="")]
    passed, failures = evaluate.evaluate(rows, trace, ledger_verified_by="agent_b")
    assert not passed
    assert any("REQ-001" in f for f in failures)


def test_traceability_covered_across_multiple_rows():
    """A REQ split across multiple rows (one without DES, one with) must
    still count as covered -- this is the groupby semantics from id-scheme.md."""
    rows = [_row(severity="Critical", status="CLOSED")]
    trace = [
        _trace_row(req_id="REQ-001", des_id="", rev_id="REV-009"),
        _trace_row(req_id="REQ-001", des_id="DES-001"),
    ]
    passed, failures = evaluate.evaluate(rows, trace, ledger_verified_by="agent_b")
    assert passed, failures


def test_dangling_fix_applied_fails_gate():
    rows = [_row(severity="High", status="FIX_APPLIED")]
    passed, failures = evaluate.evaluate(rows, [], ledger_verified_by="agent_b")
    assert not passed
    assert any("FIX_APPLIED" in f for f in failures)


def test_medium_accepted_risk_without_human_fails_gate():
    rows = [
        _row(severity="Medium", status="ACCEPTED_RISK", re_reviewed_by="", re_review_date="")
    ]
    passed, failures = evaluate.evaluate(rows, [], ledger_verified_by="agent_b")
    assert not passed


def test_blocked_human_fails_gate():
    rows = [_row(severity="Low", status="BLOCKED_HUMAN", requires_human="yes")]
    passed, failures = evaluate.evaluate(rows, [], ledger_verified_by="agent_b")
    assert not passed
    assert any("BLOCKED_HUMAN" in f for f in failures)
