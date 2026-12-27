from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
AGENT = REPO_ROOT / ".claude" / "agents" / "quality-review-agent.md"
COMMAND = REPO_ROOT / ".claude" / "commands" / "quality-review.md"


def _frontmatter(text: str) -> dict[str, str]:
    lines = text.split("---", 2)[1].strip().splitlines()
    return {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in lines if ":" in l)}


def test_agent_frontmatter():
    fm = _frontmatter(AGENT.read_text(encoding="utf-8"))
    assert fm["name"] == "quality-review-agent"
    assert fm["tools"] == "Read, Glob, Grep, Bash"


def test_agent_rules():
    body = AGENT.read_text(encoding="utf-8")
    for word in ["書き換えない", "check: machine", "重大", "起きること"]:
        assert word in body, word


def test_command_uses_agent():
    text = COMMAND.read_text(encoding="utf-8")
    fm = _frontmatter(text)
    assert fm.get("description") and fm.get("argument-hint")
    for word in ["quality-review-agent", "origin/main", "rules.yaml"]:
        assert word in text, word


def test_review_includes_machine_rules_without_lint():
    for path in (AGENT, COMMAND):
        text = path.read_text(encoding="utf-8")
        assert "fallback: ai" in text, path.name
        assert "lint-map.md" in text, path.name
