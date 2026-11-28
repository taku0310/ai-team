"""Covers scenario Test 12: adding config files must not require touching
Common SKILL code. This test simply verifies that every config file the
framework ships with is syntactically loadable by simple_yaml, and that
the required keys used by scripts/agents are present.
"""
from pathlib import Path

import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from simple_yaml import load_simple_yaml  # noqa: E402

DOCUMENT_TYPES = [
    "system-architecture",
    "requirements-spec",
    "basic-design",
    "detailed-design",
    "interface-spec",
    "api-spec",
    "data-spec",
    "communication-spec",
    "test-spec",
    "operation-design",
]


def test_all_document_type_configs_parse_and_have_required_keys():
    for name in DOCUMENT_TYPES:
        path = REPO_ROOT / "config" / "document-types" / f"{name}.yaml"
        data = load_simple_yaml(path)
        assert data["document_type"], f"{name}: missing document_type"
        assert isinstance(data["required_sections"], list) and data["required_sections"]
        assert isinstance(data["required_id_kinds"], list)


def test_project_config_parses():
    path = REPO_ROOT / "config" / "projects" / "example.yaml"
    data = load_simple_yaml(path)
    assert data["project"] == "example"
    assert data["max_iterations"] == 5
    assert isinstance(data["constraints"], list) and data["constraints"]
    assert isinstance(data["severity_overrides"], dict)


def test_close_criteria_default_parses():
    path = (
        REPO_ROOT
        / ".claude"
        / "skills"
        / "review-management"
        / "close-criteria-default.yaml"
    )
    data = load_simple_yaml(path)
    assert isinstance(data["close_conditions"], list)
    assert data["loop_guard_defaults"]["max_iterations"] == 5


def test_every_document_type_has_a_template_and_lens():
    for name in DOCUMENT_TYPES:
        tmpl = (
            REPO_ROOT
            / ".claude"
            / "skills"
            / "doc-design"
            / "templates"
            / f"{name}.md.tmpl"
        )
        lens = (
            REPO_ROOT / ".claude" / "skills" / "doc-review" / "lenses" / f"{name}.yaml"
        )
        assert tmpl.exists(), f"missing template for {name}"
        assert lens.exists(), f"missing lens for {name}"
