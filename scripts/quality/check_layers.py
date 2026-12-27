#!/usr/bin/env python3
"""層の向きを検査する: 下の層のファイルが上の層を使っていたら落とす。

    python3 scripts/quality/check_layers.py [--root <dir>]

config/projects/*.yaml のうち quality.layers があるものをすべて見る。どれにもなければ
何もせず終了コード 0。層は quality.layers.order に上から順に書き、各層のフォルダは
quality.layers.paths に書く。ある層のファイルは、自分の層と、それより下の層だけを使える。

読む import:
  Python   import a.b / from a.b import c / from . import x
  TS・JS   import ... from '...' / export ... from '...' / import('...') / require('...')（. で始まるものだけ）
  C・C++   #include "..."（<...> は見ない）
リポジトリ内に見つからない import（外部のパッケージなど）と、どの層にも入らないファイルは見ない。
コメント（Python は docstring も）の中の import は読まない。文字列の中の import('...') と、C の #if 0 の中は読んでしまう。
層のフォルダの下でも、node_modules・.git・.venv・venv・__pycache__・dist・build は読まない。
quality: の形が崩れていれば、import を読む前に「設定: ...」として理由を出す。
"""
from __future__ import annotations

import argparse
import os
import posixpath
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simple_yaml import load_simple_yaml  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

KINDS = {".py": "py",
         ".ts": "js", ".tsx": "js", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
         ".c": "c", ".h": "c", ".cc": "c", ".cpp": "c", ".hpp": "c"}

PY_IMPORT = re.compile(r"^\s*import\s+([\w.]+(?:\s+as\s+\w+)?(?:\s*,\s*[\w.]+(?:\s+as\s+\w+)?)*)")
PY_FROM = re.compile(r"^\s*from\s+(\.*[\w.]*)\s+import\s+\(?\s*([^#]*)")
# TS・JS は文が複数行にまたがる（import {\n  x,\n} from '...'）ので、本文全体に当てる。
JS_FROM = re.compile(r"^[ \t]*(?:import|export)\b[^'\";]*?\bfrom\s+['\"]([^'\"]+)['\"]", re.M)
JS_BARE = re.compile(r"^[ \t]*import\s+['\"]([^'\"]+)['\"]", re.M)
JS_CALL = re.compile(r"\b(?:import|require)\(\s*['\"]([^'\"]+)['\"]\s*\)")
C_INCLUDE = re.compile(r'^\s*#\s*include\s+"([^"]+)"')
# 層のフォルダの下でも読まないフォルダ（依存パッケージ、仮想環境、ビルドの出力、git）。
SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "__pycache__", "dist", "build"}
JS_SUFFIXES = ["", ".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.js"]


def clean_prefix(prefix: str) -> str | None:
    """層のフォルダの書き方をそろえる（./src/app/ → src/app）。リポジトリの外を指すものは None。"""
    text = str(prefix).strip()
    p = posixpath.normpath(text)
    if text.startswith("/") or p in (".", "..") or p.startswith("../"):
        return None
    return p


def layer_of(rel_path: str, paths: dict[str, list[str]]) -> str | None:
    """rel_path が入る層。パスの区切りで前方一致し、複数に当たれば最も長いもの。"""
    best, best_len = None, -1
    for layer, prefixes in paths.items():
        for prefix in prefixes:
            p = clean_prefix(prefix)
            if p is None:
                continue
            if (rel_path == p or rel_path.startswith(p + "/")) and len(p) > best_len:
                best, best_len = layer, len(p)
    return best


def _str_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) and v for v in value)


