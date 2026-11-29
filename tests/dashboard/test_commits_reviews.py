from __future__ import annotations

import csv
import subprocess
from datetime import date, datetime

import gitutil
from collect import (
    GATE_FAIL, GATE_PASS_EXCEPT_LEDGER, GATE_UNKNOWN,
    collect, collect_commits, collect_plans, collect_reviews, weekly_counts,
)
from qframework import REVIEW_CSV_COLUMNS, TRACEABILITY_CSV_COLUMNS


def _write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def _review(rid, severity, status, doc="arch.md", **extra):
    row = {"review_id": rid, "document": doc, "severity": severity, "status": status,
           "issue": f"issue {rid}", "requires_human": "no"}
    row.update(extra)
    return row


def _trace(root, project="p1"):
    _write_csv(root / "traceability" / f"{project}.csv", TRACEABILITY_CSV_COLUMNS,
               [{"req_id": "REQ-1", "des_id": "DES-1"}])


def test_collect_commits_and_weekly(tmp_path):
    gitutil.init_repo(tmp_path)
    gitutil.commit(tmp_path, {"a.txt": "1"}, "first", "2026-11-16T10:00:00+09:00")
    gitutil.commit(tmp_path, {"a.txt": "2"}, "second", "2026-11-18T10:00:00+09:00")
    gitutil.commit(tmp_path, {"a.txt": "3"}, "third", "2026-11-25T10:00:00+09:00")
    commits, warnings = collect_commits(tmp_path)
    assert warnings == []
    assert [c.subject for c in commits] == ["third", "second", "first"]
    assert commits[0].date == "2026-11-25"
    assert weekly_counts(commits, date(2026, 11, 29), weeks=3) == [
        ("2026-11-09", 0), ("2026-11-16", 2), ("2026-11-23", 1)]


def test_commits_outside_git(tmp_path):
    commits, warnings = collect_commits(tmp_path)
    assert commits == [] and len(warnings) == 1


def test_commits_empty_repo(tmp_path):
    gitutil.init_repo(tmp_path)
    commits, _ = collect_commits(tmp_path)
    assert commits == []


def test_collect_reviews_gate_except_ledger(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS,
               [_review("REV-1", "Medium", "CLOSED")])
    _trace(tmp_path)
    reviews, warnings = collect_reviews(tmp_path)
    assert warnings == []
    assert len(reviews) == 1
    r = reviews[0]
    assert r.gate == GATE_PASS_EXCEPT_LEDGER
    assert r.document == "arch.md" and r.project == "p1"
    assert r.gate_reasons == []
    assert r.by_status == {"CLOSED": 1}


def test_collect_reviews_fail_and_risks(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS, [
        _review("REV-1", "High", "OPEN"),
        _review("REV-2", "Low", "ACCEPTED_RISK"),
        _review("REV-3", "Critical", "WONT_FIX"),
    ])
    _trace(tmp_path)
    r = collect_reviews(tmp_path)[0][0]
    assert r.gate == GATE_FAIL
    assert r.gate_reasons
    assert [x["review_id"] for x in r.review_risks] == ["REV-1", "REV-2"]
    assert r.unresolved_by_severity == {"High": 1}


def test_collect_reviews_no_traceability(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS,
               [_review("REV-1", "Medium", "CLOSED")])
    r = collect_reviews(tmp_path)[0][0]
    assert r.gate == GATE_UNKNOWN


def test_collect_reviews_top_level_csv(tmp_path):
    _write_csv(tmp_path / "reviews/arch.review.csv", REVIEW_CSV_COLUMNS,
               [_review("REV-1", "Medium", "CLOSED")])
    r = collect_reviews(tmp_path)[0][0]
    assert r.project is None and r.gate == GATE_UNKNOWN


def test_collect_reviews_bad_schema(tmp_path):
    p = tmp_path / "reviews/p1/arch.review.csv"
    p.parent.mkdir(parents=True)
    p.write_text("a,b\n1,2\n", encoding="utf-8")
    reviews, warnings = collect_reviews(tmp_path)
    assert reviews == [] and len(warnings) == 1


