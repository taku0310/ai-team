"""Covers the B-priority improvement: unsupported YAML syntax must raise
loudly instead of being silently mis-parsed as a plain string."""
from pathlib import Path

from simple_yaml import UnsupportedYamlSyntax, load_simple_yaml


def _write_and_load(tmp_path: Path, content: str):
    path = tmp_path / "test.yaml"
    path.write_text(content, encoding="utf-8")
    return load_simple_yaml(path)


def test_flow_style_sequence_is_rejected(tmp_path):
    try:
        _write_and_load(tmp_path, "key: [a, b, c]\n")
        assert False, "expected UnsupportedYamlSyntax"
    except UnsupportedYamlSyntax:
        pass


def test_flow_style_mapping_is_rejected(tmp_path):
    try:
        _write_and_load(tmp_path, "key: {a: 1}\n")
        assert False, "expected UnsupportedYamlSyntax"
    except UnsupportedYamlSyntax:
        pass


def test_literal_block_scalar_is_rejected(tmp_path):
    try:
        _write_and_load(tmp_path, "key: |\n  some text\n")
        assert False, "expected UnsupportedYamlSyntax"
    except UnsupportedYamlSyntax:
        pass


def test_anchor_is_rejected(tmp_path):
    try:
        _write_and_load(tmp_path, "key: &anchor value\n")
        assert False, "expected UnsupportedYamlSyntax"
    except UnsupportedYamlSyntax:
        pass


def test_multi_document_marker_is_rejected(tmp_path):
    try:
        _write_and_load(tmp_path, "---\nkey: value\n")
        assert False, "expected UnsupportedYamlSyntax"
    except UnsupportedYamlSyntax:
        pass


def test_empty_flow_collections_are_a_supported_special_case(tmp_path):
    """[] and {} are common shorthand for empty list/mapping and are
    explicitly allowed even though general flow style is rejected."""
    data = _write_and_load(tmp_path, "recommended_id_kinds: []\noverrides: {}\n")
    assert data == {"recommended_id_kinds": [], "overrides": {}}


def test_supported_subset_still_works(tmp_path):
    data = _write_and_load(
        tmp_path,
        "project: demo\nmax_iterations: 5\nitems:\n  - a\n  - b\n"
        "nested:\n  x: 1\n  y: 2\n",
    )
    assert data == {
        "project": "demo",
        "max_iterations": 5,
        "items": ["a", "b"],
        "nested": {"x": 1, "y": 2},
    }
