#!/usr/bin/env python3
"""Collects dashboard inputs. Pure data in, plain dataclasses out (no HTML here)."""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
for _d in (_SCRIPTS, _SCRIPTS / "quality-gate"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

from simple_yaml import load_simple_yaml  # noqa: E402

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
        goals.append(Goal(gid, title, _text(item.get("due"))))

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
        r = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, timeout=30)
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
            plans.append(Plan(rel, f.name, [], 0))
            continue
        title, tasks = parse_plan(text)
        plans.append(Plan(rel, title or f.name, tasks, plan_stale_commits(root, rel, text)))
    return plans
