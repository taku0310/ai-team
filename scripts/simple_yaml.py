"""A tiny, dependency-free YAML-subset reader.

The quality framework's config files (config/projects/*.yaml,
config/document-types/*.yaml, close-criteria-default.yaml) intentionally
stay within a small, predictable subset of YAML: scalar mappings, one or
two levels of nesting, and lists of scalar strings. This avoids adding a
third-party dependency (PyYAML) just to read a handful of simple config
files, consistent with this repository's general preference for minimal
runtime dependencies.

This is NOT a general-purpose YAML parser. Supported subset, exactly:
  - scalar mappings ("key: value"), nested to any depth
  - lists of scalars ("- value") and lists of mappings ("- key: value"
    with further "key: value" lines aligned under it)
  - quoted ('...'/"...") and unquoted plain scalar strings, ints, floats,
    true/false, and empty (null) values
  - '#' comments (outside quotes)

Explicitly NOT supported, and rejected with UnsupportedYamlSyntax rather
than silently mis-parsed as a plain string: flow-style collections
([...]/{...}), block scalars (| and >), anchors/aliases (&/*), tags (!!),
and multi-document markers (---/...). If a config file genuinely needs
one of these, add PyYAML as a dependency for that use case rather than
extending this reader to guess at the rest of the spec.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


def _strip_comment(line: str) -> str:
    in_quote = False
    for i, ch in enumerate(line):
        if ch in "\"'":
            in_quote = not in_quote
        if ch == "#" and not in_quote:
            return line[:i]
    return line


class UnsupportedYamlSyntax(ValueError):
    """Raised when the input uses a YAML feature outside this reader's
    documented subset (flow style, block scalars, anchors/aliases,
    multi-document streams). Raised loudly rather than silently
    mis-parsing the construct as a plain string.
    """


_UNSUPPORTED_SCALAR_PREFIXES = {
    "[": "flow-style sequence ([...])",
    "{": "flow-style mapping ({...})",
    "|": "literal block scalar (|)",
    ">": "folded block scalar (>)",
    "&": "anchor (&name)",
    "*": "alias (*name)",
    "!": "tag (!!type)",
}


def _reject_unsupported(text: str) -> None:
    if text in ("---", "..."):
        raise UnsupportedYamlSyntax(
            f"multi-document markers ('{text}') are not supported by this reader"
        )
    if text and text[0] in _UNSUPPORTED_SCALAR_PREFIXES:
        feature = _UNSUPPORTED_SCALAR_PREFIXES[text[0]]
        raise UnsupportedYamlSyntax(
            f"unsupported YAML feature: {feature} in {text!r}. "
            f"This reader only supports plain scalars, quoted strings, "
            f"simple mappings, and lists of scalars/mappings; use PyYAML "
            f"if this config genuinely needs {feature}."
        )


def _parse_scalar(text: str) -> Any:
    text = text.strip()
    if text == "":
        return None
    # [] and {} (empty flow collections) are common enough shorthand for
    # "empty list"/"empty mapping" that special-casing just these two
    # literals is worth it, without taking on general flow-style parsing.
    if text == "[]":
        return []
    if text == "{}":
        return {}
    _reject_unsupported(text)
    if text in ("true", "True"):
        return True
    if text in ("false", "False"):
        return False
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        return text[1:-1]
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text


def load_simple_yaml(path: Path) -> dict[str, Any]:
    raw_lines = path.read_text(encoding="utf-8").splitlines()
    lines: list[tuple[int, str]] = []
    for raw in raw_lines:
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        lines.append((indent, line.strip()))

    def parse_block(index: int, indent: int) -> tuple[Any, int]:
        # Decide whether this block is a list or a mapping from the first line.
        if index < len(lines) and lines[index][0] == indent and lines[index][1].startswith("- "):
            items: list[Any] = []
            while index < len(lines) and lines[index][0] == indent and lines[index][1].startswith("- "):
                line_indent, content = lines[index]
                item_text = content[2:].strip()
                if ":" in item_text and not item_text.startswith(("'", '"')):
                    # "- key: value" (and possibly further "key: value" lines
                    # indented to line up with "key") is a list item that is
                    # itself a mapping. Rewrite this line at the column where
                    # "key" starts and re-parse it (and its siblings) as a
                    # mapping block, so continuation lines like a further
                    # "description:"/"rule:" at the same column are captured.
                    item_col = line_indent + 2
                    lines[index] = (item_col, item_text)
                    item, index = parse_block(index, item_col)
                else:
                    item = _parse_scalar(item_text)
                    index += 1
                items.append(item)
            return items, index

        result: dict[str, Any] = {}
        while index < len(lines) and lines[index][0] == indent:
            line_indent, content = lines[index]
            if ":" not in content:
                _reject_unsupported(content)
                raise ValueError(f"cannot parse line without ':': {content!r}")
            key, _, rest = content.partition(":")
            key = key.strip()
            rest = rest.strip()
            index += 1
            if rest:
                result[key] = _parse_scalar(rest)
            else:
                if index < len(lines) and lines[index][0] > line_indent:
                    child, index = parse_block(index, lines[index][0])
                    result[key] = child
                else:
                    result[key] = None
        return result, index

    if not lines:
        return {}
    data, _ = parse_block(0, lines[0][0])
    return data