def test_collect_project_name(tmp_path):
    root = tmp_path / "myrepo"
    gitutil.init_repo(root)
    gitutil.commit(root, {"a.txt": "1"}, "c", "2026-11-25T10:00:00+09:00")
    now = datetime(2026, 11, 29, 9, 5)
    d = collect(root, now)
    assert d.project == "myrepo"
    assert d.generated_at == "2026-11-29 09:05"
    assert d.last_commit is not None and d.last_commit.subject == "c"
    assert len(d.weekly) == 12 and d.weekly[-1][0] == "2026-11-23"

    gitutil.commit(root, {"docs/status/status.yaml": "project: named\nrisks: 5\n"}, "s",
                   "2026-11-26T10:00:00+09:00")
    d = collect(root, now)
    assert d.project == "named"
    assert any("risks" in w for w in d.warnings)


def test_collect_not_git_warning_merged(tmp_path):
    d = collect(tmp_path, datetime(2026, 11, 29, 9, 5))
    assert d.last_commit is None and len(d.warnings) == 1


def test_collect_stale_and_unreadable_plan_warnings(tmp_path):
    gitutil.init_repo(tmp_path)
    plan = "# P\n\n### Task 1: a\n\n- [ ] x `src.py`\n"
    gitutil.commit(tmp_path, {"docs/superpowers/plans/p.md": plan, "src.py": "1"}, "plan",
                   "2026-11-20T10:00:00+09:00")
    gitutil.commit(tmp_path, {"src.py": "2"}, "edit", "2026-11-21T10:00:00+09:00")
    bad = tmp_path / "docs/superpowers/plans/bad.md"
    bad.write_bytes(b"\xff\xfe\x00bad")
    d = collect(tmp_path, datetime(2026, 11, 29, 9, 5))
    assert "docs/superpowers/plans/p.md: チェックが古い可能性あり（その後のコミット 1 件）" in d.warnings
    assert "docs/superpowers/plans/bad.md: 読み込めませんでした" in d.warnings
    assert [p.read_error for p in collect_plans(tmp_path)] == [True, False]


def test_gate_unknown_on_header_only_review_csv(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS, [])
    _trace(tmp_path)
    r = collect_reviews(tmp_path)[0][0]
    assert r.gate == GATE_UNKNOWN
    assert r.gate_reasons == ["レビュー CSV に arch.md の指摘行がありません"]


def test_gate_unknown_when_document_column_does_not_match(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS,
               [_review("REV-1", "Medium", "CLOSED", doc="docs/arch.md")])
    _trace(tmp_path)
    r = collect_reviews(tmp_path)[0][0]
    assert r.gate == GATE_UNKNOWN
    assert r.gate_reasons == ["レビュー CSV に arch.md の指摘行がありません"]


def test_gate_unknown_on_header_only_traceability(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS,
               [_review("REV-1", "Medium", "CLOSED")])
    _write_csv(tmp_path / "traceability/p1.csv", TRACEABILITY_CSV_COLUMNS, [])
    r = collect_reviews(tmp_path)[0][0]
    assert r.gate == GATE_UNKNOWN
    assert r.gate_reasons == ["traceability に行がありません"]
    assert r.by_status == {"CLOSED": 1}


def test_broken_traceability_is_warning_not_crash(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS,
               [_review("REV-1", "Medium", "CLOSED")])
    t = tmp_path / "traceability/p1.csv"
    t.parent.mkdir(parents=True)
    t.write_bytes(b"\xff\xfe\x00\x80bad")
    reviews, warnings = collect_reviews(tmp_path)
    assert reviews[0].gate == GATE_UNKNOWN
    assert len(warnings) == 1
    assert warnings[0].startswith("traceability/p1.csv: traceability を読み込めませんでした: ")
    assert "\n" not in warnings[0]


def test_bad_review_schema_warning_is_one_line(tmp_path):
    p = tmp_path / "reviews/p1/arch.review.csv"
    p.parent.mkdir(parents=True)
    p.write_text("a,b\n1,2\n", encoding="utf-8")
    assert "\n" not in collect_reviews(tmp_path)[1][0]


