#!/usr/bin/env python3
"""品質のルール集（.claude/skills/quality-rules/rules.yaml）の形と言葉を検査する。

    python3 scripts/quality/check_rules.py [--rules <path>]

どのルールにも id・area・rule・check・basis があり、id が形式どおりで重複せず、
area と check が決まった値で、rule に判定できない言葉が入っていないことを確かめる。
fallback（lint で拾えない言語での確かめ方）は check: machine のルールにだけ書け、ai か human。
違反があれば 1 つずつ「NG  <理由>」と出して終了コード 1。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simple_yaml import load_simple_yaml  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RULES = REPO_ROOT / ".claude" / "skills" / "quality-rules" / "rules.yaml"

FIELDS = ["id", "area", "rule", "check", "basis"]
AREAS = {"code", "test_spec", "review"}
CHECKS = {"machine", "ai", "human"}
FALLBACKS = {"ai", "human"}
PREFIXES = ["FUN", "REL", "SEC", "PRF", "MNT", "OPS", "USE", "REV", "TST"]
ID_PATTERN = re.compile(r"^QR-(" + "|".join(PREFIXES) + r")-\d{2}$")
VAGUE_WORDS = ["適切に", "十分に", "なるべく", "できるだけ", "必要に応じて"]


def load_rules(path: Path) -> list[dict]:
    data = load_simple_yaml(path)
    rules = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(rules, list):
        raise ValueError("rules: のリストがありません")
    return rules


def rule_errors(rules: list[dict]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, r in enumerate(rules, 1):
        if not isinstance(r, dict):
            errors.append(f"{i} 件目: ルールは「キー: 値」の組で書く")
            continue
        name = str(r.get("id") or f"{i} 件目")
        missing = [f for f in FIELDS if not r.get(f)]
        if missing:
            errors.append(f"{name}: {', '.join(missing)} がない")
        rid = r.get("id")
        if rid:
            if not ID_PATTERN.match(str(rid)):
                errors.append(f"{name}: id は QR-<{'|'.join(PREFIXES)}>-<2桁> の形で書く")
            elif rid in seen:
                errors.append(f"{name}: id が重複している")
            seen.add(rid)
        if r.get("area") and r["area"] not in AREAS:
            errors.append(f"{name}: area は {sorted(AREAS)} のどれか（{r['area']}）")
        if r.get("check") and r["check"] not in CHECKS:
            errors.append(f"{name}: check は {sorted(CHECKS)} のどれか（{r['check']}）")
        if "fallback" in r:
            if r.get("check") != "machine":
                errors.append(f"{name}: fallback は check: machine のルールにだけ書く")
            elif r["fallback"] not in FALLBACKS:
                errors.append(f"{name}: fallback は {sorted(FALLBACKS)} のどれか（{r['fallback']}）")
        text = str(r.get("rule") or "")
        vague = [w for w in VAGUE_WORDS if w in text]
        if vague:
            errors.append(f"{name}: 判定できない言葉 {vague} を使わず、確かめられる形で書く")
    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES)
    path = parser.parse_args(argv).rules
    try:
        rules = load_rules(path)
    except Exception as e:  # noqa: BLE001 — 読めない理由をそのまま出して落とす
        print(f"NG  {path}: {e}")
        return 1
    errors = rule_errors(rules)
    for e in errors:
        print(f"NG  {e}")
    if errors:
        return 1
    print(f"{len(rules)} 件のルール OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
