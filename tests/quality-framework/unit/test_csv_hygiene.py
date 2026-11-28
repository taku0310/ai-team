"""Covers scenario Test 11: a comma leaking into a CSV field must be
detected, not silently mis-parsed."""
from pathlib import Path

import testkit

from qframework import REVIEW_CSV_COLUMNS, SchemaViolation, read_csv_strict, write_csv_strict
import validate_csv


def _valid_row(**overrides):
    row = {c: "" for c in REVIEW_CSV_COLUMNS}
    row.update(
        {
            "review_id": "REV-001",
            "document": "sample.md",
            "section": "§6",
            "common_or_specific": "specific",
            "category": "DataFlow",
            "severity": "Critical",
            "issue": "point mapping is undefined",
            "failure_scenario": "input selection cannot resolve which byte belongs to which point",
            "requires_human": "no",
            "status": "OPEN",
            "re_review_verdict": "",
        }
    )
    row.update(overrides)
    return row


def test_embedded_comma_is_rejected_on_read(tmp_path):
    path = tmp_path / "bad.csv"
    header = ",".join(REVIEW_CSV_COLUMNS)
    # Simulate what an agent must NOT do: writing a literal comma inside a
    # field (here, inside `issue`) using naive quoting, which write_csv_strict
    # itself refuses -- so we hand-craft the malformed line to prove the
    # READER also catches it even if something upstream slipped past the writer.
    bad_line = "REV-001,sample.md,,§6,specific,DataFlow,Critical,exchange(out, in) is undefined,fails,r,rec,,,,no,OPEN,,,,,"
    path.write_text(header + "\n" + bad_line + "\n", encoding="utf-8")

    with testkit.raises(SchemaViolation):
        read_csv_strict(path, REVIEW_CSV_COLUMNS)


def test_write_csv_strict_refuses_comma_in_field(tmp_path):
    path = tmp_path / "out.csv"
    bad_row = _valid_row(issue="exchange(out, in) is undefined")
    with testkit.raises(SchemaViolation):
        write_csv_strict(path, REVIEW_CSV_COLUMNS, [bad_row])


def test_valid_row_round_trips(tmp_path):
    path = tmp_path / "ok.csv"
    row = _valid_row()
    write_csv_strict(path, REVIEW_CSV_COLUMNS, [row])
    rows = read_csv_strict(path, REVIEW_CSV_COLUMNS)
    assert rows == [row]
    assert validate_csv.validate(rows) == []


def test_missing_failure_scenario_is_flagged():
    row = _valid_row(failure_scenario="")
    errors = validate_csv.validate([row])
    assert any("failure_scenario" in e for e in errors)


def test_invalid_severity_is_flagged():
    row = _valid_row(severity="Major")  # not in the 5-level vocabulary
    errors = validate_csv.validate([row])
    assert any("severity" in e for e in errors)


def test_critical_accepted_risk_without_human_is_flagged():
    row = _valid_row(status="ACCEPTED_RISK", re_reviewed_by="", re_review_date="")
    errors = validate_csv.validate([row])
    assert any("ACCEPTED_RISK" in e for e in errors)
