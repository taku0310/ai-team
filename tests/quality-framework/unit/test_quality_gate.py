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


# --- skip_close_conditions (document types that cannot satisfy a condition yet) ---

def test_skipped_coverage_lets_requirements_spec_pass():
    """A requirements spec has REQ-ids but no DES-ids yet."""
    rows = [_row(severity="Medium", status="CLOSED")]
    trace = [_trace_row(req_id="REQ-001")]
    passed, failures = evaluate.evaluate(
        rows, trace, ledger_verified_by="agent_b",
        skip_conditions={"requirement_coverage_100"},
    )
    assert passed, failures


def test_skip_does_not_hide_other_failures():
    rows = [_row(severity="High", status="OPEN")]
    trace = [_trace_row(req_id="REQ-001")]
    passed, failures = evaluate.evaluate(
        rows, trace, ledger_verified_by="agent_b",
        skip_conditions={"requirement_coverage_100"},
    )
    assert not passed
    assert any("High" in f for f in failures)
    assert not any("REQ-ids" in f for f in failures)


def test_ledger_and_human_conditions_cannot_be_skipped():
    for cid in ("ledger_transcribed", "no_blocked_human", "no_open_critical", "unknown_id"):
        try:
            evaluate.evaluate([], [], ledger_verified_by="agent_b", skip_conditions={cid})
        except ValueError as e:
            assert cid in str(e)
        else:
            raise AssertionError(f"{cid} must not be skippable")


def test_skip_conditions_for_document_type(tmp_path):
    types = tmp_path / "config" / "document-types"
    types.mkdir(parents=True)
    (types / "requirements-spec.yaml").write_text(
        "document_type: requirements_spec\nskip_close_conditions:\n  - requirement_coverage_100\n",
        encoding="utf-8")
    (types / "basic-design.yaml").write_text("document_type: basic_design\n", encoding="utf-8")
    assert evaluate.skip_conditions_for(tmp_path, "requirements_spec") == {"requirement_coverage_100"}
    assert evaluate.skip_conditions_for(tmp_path, "basic_design") == set()
    try:
        evaluate.skip_conditions_for(tmp_path, "no_such_type")
    except ValueError as e:
        assert "no_such_type" in str(e)
    else:
        raise AssertionError("unknown document type must be an error")


def test_cli_document_type_skips_coverage(tmp_path):
    import subprocess
    import sys
    from conftest import REPO_ROOT
    reviews = tmp_path / "r.review.csv"
    row = _row(document="req.md")
    reviews.write_text(",".join(REVIEW_CSV_COLUMNS) + "\n"
                       + ",".join(row[c] for c in REVIEW_CSV_COLUMNS) + "\n", encoding="utf-8")
    trace = tmp_path / "t.csv"
    trace.write_text("req_id,des_id,rev_id,test_id\nREQ-001,,,\n", encoding="utf-8")
    base = [sys.executable, str(REPO_ROOT / "scripts" / "quality-gate" / "evaluate.py"),
            "--reviews", str(reviews), "--traceability", str(trace), "--document", "req.md",
            "--ledger-verified-by", "agent_b"]
    plain = subprocess.run(base, capture_output=True, text=True)
    assert plain.returncode == 1, plain.stdout
    typed = subprocess.run(base + ["--document-type", "requirements_spec"], capture_output=True, text=True)
    assert typed.returncode == 0, typed.stdout + typed.stderr
    assert "requirement_coverage_100" in typed.stdout


def test_cli_fails_when_document_column_does_not_match(tmp_path):
    # Trial finding: rows written as "requirements-spec" (no .md) were all dropped
    # by the --document filter, so open Medium findings were never seen and the
    # gate said PASS.
    import subprocess
    import sys
    from conftest import REPO_ROOT
    reviews = tmp_path / "r.review.csv"
    row = _row(document="req", status="OPEN", requires_human="yes")
    reviews.write_text(",".join(REVIEW_CSV_COLUMNS) + "\n"
                       + ",".join(row[c] for c in REVIEW_CSV_COLUMNS) + "\n", encoding="utf-8")
    trace = tmp_path / "t.csv"
    trace.write_text("req_id,des_id,rev_id,test_id\nREQ-001,DES-001,,\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "quality-gate" / "evaluate.py"),
                        "--reviews", str(reviews), "--traceability", str(trace), "--document", "req.md",
                        "--ledger-verified-by", "agent_b"], capture_output=True, text=True)
    assert r.returncode == 1, r.stdout
    assert "PASS" not in r.stdout
    assert "req" in r.stdout and "document" in r.stdout
