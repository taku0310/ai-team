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


def _print_block(html: str) -> str:
    start = html.index("@media print{") + len("@media print{")
    depth, i = 1, start
    while depth:
        depth += {"{": 1, "}": -1}.get(html[i], 0)
        i += 1
    return html[start:i - 1]


def test_render_print_uses_light_colors_and_keeps_gate_reasons():
    doc = ReviewDoc("reviews/p1/arch.review.csv", "p1", "arch.md", {"OPEN": 1}, {"High": 1},
                    "不合格", ["condition 1: 1 OPEN row remains"], [])
    html = render(_dash(reviews=[doc]), TODAY)
    block = _print_block(html)
    for var in ("--bg", "--card", "--fg", "--muted", "--line", "--accent", "--track",
                "--z-hi", "--s-open", "--s-closed"):
        assert var + ":" in block, var
    assert not re.search(r"details\s*\{[^}]*display\s*:\s*none", block), block
    assert "print-only" in html  # gate reasons get a copy that is visible in print


def test_render_plan_read_error_excluded_from_rate():
    plans = [Plan("docs/superpowers/plans/a.md", "A", [PlanTask(1, "t", 2, 2), PlanTask(2, "u", 0, 2)], 0),
             Plan("docs/superpowers/plans/b.md", "b.md", [], 0, read_error=True)]
    html = render(_dash(plans=plans), TODAY)
    assert "読み込めませんでした" in html
    m = re.search(r'data-summary="task-rate"[^>]*>([^<]*)<', html)
    assert m and m.group(1) == "50%", m and m.group(0)
    assert "完了 1 / 全 2 Task" in html


def test_render_zero_tasks_overall():
    plans = [Plan("docs/superpowers/plans/a.md", "A", [], 0)]
    html = render(_dash(plans=plans), TODAY)
    m = re.search(r'data-summary="task-rate"[^>]*>([^<]*)<', html)
    assert m and m.group(1) in ("データなし", "—"), m and m.group(0)


def test_render_all_zero_weekly_shows_no_data():
    html = render(_dash(weekly=[("2026-11-16", 0), ("2026-11-23", 0)]), TODAY)
    i = html.index("週ごとのコミット数")
    assert "データなし" in html[i:i + 300]
    assert 'aria-label="週ごとのコミット数"' not in html


def test_render_escapes_goal_risk_and_plan_titles():
    bad = 'x"<&y'
    status = StatusData(True, "demo", None, [Goal("G1", "goal " + bad, None)],
                        [_risk("R1", "高", "高")])
    status.risks[0].title = "risk " + bad
    plan = Plan("docs/superpowers/plans/a.md", "plan " + bad, [PlanTask(1, "t", 0, 1)], 0)
    html = render(_dash(status=status, plans=[plan]), TODAY)
    for prefix in ("goal ", "risk ", "plan "):
        assert prefix + bad not in html, prefix
        assert prefix + "x&quot;&lt;&amp;y" in html, prefix
    svg = html[html.index('aria-label="計画ごとの Task の完了率"'):]
    svg = svg[:svg.index("</svg>")]
    assert "plan x&quot;&lt;&amp;y" in svg


def test_render_gate_reason_in_details():
    reason = "condition 2: Critical row REV-3 is OPEN"
    doc = ReviewDoc("reviews/p1/arch.review.csv", "p1", "arch.md", {"OPEN": 1}, {"Critical": 1},
                    "不合格", [reason], [])
    html = render(_dash(reviews=[doc]), TODAY)
    m = re.search(r"<details>(.*?)</details>", html, re.S)
    assert m and "判定スクリプトの出力" in m.group(1) and reason in m.group(1)


def test_render_commit_list_capped_at_15():
    commits = [Commit(f"sha{i:04d}", "2026-11-28", f"subject-{i:02d}") for i in range(20)]
    html = render(_dash(commits=commits, last_commit=commits[0]), TODAY)
    assert "subject-14" in html and "subject-15" not in html
    i = html.index("<h3>直近のコミット</h3>")
    table = html[i:html.index("</table>", i)]
    assert table.count("<tr>") == 1 + 15


def test_render_warnings_escaped():
    html = render(_dash(warnings=['plan <b>x</b> & "y" が古い']), TODAY)
    assert "plan &lt;b&gt;x&lt;/b&gt; &amp; &quot;y&quot; が古い" in html
    assert "<b>x</b>" not in html


def test_render_empty_ledger_shows_no_data_not_zeros():
    for exists in (True, False):
        html = render(_dash(status=StatusData(exists, "demo", None, [], [])), TODAY)
        m = re.search(r'data-summary="high-risks"[^>]*>(.*?)</div>', html, re.S)
        assert m and "データなし" in m.group(1), exists
        assert 'data-cell=' not in html, exists
    html = render(_dash(status=StatusData(True, "demo", None, [], [])), TODAY)
    assert "台帳にリスクが未記入" in html


def test_render_plan_title_tooltip_has_full_title_and_path():
    long = "とても長い計画書のタイトルとても長い計画書のタイトルとても長い"
    plan = Plan("docs/superpowers/plans/a.md", long, [PlanTask(1, "t", 0, 1)], 0)
    html = render(_dash(plans=[plan]), TODAY)
    m = re.search(r"<title>([^<]*a\.md[^<]*)</title>", html)
    assert m and long in m.group(1)
