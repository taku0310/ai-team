#!/usr/bin/env python3
"""CI: every JSON under .claude/ and every YAML under config/ and .claude/ must load. Exit 1 on any failure.
Skips .claude/worktrees/ (other git worktrees) and anything under node_modules.

Also checks two cross-file values:
- config/document-types/*.yaml skip_close_conditions: only conditions the Quality Gate allows to skip
- config/projects/*.yaml documents: every value is an existing document_type
- config/projects/*.yaml quality: the shape scripts/quality/check_layers.py reads
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "quality-gate"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "quality"))
from simple_yaml import load_simple_yaml  # noqa: E402
from evaluate import SKIPPABLE_CONDITIONS  # noqa: E402
from check_layers import quality_errors  # noqa: E402


def _skipped(root: Path, path: Path) -> bool:
    """Git worktrees under .claude/worktrees/ and anything under node_modules are not this repo's config."""
    parts = path.relative_to(root).parts
    return "node_modules" in parts or parts[:2] == (".claude", "worktrees")


def _quality_errors(rel: str, quality: object) -> list[str]:
    """quality: の形。検査そのものは scripts/quality/check_layers.py の quality_errors（同じ決まりを2か所に書かない）。"""
    return [f"{rel}: {e}" for e in quality_errors(quality)]


def _cross_checks(root: Path, loaded: dict[Path, dict]) -> list[str]:
    errors: list[str] = []
    types_dir = root / "config" / "document-types"
    types = set()
    for path, data in loaded.items():
        if path.parent != types_dir:
            continue
        types.add(data.get("document_type"))
        skip = data.get("skip_close_conditions")
        if skip is None:
            continue
        if not isinstance(skip, list):
            errors.append(f"{path.relative_to(root)}: skip_close_conditions はリストで書く")
            continue
        bad = sorted(str(s) for s in skip if s not in SKIPPABLE_CONDITIONS)
        if bad:
            errors.append(f"{path.relative_to(root)}: skip_close_conditions に外せない条件 {bad}"
                          f"（外せるのは {sorted(SKIPPABLE_CONDITIONS)}）")
    for path, data in loaded.items():
        if path.parent == root / "config" / "projects" and "quality" in data:
            errors.extend(_quality_errors(str(path.relative_to(root)), data["quality"]))
    for path, data in loaded.items():
        if path.parent != root / "config" / "projects" or "documents" not in data:
            continue
        docs = data.get("documents")
        if not isinstance(docs, dict):
            errors.append(f"{path.relative_to(root)}: documents は「文書ファイル名: 文書種別」の対応で書く")
            continue
        for doc, dtype in docs.items():
            if dtype not in types:
                errors.append(f"{path.relative_to(root)}: documents の {doc} の文書種別 {dtype} がありません")
    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    root = parser.parse_args(argv).root
    errors: list[str] = []
    checked = 0
    loaded: dict[Path, dict] = {}
    for path in sorted(p for p in (root / ".claude").rglob("*.json") if not _skipped(root, p)):
        checked += 1
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"{path.relative_to(root)}: {e}")
    for base in (root / "config", root / ".claude"):
        for path in sorted(p for ext in ("*.yaml", "*.yml") for p in base.rglob(ext)
                           if not _skipped(root, p)):
            checked += 1
            try:
                data = load_simple_yaml(path)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{path.relative_to(root)}: {e}")
            else:
                if isinstance(data, dict):
                    loaded[path] = data
    cross = _cross_checks(root, loaded)
    errors.extend(cross)
    checked += len(cross)
    for e in errors:
        print(f"NG  {e}")
    print(f"{checked - len(errors)}/{checked} config files OK")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
