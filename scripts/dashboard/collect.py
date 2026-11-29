#!/usr/bin/env python3
"""Collects dashboard inputs. Pure data in, plain dataclasses out (no HTML here)."""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
for _d in (_SCRIPTS, _SCRIPTS / "quality-gate"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

from simple_yaml import load_simple_yaml  # noqa: E402
from qframework import (  # noqa: E402
    REVIEW_CSV_COLUMNS, TRACEABILITY_CSV_COLUMNS, VALID_SEVERITIES, VALID_STATUSES,
    SchemaViolation, read_csv_strict,
)
from evaluate import SKIPPABLE_CONDITIONS, evaluate, skip_conditions_for  # noqa: E402

IMPACT_LEVELS = ("高", "中", "低")
RISK_STATUSES = ("監視中", "対策中", "解消")


@dataclass
class Goal:
    id: str
    title: str
    due: str | None


@dataclass
class Risk:
    id: str
    goal: str
    title: str
    impact: str
    likelihood: str
    countermeasure: str
    status: str
    updated: str | None


@dataclass
class StatusData:
    exists: bool
    project: str | None
    updated: str | None
    goals: list[Goal] = field(default_factory=list)
    risks: list[Risk] = field(default_factory=list)


def _text(value) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _items(raw, key: str, warnings: list[str]) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        warnings.append(f"台帳の {key} は一覧で書いてください。")
        return []
    out = []
    for i, item in enumerate(raw, 1):
        if isinstance(item, dict):
            out.append(item)
        else:
            warnings.append(f"台帳の {key} の {i} 件目が項目の組になっていません。")
    return out


def _warn_duplicates(ids: list[str], kind: str, warnings: list[str]) -> None:
    seen: set[str] = set()
    reported: set[str] = set()
    for i in ids:
        if i in seen and i not in reported:
            warnings.append(f"{kind} ID {i} が重複しています。")
            reported.add(i)
        seen.add(i)


def load_status(path: Path) -> tuple[StatusData, list[str]]:
    path = Path(path)
    if not path.is_file():
        return StatusData(False, None, None), []
    try:
        raw = load_simple_yaml(path)
    except Exception as e:  # noqa: BLE001 - any parse failure becomes a warning
        return StatusData(True, None, None), [f"台帳 {path.name} を読み込めません: {e}"]
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        return StatusData(True, None, None), [f"台帳 {path.name} の最上位が項目の組になっていません。"]

    warnings: list[str] = []
    goals: list[Goal] = []
    for item in _items(raw.get("goals"), "goals", warnings):
        gid, title = _text(item.get("id")), _text(item.get("title"))
        label = gid or "(id なし)"
        for name, val in (("id", gid), ("title", title)):
            if val is None:
                warnings.append(f"目的 {label} に必須の項目 {name} がありません。")
        if gid is None or title is None:
            continue
        due = _text(item.get("due"))
        if due is not None:
            try:
                date.fromisoformat(due)
            except ValueError:
                warnings.append(f"{gid}: 期限 due の書き方が読めません（YYYY-MM-DD）")
        goals.append(Goal(gid, title, due))

    _warn_duplicates([g.id for g in goals], "目的", warnings)
    goal_ids = {g.id for g in goals}
    risks: list[Risk] = []
    for item in _items(raw.get("risks"), "risks", warnings):
        vals = {k: _text(item.get(k)) for k in ("id", "goal", "title", "impact", "likelihood", "status")}
        label = vals["id"] or "(id なし)"
        missing = [k for k, v in vals.items() if v is None]
        for k in missing:
            warnings.append(f"リスク {label} に必須の項目 {k} がありません。")
        if vals["goal"] and vals["goal"] not in goal_ids:
            warnings.append(f"リスク {label} の goal {vals['goal']} に対応する目的がありません。")
        if vals["impact"] and vals["impact"] not in IMPACT_LEVELS:
            warnings.append(f"リスク {label} の impact {vals['impact']} は {' / '.join(IMPACT_LEVELS)} のどれかにしてください。")
        if vals["likelihood"] and vals["likelihood"] not in IMPACT_LEVELS:
            warnings.append(f"リスク {label} の likelihood {vals['likelihood']} は {' / '.join(IMPACT_LEVELS)} のどれかにしてください。")
        if vals["status"] and vals["status"] not in RISK_STATUSES:
            warnings.append(f"リスク {label} の status {vals['status']} は {' / '.join(RISK_STATUSES)} のどれかにしてください。")
        if missing:
            continue
        risks.append(Risk(
            id=vals["id"], goal=vals["goal"], title=vals["title"], impact=vals["impact"],
            likelihood=vals["likelihood"], countermeasure=_text(item.get("countermeasure")) or "",
            status=vals["status"], updated=_text(item.get("updated")),
        ))
    _warn_duplicates([r.id for r in risks], "リスク", warnings)
    return StatusData(True, _text(raw.get("project")), _text(raw.get("updated")), goals, risks), warnings


# --- plans -----------------------------------------------------------------

_TASK_RE = re.compile(r"^###\s+Task\s+(\d+):\s*(.+)$")
_CHECK_RE = re.compile(r"^\s*- \[([ xX])\]")
_H1_RE = re.compile(r"^#\s+(.+)$")
PLANS_DIR = "docs/superpowers/plans"


@dataclass
class PlanTask:
    number: int
    title: str
    done: int
    total: int

    @property
    def state(self) -> str:
        if self.total > 0 and self.done == self.total:
            return "完了"
        if self.done > 0:
            return "進行中"
        return "未着手"


@dataclass
class Plan:
    path: str
    title: str
    tasks: list[PlanTask]
    stale_commits: int
    read_error: bool = False


def parse_plan(text: str) -> tuple[str | None, list[PlanTask]]:
    title: str | None = None
    tasks: list[PlanTask] = []
    for line in text.splitlines():
        if title is None:
            m = _H1_RE.match(line)
            if m:
                title = m.group(1).strip()
                continue
        m = _TASK_RE.match(line)
        if m:
            tasks.append(PlanTask(int(m.group(1)), m.group(2).strip(), 0, 0))
            continue
        m = _CHECK_RE.match(line)
        if m and tasks:
            tasks[-1].total += 1
            if m.group(1) in "xX":
                tasks[-1].done += 1
    return title, tasks


def _git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def plan_stale_commits(root: Path, rel_path: str, text: str) -> int:
    """Commits touching files the plan mentions since the plan was last committed."""
    _, tasks = parse_plan(text)
    if not any(t.total == 0 or t.done < t.total for t in tasks):
        return 0
    sha = (_git(root, "log", "-1", "--format=%H", "--", rel_path) or "").strip()
    if not sha:
        return 0
    tracked_out = _git(root, "ls-files", "-z")
    if tracked_out is None:
        return 0
    tracked = set(tracked_out.split("\0"))
    files = sorted({c.strip() for c in re.findall(r"`([^`\n]+)`", text)} & tracked - {rel_path})
    if not files:
        return 0
    out = _git(root, "rev-list", "--count", f"{sha}..HEAD", "--", *files)
    try:
        return int((out or "0").strip())
    except ValueError:
        return 0


def collect_plans(root: Path) -> list[Plan]:
    root = Path(root)
    plans: list[Plan] = []
    for f in sorted((root / PLANS_DIR).glob("*.md")):
        if not f.is_file():
            continue
        rel = f"{PLANS_DIR}/{f.name}"
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            plans.append(Plan(rel, f.name, [], 0, read_error=True))
            continue
        title, tasks = parse_plan(text)
        plans.append(Plan(rel, title or f.name, tasks, plan_stale_commits(root, rel, text)))
    return plans


# --- commits, reviews, whole dashboard ---------------------------------------

UNRESOLVED_STATUSES = ("OPEN", "FIX_APPLIED", "DISPUTED", "BLOCKED_HUMAN")
GATE_PASS_EXCEPT_LEDGER = "条件6以外は合格（台帳の転記は未確認）"
GATE_FAIL = "不合格"
GATE_UNKNOWN = "判定できず"
_LEDGER_REASON_PREFIX = "ledger transcription (condition 6)"
REVIEWS_DIR = "reviews"
TRACEABILITY_DIR = "traceability"


@dataclass
class Commit:
    sha: str
    date: str
    subject: str


@dataclass
class ReviewDoc:
    csv_path: str
    project: str | None
    document: str
    by_status: dict[str, int]
    unresolved_by_severity: dict[str, int]
    gate: str
    gate_reasons: list[str]
    review_risks: list[dict[str, str]]


@dataclass
class Dashboard:
    project: str
    generated_at: str
    last_commit: Commit | None
    warnings: list[str]
    status: StatusData
    plans: list[Plan]
    commits: list[Commit]
    weekly: list[tuple[str, int]]
    reviews: list[ReviewDoc]


def collect_commits(root: Path) -> tuple[list[Commit], list[str]]:
    out = _git(Path(root), "log", "--format=%h%x09%as%x09%s")
    if out is None:
        # Distinguish "no commits yet" from "not a git repository / git failed".
        if _git(Path(root), "rev-parse", "--git-dir") is not None:
            return [], []
        return [], ["git の履歴を読み込めませんでした（git リポジトリではない可能性があります）。"]
    commits = []
    for line in out.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3:
            commits.append(Commit(parts[0], parts[1], parts[2]))
    return commits, []


def weekly_counts(commits: list[Commit], today: date, weeks: int = 12) -> list[tuple[str, int]]:
    this_monday = today - timedelta(days=today.weekday())
    starts = [this_monday - timedelta(weeks=n) for n in range(weeks - 1, -1, -1)]
    counts = {s.isoformat(): 0 for s in starts}
    for c in commits:
        try:
            d = date.fromisoformat(c.date)
        except ValueError:
            continue
        key = (d - timedelta(days=d.weekday())).isoformat()
        if key in counts:
            counts[key] += 1
    return [(s.isoformat(), counts[s.isoformat()]) for s in starts]


def _first_line(e: BaseException) -> str:
    return (str(e).splitlines() or [type(e).__name__])[0]


def _review_doc(root: Path, csv_path: Path, all_rows: list[dict[str, str]]) -> tuple[ReviewDoc, list[str]]:
    rel = csv_path.relative_to(root / REVIEWS_DIR)
    csv_rel = csv_path.relative_to(root).as_posix()
    project = rel.parts[0] if len(rel.parts) > 1 else None
    document = csv_path.name[: -len(".review.csv")] + ".md"
    # One CSV file is one document: every row is counted. Only the gate uses the document filter.
    rows = [r for r in all_rows if r["document"] == document]
    warnings: list[str] = []
    other = len(all_rows) - len(rows)
    if other:
        warnings.append(f"{csv_rel}: document 列が {document} でない {other} 行があります"
                        "（指摘の件数には含め、Quality Gate の判定からは外しました）")
    for column, valid, label in (("status", VALID_STATUSES, "状態"), ("severity", VALID_SEVERITIES, "重大度")):
        bad = [r[column] for r in all_rows if r[column] not in valid]
        if bad:
            warnings.append(f"{csv_rel}: {label}が不明な行 {len(bad)} 件（例: {bad[0]}）")

    by_status: dict[str, int] = {}
    unresolved: dict[str, int] = {}
    for r in all_rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
        if r["status"] in UNRESOLVED_STATUSES:
            unresolved[r["severity"]] = unresolved.get(r["severity"], 0) + 1
    risks = [
        r for r in all_rows
        if r["status"] == "ACCEPTED_RISK"
        or (r["status"] in UNRESOLVED_STATUSES and r["severity"] in ("Critical", "High"))
    ]

    gate, reasons = GATE_UNKNOWN, []
    trace_path = root / TRACEABILITY_DIR / f"{project}.csv" if project else None
    if trace_path is not None and trace_path.is_file():
        trace_rows = None
        try:
            trace_rows = read_csv_strict(trace_path, TRACEABILITY_CSV_COLUMNS)
        except (SchemaViolation, OSError, UnicodeDecodeError) as e:
            warnings.append(f"{trace_path.relative_to(root).as_posix()}: traceability を読み込めませんでした: {_first_line(e)}")
        if trace_rows is not None:
            if not rows:
                reasons = [f"レビュー CSV に {document} の指摘行がありません"]
            elif not trace_rows:
                reasons = ["traceability に行がありません"]
            else:
                skip, skip_warning = _skip_conditions(root, project, document)
                if skip_warning:
                    warnings.append(skip_warning)
                _, failures = evaluate(rows, trace_rows, None, skip)
                reasons = [f for f in failures if not f.startswith(_LEDGER_REASON_PREFIX)]
                gate = GATE_FAIL if reasons else GATE_PASS_EXCEPT_LEDGER
    elif not rows:
        reasons = [f"レビュー CSV に {document} の指摘行がありません",
                   f"{TRACEABILITY_DIR}/{project}.csv がありません" if project
                   else "プロジェクトのフォルダ配下にないため traceability を特定できません"]
    return ReviewDoc(csv_rel, project, document,
                     by_status, unresolved, gate, reasons, risks), warnings


def _skip_conditions(root: Path, project: str | None, document: str) -> tuple[set[str], str | None]:
    """Conditions the document's type skips, via config/projects/<project>.yaml documents:."""
    if not project:
        return set(), None
    config = root / "config" / "projects" / f"{project}.yaml"
    if not config.is_file():
        return set(), None
    try:
        documents = load_simple_yaml(config).get("documents") or {}
        if not isinstance(documents, dict):
            raise ValueError("documents は「文書ファイル名: 文書種別」の対応で書く")
        document_type = documents.get(document)
        if not document_type:
            return set(), None
        skip = skip_conditions_for(root, str(document_type))
        if skip - SKIPPABLE_CONDITIONS:
            raise ValueError(f"外せない条件があります: {sorted(skip - SKIPPABLE_CONDITIONS)}")
        return skip, None
    except Exception as e:  # noqa: BLE001  (a broken config must not stop the dashboard)
        rel = config.relative_to(root).as_posix()
        return set(), f"{rel}: {document} の文書種別を使えませんでした（Quality Gate は全条件で判定）: {_first_line(e)}"


def collect_reviews(root: Path) -> tuple[list[ReviewDoc], list[str]]:
    root = Path(root)
    docs: list[ReviewDoc] = []
    warnings: list[str] = []
    for f in sorted((root / REVIEWS_DIR).glob("**/*.review.csv")):
        rel = f.relative_to(root).as_posix()
        try:
            rows = read_csv_strict(f, REVIEW_CSV_COLUMNS)
        except (SchemaViolation, OSError, UnicodeDecodeError) as e:
            warnings.append(f"{rel}: 読み込めませんでした（{_first_line(e)}）")
            continue
        doc, doc_warnings = _review_doc(root, f, rows)
        docs.append(doc)
        warnings += doc_warnings
    return docs, warnings


def collect(root: Path, now: datetime) -> Dashboard:
    root = Path(root)
    status, warnings = load_status(root / "docs" / "status" / "status.yaml")
    commits, commit_warnings = collect_commits(root)
    warnings = warnings + commit_warnings
    plans = collect_plans(root)
    for p in plans:
        if p.read_error:
            warnings.append(f"{p.path}: 読み込めませんでした")
        elif p.stale_commits > 0:
            warnings.append(f"{p.path}: チェックが古い可能性あり（その後のコミット {p.stale_commits} 件）")
    reviews, review_warnings = collect_reviews(root)
    warnings += review_warnings
    return Dashboard(
        project=status.project or root.resolve().name,
        generated_at=now.strftime("%Y-%m-%d %H:%M"),
        last_commit=commits[0] if commits else None,
        warnings=warnings,
        status=status,
        plans=plans,
        commits=commits,
        weekly=weekly_counts(commits, now.date()),
        reviews=reviews,
    )
