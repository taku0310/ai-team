"""category values, list_open.py, validate_ledger.py."""
import subprocess
import sys

from conftest import REPO_ROOT, SCRIPTS
from qframework import LEDGER_CSV_COLUMNS, REVIEW_CSV_COLUMNS

import validate_csv
import validate_ledger
import list_open


def _row(**overrides):
    row = {c: "" for c in REVIEW_CSV_COLUMNS}
    row.update({"review_id": "REV-001", "document": "req.md", "section": "§1",
                "common_or_specific": "common", "category": "ambiguity", "severity": "Medium",
                "issue": "i", "failure_scenario": "f", "requires_human": "no", "status": "OPEN"})
    row.update(overrides)
    return row


def _write(path, columns, rows):
    path.write_text(",".join(columns) + "\n"
                    + "".join(",".join(r.get(c, "") for c in columns) + "\n" for r in rows),
                    encoding="utf-8")
    return path


# --- category = review dimension ids (common + the document type's lens) ---

def test_allowed_categories_are_common_and_lens_ids():
    cats = validate_csv.allowed_categories(REPO_ROOT, "requirements_spec")
    assert "ambiguity" in cats          # common dimension
    assert "req_verifiability" in cats  # requirements-spec lens
    assert "api_versioning" not in cats


def test_unknown_document_type_has_no_categories():
    try:
        validate_csv.allowed_categories(REPO_ROOT, "no_such_type")
    except ValueError as e:
        assert "no_such_type" in str(e)
    else:
        raise AssertionError("unknown type must be an error")


def test_validate_rejects_unknown_category_only_when_given():
    rows = [_row(category="typo_category")]
    assert validate_csv.validate(rows) == []
    errors = validate_csv.validate(rows, categories={"ambiguity"})
    assert len(errors) == 1 and "typo_category" in errors[0]


def test_validate_csv_cli_document_type(tmp_path):
    csv = _write(tmp_path / "r.review.csv", REVIEW_CSV_COLUMNS, [_row(category="nope")])
    script = SCRIPTS / "review-management" / "validate_csv.py"
    assert subprocess.run([sys.executable, str(script), str(csv)], capture_output=True).returncode == 0
    r = subprocess.run([sys.executable, str(script), str(csv), "--document-type", "requirements_spec"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "nope" in r.stderr


# --- list_open.py ---

def test_list_open_for_fix_keeps_only_open_rows_of_the_document():
    rows = [_row(review_id="REV-001"), _row(review_id="REV-002", status="CLOSED"),
            _row(review_id="REV-003", document="other.md")]
    out = list_open.select(rows, "req.md", "fix")
    assert [r["review_id"] for r in out] == ["REV-001"]
    assert "recommendation" in out[0]


def test_list_open_for_re_review_hides_fix_summary():
    rows = [_row(review_id="REV-001", status="FIX_APPLIED", fix_summary="I fixed it"),
            _row(review_id="REV-002", status="DISPUTED"), _row(review_id="REV-003")]
    out = list_open.select(rows, "req.md", "re-review")
    assert [r["review_id"] for r in out] == ["REV-001", "REV-002"]
    assert set(out[0]) == {"review_id", "status", "section", "issue", "failure_scenario"}


def test_list_open_cli_prints_csv(tmp_path):
    csv = _write(tmp_path / "r.review.csv", REVIEW_CSV_COLUMNS, [_row()])
    r = subprocess.run([sys.executable, str(SCRIPTS / "review-management" / "list_open.py"),
                        "--reviews", str(csv), "--document", "req.md"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    assert lines[0].startswith("review_id,") and lines[1].startswith("REV-001,")


# --- validate_ledger.py ---

def _led(**overrides):
    row = {"ledger_id": "LED-001", "document": "req.md", "section": "§2", "type": "ASSUMPTION",
           "statement": "s", "source_or_reason": "r", "status": "OPEN"}
    row.update(overrides)
    return row


def test_valid_ledger_has_no_errors():
    assert validate_ledger.validate([_led(), _led(ledger_id="LED-002", type="OPEN_ISSUE", status="RESOLVED")]) == []


def test_ledger_errors():
    errors = validate_ledger.validate([
        _led(), _led(),                                  # duplicate id
        _led(ledger_id="L-3"),                           # bad id format
        _led(ledger_id="LED-004", type="FACT"),          # only ASSUMPTION / OPEN_ISSUE
        _led(ledger_id="LED-005", status="DONE"),        # only OPEN / RESOLVED
        _led(ledger_id="LED-006", statement=" "),        # statement required
    ])
    text = "\n".join(errors)
    for needle in ("duplicate", "L-3", "FACT", "DONE", "statement"):
        assert needle in text, needle
    assert len(errors) == 5


def test_validate_ledger_cli(tmp_path):
    path = _write(tmp_path / "req.ledger.csv", LEDGER_CSV_COLUMNS, [_led(type="FACT")])
    script = SCRIPTS / "review-management" / "validate_ledger.py"
    r = subprocess.run([sys.executable, str(script), str(path)], capture_output=True, text=True)
    assert r.returncode == 1 and "FACT" in r.stderr
    _write(path, LEDGER_CSV_COLUMNS, [_led()])
    assert subprocess.run([sys.executable, str(script), str(path)], capture_output=True).returncode == 0
