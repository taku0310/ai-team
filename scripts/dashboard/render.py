#!/usr/bin/env python3
"""Builds the dashboard HTML (one self-contained file: inline CSS and SVG, no JS)."""
from __future__ import annotations

from datetime import date
from html import escape

from collect import (
    IMPACT_LEVELS, PLANS_DIR, REVIEWS_DIR, UNRESOLVED_STATUSES, Dashboard, Plan, Risk,
)

STATUS_FILE = "docs/status/status.yaml"
MAX_COMMITS = 15
NO_DATA = '<p class="empty">データなし</p>'
NO_RISK_DATA = "データなし（台帳にリスクが未記入）"

# Review CSV statuses: display order (resolved first), Japanese gloss, CSS class.
REVIEW_STATUS_ORDER = [
    ("CLOSED", "解決", "s-closed"),
    ("ACCEPTED_RISK", "リスク受容", "s-accepted"),
    ("WONT_FIX", "対応しない", "s-wontfix"),
    ("FIX_APPLIED", "修正済み・再確認待ち", "s-fixed"),
    ("DISPUTED", "異議あり", "s-disputed"),
    ("BLOCKED_HUMAN", "人の判断待ち", "s-blocked"),
    ("OPEN", "未対応", "s-open"),
]
SEVERITY_ORDER = ("Critical", "High", "Medium", "Low", "Info")

# Light colours: the default, and also forced in print so a dark-mode viewer prints readable pages.
LIGHT_VARS = """--bg:#f7f7f5;--card:#ffffff;--fg:#1f2328;--muted:#5f6670;--line:#d9dcdf;
--accent:#2f5d8a;--track:#e6e8eb;--warn-bg:#fdf6e3;--warn-line:#c9a227;
--z-hi:#f3d9d5;--z-mid:#f6ead0;--z-lo:#e3ecdf;
--s-closed:#4f7f5a;--s-accepted:#8a7a4f;--s-wontfix:#9aa1a8;--s-fixed:#4f73a0;
--s-disputed:#7d5f99;--s-blocked:#c08a2e;--s-open:#b5534a"""

CSS = """
:root{""" + LIGHT_VARS + """}
@media (prefers-color-scheme: dark){:root{--bg:#16181b;--card:#1e2125;--fg:#e4e6e9;
--muted:#9ba3ad;--line:#353a40;--accent:#7fa8d4;--track:#2c3137;--warn-bg:#2d2817;
--warn-line:#a88a2e;--z-hi:#4a2d2a;--z-mid:#463b22;--z-lo:#2c3a2b;
--s-closed:#6fa57a;--s-accepted:#b3a26e;--s-wontfix:#7d858d;--s-fixed:#729acb;
--s-disputed:#a688c2;--s-blocked:#d6a54d;--s-open:#d9776d}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 -apple-system,
"Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP","Yu Gothic",sans-serif}
main{max-width:1040px;margin:0 auto;padding:24px 16px 48px}
header h1{margin:0;font-size:24px}
.meta{color:var(--muted);font-size:13px;margin:4px 0 0}
section{background:var(--card);border:1px solid var(--line);border-radius:8px;
padding:16px 20px;margin-top:16px;break-inside:avoid}
h2{font-size:18px;margin:0 0 8px;padding-bottom:6px;border-bottom:2px solid var(--accent)}
h3{font-size:15px;margin:18px 0 6px}
h4{font-size:14px;margin:12px 0 4px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:13px}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
code{font-size:12px}
.src{color:var(--muted);font-size:12px;margin:8px 0 0}
.empty{color:var(--muted)}
.overdue{color:var(--s-open);font-weight:600}
.warnings{background:var(--warn-bg);border-color:var(--warn-line)}
.warnings ul{margin:0;padding-left:20px}
.summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;
background:none;border:none;padding:0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px}
.tile .label{color:var(--muted);font-size:13px}
.tile .value{font-size:28px;font-weight:600;font-variant-numeric:tabular-nums}
.tile .sub{color:var(--muted);font-size:12px}
svg{display:block;max-width:100%;height:auto}
svg text{fill:var(--fg);font-size:12px}
svg .muted{fill:var(--muted)}
.bar{fill:var(--accent)}.track{fill:var(--track)}
.s-closed{fill:var(--s-closed);background:var(--s-closed)}
.s-accepted{fill:var(--s-accepted);background:var(--s-accepted)}
.s-wontfix{fill:var(--s-wontfix);background:var(--s-wontfix)}
.s-fixed{fill:var(--s-fixed);background:var(--s-fixed)}
.s-disputed{fill:var(--s-disputed);background:var(--s-disputed)}
.s-blocked{fill:var(--s-blocked);background:var(--s-blocked)}
.s-open{fill:var(--s-open);background:var(--s-open)}
.legend{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--muted);
margin:4px 0 8px;padding:0;list-style:none}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}
.matrix{width:auto}.matrix td,.matrix th{text-align:center;min-width:72px;border:1px solid var(--line)}
.matrix td{font-size:18px;font-variant-numeric:tabular-nums}
.matrix .z-hi.has{background:var(--z-hi)}.matrix .z-mid.has{background:var(--z-mid)}
.matrix .z-lo.has{background:var(--z-lo)}.matrix td:not(.has){color:var(--muted)}
tr.resolved td{color:var(--muted)}
details{font-size:12px;color:var(--muted);margin-top:2px}
details ul,ul.print-only{margin:2px 0;padding-left:18px}
ul.print-only{display:none;font-size:12px}
@media print{:root{""" + LIGHT_VARS + """;--bg:#ffffff}
details>summary,details>ul{display:none}ul.print-only{display:block}}
"""


