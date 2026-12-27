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


def test_verify_agent_reports_source_doubt_and_quotes():
    text = (CLAUDE / "agents" / "verify-agent.md").read_text(encoding="utf-8")
    assert "source-doubt" in text
    assert "引用" in text


def test_last_fixes_are_verified_again():
    skill = (CLAUDE / "skills" / "verification" / "SKILL.md").read_text(encoding="utf-8")
    assert "照合し直さない" not in skill
    assert "差分" in skill
    command = (CLAUDE / "commands" / "verify.md").read_text(encoding="utf-8")
    assert "差分" in command and "find_assertions.py" in command


def test_source_copies_are_kept_out_of_git():
    lines = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".cache/" in lines


def test_record_is_found_again_on_another_day():
    command = (CLAUDE / "commands" / "verify.md").read_text(encoding="utf-8")
    assert "docs/verification/*-<name>.md" in command
    assert "check_record.py docs/verification/<今日の日付>-<name>.md" not in command


def test_fixes_after_the_last_source_round_are_diff_checked():
    command = (CLAUDE / "commands" / "verify.md").read_text(encoding="utf-8")
    assert "最後の回（6 を含む）のあとで直したところだけ" not in command
    assert "最後に出典と照合した回" in command
    assert "`--rounds 1` なら 3" in command and "6 の直しを含む" in command
    skill = (CLAUDE / "skills" / "verification" / "SKILL.md").read_text(encoding="utf-8")
    assert "最後に出典と照合した回" in skill


def test_confirmed_rows_changed_later_are_reset():
    command = (CLAUDE / "commands" / "verify.md").read_text(encoding="utf-8")
    assert "git log" in command and "未確認に戻す" in command
    skill = (CLAUDE / "skills" / "verification" / "SKILL.md").read_text(encoding="utf-8")
    assert "未確認に戻す" in skill
