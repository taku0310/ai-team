from __future__ import annotations

import re
from datetime import date

import build
from collect import (
    GATE_PASS_EXCEPT_LEDGER, Commit, Dashboard, Goal, Plan, PlanTask, ReviewDoc, Risk, StatusData,
)
from render import render

TODAY = date(2026, 11, 29)


def _dash(**kw) -> Dashboard:
    base = dict(
        project="demo", generated_at="2026-11-29 10:00", last_commit=None, warnings=[],
        status=StatusData(False, None, None), plans=[], commits=[], weekly=[], reviews=[],
    )
    base.update(kw)
    return Dashboard(**base)


def _risk(rid, impact, likelihood, status="監視中", goal="G1"):
    return Risk(rid, goal, f"risk {rid}", impact, likelihood, "対策", status, None)


def test_render_sections_in_order():
    html = render(_dash(), TODAY)
    positions = [html.find(f">{name}</h2>") for name in ("目的", "成果", "課題", "リスク")]
    assert all(p >= 0 for p in positions), positions
    assert positions == sorted(positions), positions


def test_render_escapes_text():
    c = Commit("abc1234", "2026-11-28", '<script>alert(1)</script> & "x"')
    html = render(_dash(commits=[c], last_commit=c), TODAY)
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_render_no_external_resources():
    c = Commit("abc1234", "2026-11-28", "see http://example.com")
    plan = Plan("docs/superpowers/plans/p.md", "P", [PlanTask(1, "t", 1, 2)], 0)
    html = render(_dash(commits=[c], plans=[plan], weekly=[("2026-11-23", 3)]), TODAY)
    for bad in ('src="http', 'href="http', "@import", "<script src"):
        assert bad not in html, bad


def test_render_empty_data():
    html = render(_dash(), TODAY)
    assert "データなし" in html
    assert "docs/status/status.yaml" in html


def test_render_goal_overdue():
    status = StatusData(True, "demo", None, [Goal("G1", "公開する", "2026-11-20")])
    html = render(_dash(status=status), TODAY)
    assert "期限切れ（9 日超過）" in html
    status = StatusData(True, "demo", None, [Goal("G1", "公開する", "2026-12-04")])
    html = render(_dash(status=status), TODAY)
    assert "残り 5 日" in html


def _cell(html: str, key: str) -> str:
    m = re.search(rf'<td[^>]*data-cell="{key}"[^>]*>(.*?)</td>', html, re.S)
    assert m, key
    return re.sub(r"<[^>]+>", "", m.group(1)).strip()


def test_render_risk_matrix_and_counts():
    status = StatusData(True, "demo", None, [Goal("G1", "公開する", None)], [
        _risk("R1", "高", "中"),
        _risk("R2", "高", "中", status="解消"),
        _risk("R3", "中", "低"),
    ])
    html = render(_dash(status=status), TODAY)
    m = re.search(r'data-summary="high-risks"[^>]*>\s*(\d+)', html)
    assert m and m.group(1) == "1", m and m.group(0)
    assert _cell(html, "高-中") == "1"
    assert _cell(html, "中-低") == "1"
    assert _cell(html, "高-高") == "0"
    assert _cell(html, "低-低") == "0"


def test_render_gate_label():
    doc = ReviewDoc("reviews/p1/arch.review.csv", "p1", "arch.md", {"CLOSED": 3}, {},
                    GATE_PASS_EXCEPT_LEDGER, [], [])
    html = render(_dash(reviews=[doc]), TODAY)
    assert GATE_PASS_EXCEPT_LEDGER in html
    assert ">合格<" not in html


def test_build_writes_file(tmp_path):
    rc = build.main(["--root", str(tmp_path)])
    out = tmp_path / "build" / "dashboard.html"
    assert rc == 0
    assert out.is_file()
    assert "<html" in out.read_text(encoding="utf-8")