def _e(value) -> str:
    return escape("" if value is None else str(value))


def _src(*paths: str) -> str:
    return '<p class="src">出典: ' + "、".join(f"<code>{_e(p)}</code>" for p in paths) + "</p>"


def _table(headers: list[str], rows: list[str], num_cols: tuple[int, ...] = ()) -> str:
    ths = "".join(f'<th{" class=num" if i in num_cols else ""}>{_e(h)}</th>' for i, h in enumerate(headers))
    return f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def _pct(done: int, total: int) -> str:
    return f"{round(100 * done / total)}%" if total else "—"


def _days_left(due: str | None, today: date) -> str:
    if not due:
        return "期限なし"
    try:
        delta = (date.fromisoformat(due) - today).days
    except ValueError:
        return "期限の書き方が読めません"
    if delta < 0:
        return f'<span class="overdue">期限切れ（{-delta} 日超過）</span>'
    return "今日が期限" if delta == 0 else f"残り {delta} 日"


def _open_risks(d: Dashboard) -> list[Risk]:
    return [r for r in d.status.risks if r.status != "解消"]


def _plans_ok(d: Dashboard) -> list[Plan]:
    return [p for p in d.plans if not p.read_error]


# --- sections ----------------------------------------------------------------

def _header(d: Dashboard) -> str:
    c = d.last_commit
    last = f"{_e(c.date)} {_e(c.subject)}（<code>{_e(c.sha)}</code>）" if c else "データなし"
    return (f"<header><h1>{_e(d.project)} 進捗ダッシュボード</h1>"
            f'<p class="meta">生成日時: {_e(d.generated_at)} ／ 最後のコミット: {last}</p></header>')


def _warnings(d: Dashboard) -> str:
    if not d.warnings:
        return ""
    items = "".join(f"<li>{_e(w)}</li>" for w in d.warnings)
    return f'<section class="warnings" aria-label="警告"><strong>確認が必要な点</strong><ul>{items}</ul></section>'


def _goals(d: Dashboard, today: date) -> str:
    s = d.status
    if not s.exists:
        body = (f'<p class="empty">データなし。台帳 <code>{STATUS_FILE}</code> がありません。'
                "作ると、目的とリスクがここに表示されます。</p>")
    elif not s.goals:
        body = NO_DATA
    else:
        rows = [f"<tr><td>{_e(g.id)}</td><td>{_e(g.title)}</td><td>{_e(g.due or '—')}</td>"
                f"<td>{_days_left(g.due, today)}</td></tr>" for g in s.goals]
        body = _table(["ID", "目的", "期限", "期限まで"], rows)
    updated = f'<p class="src">台帳の更新日: {_e(s.updated)}</p>' if s.updated else ""
    return f"<section><h2>目的</h2>{body}{_src(STATUS_FILE)}{updated}</section>"


def _tile(label: str, value: str, sub: str, key: str) -> str:
    return (f'<div class="tile"><div class="label">{_e(label)}</div>'
            f'<div class="value" data-summary="{key}">{value}</div><div class="sub">{sub}</div></div>')


