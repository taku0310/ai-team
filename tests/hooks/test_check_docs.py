import sys
from pathlib import Path

import check_docs
from conftest import REPO_ROOT, run_hook

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from qframework import REVIEW_CSV_COLUMNS  # noqa: E402


def test_valid_review_csv_passes(tmp_path):
    (tmp_path / "reviews").mkdir()
    csv = tmp_path / "reviews" / "x.review.csv"
    csv.write_text(",".join(REVIEW_CSV_COLUMNS) + "\n")
    assert check_docs.check_file(csv, tmp_path) is None


def test_invalid_review_csv_reports(tmp_path):
    (tmp_path / "reviews").mkdir()
    csv = tmp_path / "reviews" / "x.review.csv"
    csv.write_text("wrong,header\n1,2\n")
    assert check_docs.check_file(csv, tmp_path) is not None


def test_broken_config_yaml_reports(tmp_path):
    (tmp_path / "config" / "projects").mkdir(parents=True)
    y = tmp_path / "config" / "projects" / "bad.yaml"
    y.write_text("key: [unsupported\n")
    assert check_docs.check_file(y, tmp_path) is not None


def test_valid_config_yaml_passes(tmp_path):
    (tmp_path / "config" / "projects").mkdir(parents=True)
    y = tmp_path / "config" / "projects" / "ok.yaml"
    y.write_text("project: ok\nmax_iterations: 5\n")
    assert check_docs.check_file(y, tmp_path) is None


def test_other_files_ignored(tmp_path):
    f = tmp_path / "src.py"
    f.write_text("x")
    assert check_docs.check_file(f, tmp_path) is None


def test_ignores_paths_outside_repo(tmp_path):
    assert check_docs.check_file(Path("/nonexistent/reviews/a.review.csv"), tmp_path) is None
    assert check_docs.check_file(tmp_path / "reviews" / "missing.review.csv", tmp_path) is None


def test_malformed_input_allows():
    assert run_hook("check_docs", "").returncode == 0


_STATUS_OK = """goals:
  - id: G1
    title: 目的
risks:
  - id: R1
    goal: G1
    title: t
    impact: 高
    likelihood: 中
    countermeasure: c
    status: 対策中
"""


def test_status_yaml_with_bad_value_reports(tmp_path):
    (tmp_path / "docs" / "status").mkdir(parents=True)
    y = tmp_path / "docs" / "status" / "status.yaml"
    y.write_text(_STATUS_OK.replace("impact: 高", "impact: 特大"), encoding="utf-8")
    reason = check_docs.check_file(y, tmp_path)
    assert reason is not None and "R1" in reason


def test_valid_status_yaml_passes(tmp_path):
    (tmp_path / "docs" / "status").mkdir(parents=True)
    y = tmp_path / "docs" / "status" / "status.yaml"
    y.write_text(_STATUS_OK, encoding="utf-8")
    assert check_docs.check_file(y, tmp_path) is None


def test_ledger_csv_is_validated(tmp_path):
    from qframework import LEDGER_CSV_COLUMNS
    (tmp_path / "docs").mkdir()
    ledger = tmp_path / "docs" / "req.ledger.csv"
    ledger.write_text(",".join(LEDGER_CSV_COLUMNS) + "\nLED-001,req.md,§1,FACT,s,r,OPEN\n", encoding="utf-8")
    reason = check_docs.check_file(ledger, tmp_path)
    assert reason is not None and "FACT" in reason
    ledger.write_text(",".join(LEDGER_CSV_COLUMNS) + "\nLED-001,req.md,§1,ASSUMPTION,s,r,OPEN\n", encoding="utf-8")
    assert check_docs.check_file(ledger, tmp_path) is None


VERIFY_HEADER = "| 対象 | 状態 | 照合で直したこと | 人に見てほしい点 |\n|---|---|---|---|\n"


def test_valid_verification_record_passes(tmp_path):
    (tmp_path / "docs" / "verification").mkdir(parents=True)
    rec = tmp_path / "docs" / "verification" / "2026-12-15-x.md"
    rec.write_text("# x\n\n" + VERIFY_HEADER + "| a.md | 未確認 | | |\n", encoding="utf-8")
    assert check_docs.check_file(rec, tmp_path) is None


def test_broken_verification_record_reports(tmp_path):
    (tmp_path / "docs" / "verification").mkdir(parents=True)
    rec = tmp_path / "docs" / "verification" / "2026-12-15-x.md"
    rec.write_text("| 対象 | 状態 |\n|---|---|\n| a.md | 未確認 |\n", encoding="utf-8")
    assert check_docs.check_file(rec, tmp_path) is not None


def test_other_docs_markdown_is_ignored(tmp_path):
    (tmp_path / "docs").mkdir()
    note = tmp_path / "docs" / "notes.md"
    note.write_text("表はない\n", encoding="utf-8")
    assert check_docs.check_file(note, tmp_path) is None


def test_non_record_markdown_under_verification_is_ignored(tmp_path):
    (tmp_path / "docs" / "verification" / "notes").mkdir(parents=True)
    readme = tmp_path / "docs" / "verification" / "README.md"
    readme.write_text("# 照合の記録の置き場所\n\n表はない\n", encoding="utf-8")
    assert check_docs.check_file(readme, tmp_path) is None
    nested = tmp_path / "docs" / "verification" / "notes" / "2026-12-15-x.md"
    nested.write_text("表はない\n", encoding="utf-8")
    assert check_docs.check_file(nested, tmp_path) is None