def quality_errors(quality: object) -> list[str]:
    """quality: の形の誤り（targets・import_roots は文字列のリスト、layers は order と paths）。
    scripts/ci/validate_configs.py もこれを使う。"""
    if not isinstance(quality, dict):
        return ["quality は「キー: 値」の組で書く"]
    errors: list[str] = []
    for key in ("targets", "import_roots"):
        if key in quality and not _str_list(quality[key]):
            errors.append(f"quality.{key} は文字列のリストで書く")
    if "thresholds" in quality and not isinstance(quality["thresholds"], dict):
        errors.append("quality.thresholds は「名前: 値」の組で書く")
    if "layers" not in quality:
        return errors
    layers = quality["layers"]
    if not isinstance(layers, dict):
        return errors + ["quality.layers は order と paths で書く"]
    order = layers.get("order")
    if not _str_list(order):
        errors.append("quality.layers.order は層の名前のリストで書く（上の層から順に）")
        order = []
    paths = layers.get("paths")
    if not isinstance(paths, dict):
        return errors + ["quality.layers.paths は「層の名前: フォルダのリスト」で書く"]
    for name, folders in paths.items():
        if order and name not in order:
            errors.append(f"quality.layers.paths の {name} が order にない")
        if not _str_list(folders):
            errors.append(f"quality.layers.paths.{name} はフォルダのリストで書く")
        elif not all(clean_prefix(f) is not None for f in folders):
            errors.append(f"quality.layers.paths.{name} の {', '.join(folders)} は、リポジトリの中の相対パスで書く（. は使えない）")
    return errors


def blank_comments(text: str, kind: str) -> str:
    """コメント（Python は docstring も）を空白にする。改行と文字列はそのまま残すので、行番号は変わらない。"""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if kind == "py" and text.startswith(('"""', "'''"), i):
            end = text.find(text[i:i + 3], i + 3)
            end = n if end < 0 else end + 3
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:end]))
            i = end
        elif (kind == "py" and c == "#") or (kind != "py" and text.startswith("//", i)):
            end = text.find("\n", i)
            end = n if end < 0 else end
            out.append(" " * (end - i))
            i = end
        elif kind != "py" and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:end]))
            i = end
        elif c in "'\"" or (kind == "js" and c == "`"):
            j = i + 1
            while j < n and text[j] != c and not (c != "`" and text[j] == "\n"):
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _is_comment(line: str) -> bool:
    s = line.lstrip()
    return s.startswith(("#", "//", "/*", "*")) and not s.startswith("#include") \
        and not re.match(r"#\s*include", s)


def find_imports(path: Path, text: str) -> list[tuple[int, str, str]]:
    kind = KINDS.get(path.suffix)
    found: list[tuple[int, str, str]] = []
    if kind is None:
        return found
    text = blank_comments(text, kind)
    # TS・JS は下で本文全体に当てる。ここでは Python と C を1行ずつ読む。
    for n, line in enumerate(text.splitlines() if kind != "js" else [], 1):
        if kind == "py":
            if line.lstrip().startswith("#"):
                continue
            m = PY_FROM.match(line)
            if m:
                base = m.group(1)
                names = [x.strip().split()[0] for x in m.group(2).replace(")", "").split(",") if x.strip()]
                for name in names or ["*"]:
                    if name == "*":
                        found.append((n, kind, base))
                    else:
                        sep = "" if base.endswith(".") else "."
                        found.append((n, kind, f"{base}{sep}{name}"))
                continue
            m = PY_IMPORT.match(line)
            if m:
                for part in m.group(1).split(","):
                    found.append((n, kind, part.strip().split()[0]))
        else:
            m = C_INCLUDE.match(line)
            if m:
                found.append((n, kind, m.group(1)))
    if kind == "js":
        lines = text.splitlines()
        hits: dict[tuple[int, str], None] = {}
        for pattern in (JS_FROM, JS_BARE, JS_CALL):
            for m in pattern.finditer(text):
                n = text.count("\n", 0, m.start()) + 1
                if m.group(1).startswith(".") and not _is_comment(lines[n - 1]):
                    hits[(n, m.group(1))] = None
        found = [(n, kind, spec) for n, spec in sorted(hits)]
    return found


def _norm(p: Path) -> Path:
    """".." を畳む（シンボリックリンクはたどらない。root と同じ書き方のままにするため）。"""
    return Path(os.path.normpath(p))