def _summary(d: Dashboard) -> str:
    tasks = [t for p in _plans_ok(d) for t in p.tasks]
    done = sum(1 for t in tasks if t.state == "完了")
    rate = _pct(done, len(tasks)) if tasks else "データなし"
    unresolved = sum(n for r in d.reviews for n in r.unresolved_by_severity.values())
    high = sum(1 for r in _open_risks(d) if r.impact == "高")
    return ('<section class="summary" aria-label="要約">'
            + _tile("Task の完了率", _e(rate), f"完了 {done} / 全 {len(tasks)} Task（計画書の全 Step にチェック）", "task-rate")
            + _tile("未解決の指摘", str(unresolved) if d.reviews else "データなし",
                    "OPEN / FIX_APPLIED / DISPUTED / BLOCKED_HUMAN の合計", "unresolved")
            + _tile("影響度「高」のリスク", str(high) if d.status.risks else NO_RISK_DATA,
                    "台帳のリスクのうち未解消のもの", "high-risks")
            + "</section>")


def _svg_open(w: int, h: int, label: str) -> str:
    # Explicit width keeps text at its natural size; CSS max-width shrinks it on narrow screens.
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{_e(label)}">'


def _plan_bars(plans: list[Plan]) -> str:
    if not plans:
        return NO_DATA
    label_w, bar_w, row_h = 300, 440, 28
    h = row_h * len(plans) + 4
    parts = [_svg_open(label_w + bar_w + 140, h, "計画ごとの Task の完了率")]
    for i, p in enumerate(plans):
        y = i * row_h + 4
        title = p.title if len(p.title) <= 24 else p.title[:23] + "…"
        parts.append(f'<text x="0" y="{y + 15}"><title>{_e(p.title)}（{_e(p.path)}）</title>{_e(title)}</text>')
        if p.read_error:
            parts.append(f'<text class="muted" x="{label_w}" y="{y + 15}">読み込めませんでした</text>')
            continue
        total = len(p.tasks)
        done = sum(1 for t in p.tasks if t.state == "完了")
        w = round(bar_w * done / total) if total else 0
        parts.append(f'<rect class="track" x="{label_w}" y="{y + 3}" width="{bar_w}" height="16" rx="2"/>')
        if w:
            parts.append(f'<rect class="bar" x="{label_w}" y="{y + 3}" width="{w}" height="16" rx="2"/>')
        text = f"{done} / {total} Task（{_pct(done, total)}）" if total else "Task なし"
        parts.append(f'<text x="{label_w + bar_w + 8}" y="{y + 15}">{_e(text)}</text>')
    return "".join(parts) + "</svg>"


def _weekly_bars(weekly: list[tuple[str, int]]) -> str:
    if not weekly or not any(n for _, n in weekly):
        return NO_DATA
    top = max(n for _, n in weekly)
    col_w, plot_h, base = 70, 120, 140
    parts = [_svg_open(col_w * len(weekly), base + 22, "週ごとのコミット数")]
    for i, (start, n) in enumerate(weekly):
        x = i * col_w
        bh = round(plot_h * n / top)
        if bh:
            parts.append(f'<rect class="bar" x="{x + 15}" y="{base - bh}" width="{col_w - 30}" height="{bh}" rx="2"/>')
        parts.append(f'<text x="{x + col_w / 2}" y="{base - bh - 4}" text-anchor="middle">{n}</text>')
        label = start[5:].replace("-", "/") if len(start) == 10 else start
        parts.append(f'<text class="muted" x="{x + col_w / 2}" y="{base + 16}" text-anchor="middle">{_e(label)}</text>')
    return "".join(parts) + "</svg>"


def _commit_table(d: Dashboard) -> str:
    if not d.commits:
        return NO_DATA
    rows = [f"<tr><td>{_e(c.date)}</td><td>{_e(c.subject)}</td><td><code>{_e(c.sha)}</code></td></tr>"
            for c in d.commits[:MAX_COMMITS]]
    note = f'<p class="src">全 {len(d.commits)} 件のうち新しい {min(len(d.commits), MAX_COMMITS)} 件</p>'
    return _table(["日付", "件名", "コミット"], rows) + note


def _gate_cell(gate: str, reasons: list[str]) -> str:
    detail = ""
    if reasons:
        items = "".join(f"<li>{_e(r)}</li>" for r in reasons)
        detail = (f"<details><summary>判定スクリプトの出力</summary><ul>{items}</ul></details>"
                  f'<ul class="print-only">{items}</ul>')
    return f"<span>{_e(gate)}</span>{detail}"


