#!/usr/bin/env python3
"""Check a /verify record (docs/verification/<YYYY-MM-DD>-<name>.md).

The record's first Markdown table must have exactly these columns:

    | 対象 | 状態 | 照合で直したこと | 人に見てほしい点 |

and each 状態 is 未確認 or 確認済み（YYYY-MM-DD） (full- or half-width parentheses).
Text outside the table is free.

    python3 scripts/verification/check_record.py <record>                 # 0: all confirmed, 1: some 未確認, 2: format error
    python3 scripts/verification/check_record.py <record> --format-only   # 0 unless the format is broken (used by the hook)
"""
from __future__ import annotations

import datetime
import re
import sys
from pathlib import Path
from typing import NamedTuple

HEADER = ["対象", "状態", "照合で直したこと", "人に見てほしい点"]
UNCONFIRMED = "未確認"
CONFIRMED = re.compile(r"^確認済み[（(](\d{4}-\d{2}-\d{2})[)）]$")
SEPARATOR_CELL = re.compile(r"^:?-{3,}:?$")


class RecordError(ValueError):
    pass


class Row(NamedTuple):
    target: str
    status: str
    confirmed: bool


def _cells(line: str) -> list[str]:
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|", body)]


def _first_table(text: str) -> list[str]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("|"):
            table = []
            for rest in lines[i:]:
                if not rest.strip().startswith("|"):
                    break
                table.append(rest)
            return table
    return []


def _status(value: str, line_no: int) -> bool:
    if value == UNCONFIRMED:
        return False
    m = CONFIRMED.match(value)
    if not m:
        raise RecordError(f"表の{line_no}行目: 状態「{value}」は「未確認」か「確認済み（YYYY-MM-DD）」にしてください")
    try:
        datetime.date.fromisoformat(m.group(1))
    except ValueError:
        raise RecordError(f"表の{line_no}行目: 日付「{m.group(1)}」がありえない日付です") from None
    return True


def parse_record(text: str) -> list[Row]:
    table = _first_table(text)
    if not table:
        raise RecordError("照合の表がありません")
    if _cells(table[0]) != HEADER:
        raise RecordError("表のヘッダーは「| " + " | ".join(HEADER) + " |」にしてください")
    if len(table) < 2 or not all(SEPARATOR_CELL.match(c) for c in _cells(table[1])):
        raise RecordError("表の2行目は区切り行（|---|---|---|---|）にしてください")
    rows: list[Row] = []
    seen: set[str] = set()
    for n, line in enumerate(table[2:], start=1):
        cells = _cells(line)
        if len(cells) != len(HEADER):
            raise RecordError(f"表の{n}行目: 列が{len(cells)}個あります（{len(HEADER)}個にしてください。セルの中の | は \\| と書く）")
        target, status = cells[0], cells[1]
        if not target:
            raise RecordError(f"表の{n}行目: 対象が空です")
        if target in seen:
            raise RecordError(f"表の{n}行目: 対象「{target}」が2回出てきます")
        seen.add(target)
        rows.append(Row(target, status, _status(status, n)))
    if not rows:
        raise RecordError("表に対象の行がありません")
    return rows


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    format_only = "--format-only" in argv
    if len(args) != 1:
        print("使い方: check_record.py <記録> [--format-only]")
        return 2
    path = Path(args[0])
    try:
        rows = parse_record(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        print(f"{path}: 読めません: {e}")
        return 2
    except RecordError as e:
        print(f"{path}: {e}")
        return 2
    if format_only:
        return 0
    pending = [r.target for r in rows if not r.confirmed]
    if pending:
        print(f"{path}: 未確認が{len(pending)}件あります（ユーザーが「確認した」と言った行だけ確認済みにする）:")
        for t in pending:
            print(f"- {t}")
        return 1
    print(f"{path}: {len(rows)}件すべて確認済み")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