def _first_existing(candidates: list[Path]) -> Path | None:
    for c in candidates:
        if c.exists():
            return c
    return None


def _resolve_py(src: Path, spec: str, root: Path, import_roots: list[str]) -> Path | None:
    dots = len(spec) - len(spec.lstrip("."))
    parts = [p for p in spec[dots:].split(".") if p]
    if dots:
        bases = [_norm(src.parent.joinpath(*([".."] * (dots - 1))))]
    else:
        bases = [_norm(root / r) for r in (import_roots or ["."])]
    for base in bases:
        # from x import y: y がモジュールならそれ、なければ x を見る
        for cut in range(len(parts), -1, -1):
            if cut == 0 and not dots:
                break
            p = base.joinpath(*parts[:cut])
            hit = _first_existing([p.with_suffix(".py") if parts[:cut] else p / "__init__.py",
                                   p / "__init__.py", p if p.is_dir() else p / "__missing__"])
            if hit:
                return _norm(hit)
    return None


def resolve(src: Path, kind: str, spec: str, root: Path, import_roots: list[str]) -> Path | None:
    if kind == "py":
        return _resolve_py(src, spec, root, import_roots)
    if kind == "js":
        base = src.parent / spec
        cands = [Path(str(base) + s) for s in JS_SUFFIXES]
        if spec.endswith(".js"):
            stem = str(base)[:-3]
            cands += [Path(stem + ".ts"), Path(stem + ".tsx")]
        hit = _first_existing([c for c in cands if c.is_file()] or [])
        return _norm(hit) if hit else None
    hit = _first_existing([src.parent / spec, root / spec])
    return _norm(hit) if hit and hit.is_file() else None


def violations(root: Path, quality: dict) -> list[str]:
    root = _norm(root.absolute())
    shape = quality_errors(quality)
    if shape:
        return [f"設定: {e}" for e in shape]
    layers = quality.get("layers") or {}
    order: list[str] = list(layers.get("order") or [])
    paths: dict[str, list[str]] = dict(layers.get("paths") or {})
    import_roots = list(quality.get("import_roots") or [])
    rank = {name: i for i, name in enumerate(order)}
    out: list[str] = []
    seen: set[Path] = set()
    for layer in order:
        for prefix in paths.get(layer, []):
            folder = root / clean_prefix(prefix)
            if not folder.is_dir():
                continue
            for f in sorted(folder.rglob("*")):
                if f in seen or not f.is_file() or f.suffix not in KINDS:
                    continue
                if SKIP_DIRS.intersection(f.relative_to(folder).parts[:-1]):
                    continue
                seen.add(f)
                rel = f.relative_to(root).as_posix()
                own = layer_of(rel, paths)
                if own is None:
                    continue
                text = f.read_text(encoding="utf-8", errors="replace")
                for line_no, kind, spec in find_imports(f, text):
                    target = resolve(f, kind, spec, root, import_roots)
                    if target is None:
                        continue
                    try:
                        trel = target.relative_to(root).as_posix()
                    except ValueError:
                        continue
                    used = layer_of(trel, paths)
                    if used is not None and rank[used] < rank[own]:
                        out.append(f"{rel}:{line_no}: {own} が {used} を使っている（{spec}）")
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    root = parser.parse_args(argv).root
    found: list[str] = []
    checked = 0
    for cfg in sorted((root / "config" / "projects").glob("*.yaml")):
        try:
            data = load_simple_yaml(cfg)
        except Exception as e:  # noqa: BLE001 — 読めない理由をそのまま出して落とす
            found.append(f"{cfg.relative_to(root)}: {e}")
            continue
        quality = data.get("quality") if isinstance(data, dict) else None
        if isinstance(quality, dict) and quality.get("layers"):
            checked += 1
            found.extend(violations(root, quality))
    for line in found:
        print(f"NG  {line}")
    if found:
        return 1
    print(f"層の向き OK（{checked} プロジェクト）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