def _review_results(d: Dashboard) -> str:
    if not d.reviews:
        return NO_DATA
    rows = [f"<tr><td>{_e(r.project or '—')} / {_e(r.document)}</td>"
            f"<td class=num>{r.by_status.get('CLOSED', 0)}</td>"
            f"<td>{_gate_cell(r.gate, r.gate_reasons)}</td></tr>" for r in d.reviews]
    return _table(["文書", "解決した指摘", "Quality Gate"], rows, (1,))


def _achievements(d: Dashboard) -> str:
    return ("<section><h2>成果</h2>"
            "<h3>計画ごとの Task の完了率</h3>" + _plan_bars(d.plans) + _src(f"{PLANS_DIR}/*.md")
            + "<h3>週ごとのコミット数（直近 12 週・月曜始まり）</h3>" + _weekly_bars(d.weekly) + _src("git log")
            + "<h3>直近のコミット</h3>" + _commit_table(d) + _src("git log")
            + "<h3>設計レビューの結果</h3>" + _review_results(d)
            + _src(f"{REVIEWS_DIR}/**/*.review.csv", "scripts/quality-gate/evaluate.py")
            + "</section>")


def _open_tasks(d: Dashboard) -> str:
    rows = [f"<tr><td>{_e(p.title)}</td><td>Task {t.number}: {_e(t.title)}</td><td>{t.state}</td>"
            f"<td class=num>{t.done} / {t.total}</td></tr>"
            for p in _plans_ok(d) for t in p.tasks if t.state != "完了"]
    if not rows:
        return NO_DATA
    return _table(["計画", "Task", "状態", "チェック済みの Step"], rows, (3,))


def _status_bars(d: Dashboard) -> str:
    docs = [r for r in d.reviews if sum(r.by_status.values())]
    if not docs:
        return NO_DATA
    label_w, bar_w, row_h = 260, 520, 30
    legend = "".join(f'<li><i class="{cls}"></i>{code}（{_e(ja)}）</li>' for code, ja, cls in REVIEW_STATUS_ORDER)
    parts = [f'<ul class="legend">{legend}</ul>',
             _svg_open(label_w + bar_w + 70, row_h * len(docs) + 4, "指摘の状態の内訳")]
    for i, r in enumerate(docs):
        y, total, x = i * row_h + 4, sum(r.by_status.values()), label_w
        parts.append(f'<text x="0" y="{y + 15}">{_e(r.document)}</text>')
        for code, ja, cls in REVIEW_STATUS_ORDER:
            n = r.by_status.get(code, 0)
            if n:
                w = bar_w * n / total
                parts.append(f'<rect class="{cls}" x="{x:.1f}" y="{y + 3}" width="{w:.1f}" height="16">'
                             f"<title>{code}（{_e(ja)}）: {n} 件</title></rect>")
                x += w
        parts.append(f'<text x="{label_w + bar_w + 8}" y="{y + 15}">計 {total}</text>')
    parts.append("</svg>")
    codes = [c for c, _, _ in REVIEW_STATUS_ORDER]
    codes += sorted({c for r in docs for c in r.by_status} - set(codes))
    rows = [f"<tr><td>{_e(r.document)}</td>" + "".join(f"<td class=num>{r.by_status.get(c, 0)}</td>" for c in codes)
            + "</tr>" for r in docs]
    return "".join(parts) + _table(["文書", *codes], rows, tuple(range(1, len(codes) + 1)))


def _severity_table(d: Dashboard) -> str:
    if not d.reviews:
        return NO_DATA
    sevs = list(SEVERITY_ORDER) + sorted({s for r in d.reviews for s in r.unresolved_by_severity} - set(SEVERITY_ORDER))
    rows = [f"<tr><td>{_e(r.document)}</td>" + "".join(
        f"<td class=num>{r.unresolved_by_severity.get(s, 0)}</td>" for s in sevs) + "</tr>" for r in d.reviews]
    return _table(["文書", *sevs], rows, tuple(range(1, len(sevs) + 1)))


def _issues(d: Dashboard) -> str:
    return ("<section><h2>課題</h2>"
            "<h3>未完了の Task</h3>" + _open_tasks(d) + _src(f"{PLANS_DIR}/*.md")
            + "<h3>指摘の状態の内訳</h3>" + _status_bars(d)
            + "<h3>未解決の指摘（重大度別）</h3>" + _severity_table(d)
            + _src(f"{REVIEWS_DIR}/**/*.review.csv") + "</section>")


