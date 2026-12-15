"""/verify: the command, the read-only verify-agent and the verification skill hang together."""
from conftest import REPO_ROOT

CLAUDE = REPO_ROOT / ".claude"


def _frontmatter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "---", f"{path} has no frontmatter"
    end = lines.index("---", 1)
    return dict(line.split(":", 1) for line in lines[1:end] if ":" in line)


def test_verify_agent_is_read_only():
    tools = _frontmatter(CLAUDE / "agents" / "verify-agent.md")["tools"]
    assert {t.strip() for t in tools.split(",")} == {"Read", "Glob", "Grep", "WebFetch"}


def test_verify_command_uses_agent_and_record_check():
    text = (CLAUDE / "commands" / "verify.md").read_text(encoding="utf-8")
    for needle in ("verify-agent", "check_record.py", "docs/verification/", "$ARGUMENTS"):
        assert needle in text, f"verify.md does not mention {needle}"


def test_skill_has_frontmatter_name():
    assert _frontmatter(CLAUDE / "skills" / "verification" / "SKILL.md")["name"].strip() == "verification"
