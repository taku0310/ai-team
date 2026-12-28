import json

from conftest import REPO_ROOT


def _settings():
    return json.loads((REPO_ROOT / ".claude" / "settings.json").read_text())


def test_superpowers_enabled():
    assert _settings()["enabledPlugins"]["superpowers@claude-plugins-official"] is True


def test_hooks_registered_and_files_exist():
    hooks = _settings()["hooks"]
    expected = {
        ("PreToolUse", "Bash"): "guard_bash.py",
        ("PreToolUse", "Read|Edit|Write|Grep"): "guard_files.py",
        ("PreToolUse", "Write|Bash"): "guard_plan.py",
        ("PostToolUse", "Edit|Write"): "check_docs.py",
        ("Stop", None): "stop_check.py",
    }
    for (event, matcher), script in expected.items():
        entries = [e for e in hooks[event] if e.get("matcher") == matcher]
        cmds = [h["command"] for e in entries for h in e["hooks"]]
        assert any(script in c and c.startswith("python3 ") for c in cmds), (event, matcher, cmds)
        assert (REPO_ROOT / ".claude" / "hooks" / script).exists(), script


def test_stop_hook_timeout_exceeds_script_timeout():
    stop = _settings()["hooks"]["Stop"][0]["hooks"][0]
    assert stop["timeout"] > 60


def test_secret_reads_denied():
    deny = _settings()["permissions"]["deny"]
    assert "Read(./.env)" in deny and "Read(./.env.*)" in deny
    # Review M-4: secrets in subdirectories (monorepos) too.
    assert "Read(./**/.env)" in deny and "Read(./**/.env.*)" in deny
