from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_claude_md_mentions_quality_flow():
    text = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    for word in ["品質の目標", "quality-rules", "/quality-review"]:
        assert word in text, word


def test_readme_mentions_quality():
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for word in ["quality-rules", "check_layers.py", "lint-map.md", "quality.layers"]:
        assert word in text, word