def _zone(impact: str, likelihood: str) -> str:
    score = IMPACT_LEVELS.index(impact) + IMPACT_LEVELS.index(likelihood)  # 0 = 高-高
    return "z-hi" if score <= 1 else ("z-mid" if score == 2 else "z-lo")


def _risk_matrix(d: Dashboard) -> str:
    risks = _open_risks(d)
    head = "".join(f"<th>{lv}</th>" for lv in IMPACT_LEVELS)
    rows = []
    for imp in IMPACT_LEVELS:
        cells = []
        for lik in IMPACT_LEVELS:
            n = sum(1 for r in risks if r.impact == imp and r.likelihood == lik)
            cls = f"{_zone(imp, lik)}{' has' if n else ''}"
            cells.append(f'<td class="{cls}" data-cell="{imp}-{lik}">{n}</td>')
        rows.append(f"<tr><th>{imp}</th>{''.join(cells)}</tr>")
    return (f'<table class="matrix"><thead><tr><th>影響度 ＼ 起こりやすさ</th>{head}</tr></thead>'
            f"<tbody>{''.join(rows)}</tbody></table>"
            '<p class="src">未解消（監視中・対策中）のリスクの件数</p>')


def _risk_rows(risks: list[Risk]) -> str:
    ordered = sorted(risks, key=lambda r: (r.status == "解消", IMPACT_LEVELS.index(r.impact)
                                           if r.impact in IMPACT_LEVELS else 9))
    rows = [f'<tr{" class=resolved" if r.status == "解消" else ""}><td>{_e(r.id)}</td><td>{_e(r.title)}</td>'
            f"<td>{_e(r.impact)}</td><td>{_e(r.likelihood)}</td><td>{_e(r.status)}</td>"
            f"<td>{_e(r.countermeasure or '—')}</td><td>{_e(r.updated or '—')}</td></tr>" for r in ordered]
    return _table(["ID", "リスク", "影響度", "起こりやすさ", "状態", "対策", "更新日"], rows)


def _risk_list(d: Dashboard) -> str:
    risks = d.status.risks
    if not risks:
        return NO_DATA
    out = []
    for g in d.status.goals:
        mine = [r for r in risks if r.goal == g.id]
        if mine:
            out.append(f"<h4>{_e(g.id)}: {_e(g.title)}</h4>" + _risk_rows(mine))
    known = {g.id for g in d.status.goals}
    orphan = [r for r in risks if r.goal not in known]
    if orphan:
        out.append("<h4>目的が台帳にないもの</h4>" + _risk_rows(orphan))
    return "".join(out)


def _review_risks(d: Dashboard) -> str:
    rows = [f"<tr><td>{_e(r.document)}</td><td>{_e(x.get('review_id'))}</td><td>{_e(x.get('severity'))}</td>"
            f"<td>{_e(x.get('status'))}</td><td>{_e(x.get('issue'))}</td></tr>"
            for r in d.reviews for x in r.review_risks]
    if not rows:
        return NO_DATA
    return _table(["文書", "ID", "重大度", "状態", "指摘"], rows)


def _risks(d: Dashboard) -> str:
    if not d.status.exists:
        ledger = (f'<p class="empty">データなし。台帳 <code>{STATUS_FILE}</code> がありません。</p>')
    elif not d.status.risks:
        ledger = f'<p class="empty">{NO_RISK_DATA}</p>'
    else:
        ledger = ("<h3>影響度 × 起こりやすさ</h3>" + _risk_matrix(d)
                  + "<h3>目的ごとのリスク</h3>" + _risk_list(d))
    return ("<section><h2>リスク</h2>" + ledger + _src(STATUS_FILE)
            + "<h3>設計レビューから</h3>"
            '<p class="src">受容したリスク（ACCEPTED_RISK）と、未解決の Critical / High の指摘</p>'
            + _review_risks(d) + _src(f"{REVIEWS_DIR}/**/*.review.csv") + "</section>")


def render(d: Dashboard, today: date) -> str:
    body = (_header(d) + _warnings(d) + _goals(d, today) + _summary(d)
            + _achievements(d) + _issues(d) + _risks(d))
    return ('<!doctype html><html lang="ja"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="color-scheme" content="light dark">'
            f"<title>{_e(d.project)} 進捗ダッシュボード</title><style>{CSS}</style></head>"
            f"<body><main>{body}</main></body></html>\n")
