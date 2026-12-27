import re
from pathlib import Path

from simple_yaml import load_simple_yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
TYPE = REPO_ROOT / "config" / "document-types" / "test-spec.yaml"
TEMPLATE = REPO_ROOT / ".claude" / "skills" / "doc-design" / "templates" / "test-spec.md.tmpl"
LENS = REPO_ROOT / ".claude" / "skills" / "doc-review" / "lenses" / "test-spec.yaml"


def test_required_section_added():
    sections = load_simple_yaml(TYPE)["required_sections"]
    assert sections[1] == "テスト方針"
    assert sections[2] == "品質特性ごとのテスト観点"


def test_template_headings_follow_required_sections():
    sections = load_simple_yaml(TYPE)["required_sections"]
    headings = [re.sub(r"^##\s+\d+\.\s*", "", l) for l in TEMPLATE.read_text(encoding="utf-8").splitlines()
                if l.startswith("## ")]
    assert headings == sections


def test_lens_has_quality_dimensions():
    ids = {d["id"] for d in load_simple_yaml(LENS)["additional_dimensions"]}
    for want in ["coverage_vs_requirements", "reproducibility", "negative_case_coverage",
                 "quality_perspective", "availability_recovery", "performance_targets",
                 "security_cases", "test_technique", "test_level"]:
        assert want in ids, want