def test_mismatched_document_rows_are_counted_and_warned(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS, [
        _review(f"REV-{i}", "Critical", "OPEN", doc="docs/arch.md") for i in range(1, 4)])
    _trace(tmp_path)
    reviews, warnings = collect_reviews(tmp_path)
    r = reviews[0]
    assert r.unresolved_by_severity == {"Critical": 3}
    assert r.by_status == {"OPEN": 3}
    assert len(r.review_risks) == 3
    assert r.gate == GATE_UNKNOWN
    assert warnings == ["reviews/p1/arch.review.csv: document 列が arch.md でない 3 行があります"
                        "（指摘の件数には含め、Quality Gate の判定からは外しました）"]


def test_unknown_status_and_severity_are_warned(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS, [
        _review("REV-1", "Medium", "open"),
        _review("REV-2", "Medium", "CLOSED"),
        _review("REV-3", "Major", "CLOSED"),
    ])
    _trace(tmp_path)
    _, warnings = collect_reviews(tmp_path)
    assert "reviews/p1/arch.review.csv: 状態が不明な行 1 件（例: open）" in warnings
    assert "reviews/p1/arch.review.csv: 重大度が不明な行 1 件（例: Major）" in warnings
    assert len(warnings) == 2


def test_empty_rows_and_missing_traceability_gives_reason(tmp_path):
    _write_csv(tmp_path / "reviews/p1/arch.review.csv", REVIEW_CSV_COLUMNS, [])
    r = collect_reviews(tmp_path)[0][0]
    assert r.gate == GATE_UNKNOWN
    assert "traceability/p1.csv がありません" in r.gate_reasons


def test_collect_commits_survives_invalid_utf8_subject(tmp_path):
    gitutil.init_repo(tmp_path)
    gitutil.commit(tmp_path, {"a.txt": "1"}, "ok", "2026-11-16T10:00:00+09:00")
    (tmp_path / "a.txt").write_text("2", encoding="utf-8")
    msg = tmp_path / "msg.bin"
    msg.write_bytes(b"bad \xff subject\n")
    gitutil._git(tmp_path, "add", "a.txt")
    gitutil._git(tmp_path, "-c", "i18n.commitEncoding=utf-8", "commit", "-q", "-F", "msg.bin")
    commits, warnings = collect_commits(tmp_path)
    assert warnings == []
    assert len(commits) == 2 and commits[0].subject.startswith("bad ")


def _req_only(root):
    _write_csv(root / "reviews/p1/req.review.csv", REVIEW_CSV_COLUMNS,
               [_review("REV-1", "Medium", "CLOSED", doc="req.md")])
    _write_csv(root / "traceability" / "p1.csv", TRACEABILITY_CSV_COLUMNS, [{"req_id": "REQ-1"}])
    types = root / "config" / "document-types"
    types.mkdir(parents=True)
    (types / "requirements-spec.yaml").write_text(
        "document_type: requirements_spec\nskip_close_conditions:\n  - requirement_coverage_100\n",
        encoding="utf-8")


def test_gate_uses_document_type_from_project_config(tmp_path):
    _req_only(tmp_path)
    reviews, _ = collect_reviews(tmp_path)
    assert reviews[0].gate == GATE_FAIL  # no mapping: coverage is still checked
    (tmp_path / "config" / "projects").mkdir(parents=True)
    (tmp_path / "config/projects/p1.yaml").write_text(
        "project: p1\ndocuments:\n  req.md: requirements_spec\n", encoding="utf-8")
    reviews, warnings = collect_reviews(tmp_path)
    assert warnings == []
    assert reviews[0].gate == GATE_PASS_EXCEPT_LEDGER, reviews[0].gate_reasons


def test_unknown_document_type_is_warning(tmp_path):
    _req_only(tmp_path)
    (tmp_path / "config" / "projects").mkdir(parents=True)
    (tmp_path / "config/projects/p1.yaml").write_text(
        "project: p1\ndocuments:\n  req.md: nope\n", encoding="utf-8")
    reviews, warnings = collect_reviews(tmp_path)
    assert reviews[0].gate == GATE_FAIL
    assert any("nope" in w for w in warnings)
