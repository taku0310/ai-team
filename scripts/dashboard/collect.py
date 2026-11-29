#!/usr/bin/env python3
"""Collects dashboard inputs. Pure data in, plain dataclasses out (no HTML here)."""
from __future__ import annotations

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
