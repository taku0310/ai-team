"""guard_plan.py: in a copied project, writing a plan is blocked until README の「3. 決まったら、その場で書く」 is done."""
import os
import subprocess
import time

import guard_plan
from conftest import run_hook

PLAN = "docs/superpowers/plans/2027-01-05-x.md"

CLAUDE_DONE = """## プロジェクト概要

在庫管理の Web アプリ

- 言語 / フレームワーク: Python / FastAPI
- ビルド: なし
- テスト: pytest
- lint: ruff
"""
DONE_FILES = {
    "CLAUDE.md": CLAUDE_DONE,
    "scripts/check.py": 'QUICK = [["ruff", "check", "."]]\nFULL = [["pytest"]]\n',
    "docs/status/status.yaml": "project: 在庫管理\n",
    "README.md": "# 在庫管理\n",
}


def _repo(root, *, base=False, done=False):
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "remote", "add", "origin", "https://github.com/owner/app.git"], check=True)
    if base:
        (root / ".ai-base").write_text("owner/app\n", encoding="utf-8")
    if done:
        for rel, text in DONE_FILES.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
    return root


def _write(root, path, tool="Write"):
    env = dict(os.environ, AI_BASE_REPO_ROOT=str(root))
    return run_hook("guard_plan", {"tool_name": tool, "tool_input": {"file_path": path, "content": "x"}}, env=env)


def test_blocks_plan_when_setup_missing(tmp_path):
    root = _repo(tmp_path)
    r = _write(root, str(root / PLAN))
    assert r.returncode == 2, r.stderr
    for text in ("README の「3. 決まったら、その場で書く」", "- CLAUDE.md がない", "- scripts/check.py がない",
                 "- docs/status/status.yaml がない", "- README.md がない",
                 "設計書にない値はユーザーに聞いてください", "ダミーの値で埋めないでください",
                 "python3 scripts/setup/setup_status.py"):
        assert text in r.stderr, (text, r.stderr)


def test_allows_plan_when_setup_done(tmp_path):
    root = _repo(tmp_path, done=True)
    r = _write(root, str(root / PLAN))
    assert r.returncode == 0, r.stderr


def test_base_repo_is_never_blocked(tmp_path):
    root = _repo(tmp_path, base=True)
    assert _write(root, str(root / PLAN)).returncode == 0


def test_relative_plan_path_is_judged(tmp_path):
    root = _repo(tmp_path)
    r = _write(root, PLAN)
    assert r.returncode == 2 and "計画書を書く前に" in r.stderr, r.stderr


def test_non_plan_paths_pass(tmp_path):
    root = _repo(tmp_path)
    for path in (str(root / "docs/superpowers/plans/notes.txt"), str(root / "docs/superpowers/specs/x.md"),
                 "/elsewhere/docs/superpowers/plans/x.md"):
        assert _write(root, path).returncode == 0, path


def test_dotdot_path_is_not_plan(tmp_path):
    root = _repo(tmp_path)
    assert _write(root, str(root / "docs/superpowers/plans/../specs/x.md")).returncode == 0


def test_edit_is_not_blocked(tmp_path):
    root = _repo(tmp_path)
    assert _write(root, str(root / PLAN), tool="Edit").returncode == 0


def test_malformed_input_allows(tmp_path):
    env = dict(os.environ, AI_BASE_REPO_ROOT=str(_repo(tmp_path)))
    for payload in ("{", {"tool_name": "Write"}, {"tool_name": "Write", "tool_input": "x"}):
        assert run_hook("guard_plan", payload, env=env).returncode == 0, payload


def test_judging_error_allows(tmp_path):
    root = _repo(tmp_path)
    (root / "CLAUDE.md").write_bytes(b"\xff\xfe\xfa")
    r = _write(root, str(root / PLAN))
    assert r.returncode == 0, r.stderr


def _judging_seconds(root):
    # Quality goal (performance): judging itself under 1 s. Timed in this process, so Python's start-up time
    # on a busy machine does not make the test fail at random.
    start = time.monotonic()
    guard_plan._missing(root)
    return time.monotonic() - start


def test_judging_is_fast(tmp_path):
    root = _repo(tmp_path)
    r = _write(root, str(root / PLAN))
    assert r.returncode == 2 and "計画書を書く前に" in r.stderr, r.stderr
    assert _judging_seconds(root) < 1.0


def test_symlinked_root_is_still_judged(tmp_path):
    # Final review I-1: a project opened through a symlink (or macOS /tmp -> /private/tmp) must still be judged.
    real = _repo(tmp_path / "real")
    link = tmp_path / "link"
    link.symlink_to(real)
    env = dict(os.environ, AI_BASE_REPO_ROOT=str(real))
    r = run_hook("guard_plan", {"tool_name": "Write", "tool_input": {"file_path": str(link / PLAN)}}, env=env)
    assert r.returncode == 2 and "計画書を書く前に" in r.stderr, r.stderr


def test_upper_case_extension_is_judged(tmp_path):
    root = _repo(tmp_path)
    r = _write(root, str(root / "docs/superpowers/plans/A.MD"))
    assert r.returncode == 2 and "計画書を書く前に" in r.stderr, r.stderr


def test_non_plan_paths_do_not_judge(tmp_path):
    # Quality goal (performance): a non-plan Write must not read files. An undecodable CLAUDE.md would make
    # judging warn on stderr, so an empty stderr proves judging never ran.
    root = _repo(tmp_path)
    (root / "CLAUDE.md").write_bytes(b"\xff\xfe\xfa")
    for path in (str(root / "src/app.py"), str(root / "docs/superpowers/specs/x.md")):
        r = _write(root, path)
        assert r.returncode == 0 and r.stderr == "", (path, r.stderr)


def test_heaviest_judging_is_fast(tmp_path):
    # Quality goal (performance): all four files read and parsed, plus the git call for .ai-base, under 1 s.
    root = _repo(tmp_path, done=True)
    (root / ".ai-base").write_text("owner/base\n", encoding="utf-8")
    r = _write(root, str(root / PLAN))
    assert r.returncode == 0, r.stderr
    assert _judging_seconds(root) < 1.0


def test_case_insensitive_file_systems_match_any_case(tmp_path):
    # Review: on macOS (APFS) and Windows, docs/Superpowers/Plans/ is the same folder as docs/superpowers/plans/.
    root = tmp_path
    old = guard_plan.CASE_INSENSITIVE
    try:
        guard_plan.CASE_INSENSITIVE = True
        assert guard_plan.is_plan_path(root, str(root / "Docs/Superpowers/Plans/x.md"))
        assert not guard_plan.is_plan_path(root, str(root / "Docs/Superpowers/Specs/x.md"))
        guard_plan.CASE_INSENSITIVE = False
        assert not guard_plan.is_plan_path(root, str(root / "Docs/Superpowers/Plans/x.md"))
        assert guard_plan.is_plan_path(root, str(root / "docs/superpowers/plans/x.MD"))
    finally:
        guard_plan.CASE_INSENSITIVE = old


def _bash(root, command, cwd=None):
    env = dict(os.environ, AI_BASE_REPO_ROOT=str(root))
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd or root)}
    return run_hook("guard_plan", payload, env=env)


def test_bash_creating_a_plan_is_judged(tmp_path):
    # Review: a plan made through Bash instead of Write must meet the same gate.
    root = _repo(tmp_path)
    (root / "draft.md").write_text("x", encoding="utf-8")
    for command in (
        f"cat > {PLAN} <<'EOF'\n# plan\nEOF",
        f"echo x >> {root / PLAN}",
        f"printf x | tee {PLAN}",
        f"touch {PLAN}",
        f"cp draft.md {PLAN}",
        "mv draft.md docs/superpowers/plans/",
        "cd docs && cat > superpowers/plans/y.md <<'EOF'\nx\nEOF",
    ):
        r = _bash(root, command)
        assert r.returncode == 2 and "計画書を書く前に" in r.stderr, (command, r.stderr)
    r = _bash(root, "cat > plans/z.md <<'EOF'\nx\nEOF", cwd=root / "docs/superpowers")
    assert r.returncode == 2, r.stderr


def test_bash_reading_or_editing_a_plan_passes(tmp_path):
    root = _repo(tmp_path)
    (root / PLAN).parent.mkdir(parents=True)
    (root / PLAN).write_text("- [ ] Step 1\n", encoding="utf-8")
    for command in (
        f"cat {PLAN}", f"grep -n Step {PLAN}", f"sed -i '' 's/- \\[ \\]/- [x]/' {PLAN}",
        f"echo x >> {PLAN}",  # appending to an existing plan is editing it, like Edit
        "ls docs/superpowers/plans", f"cat {PLAN} > /tmp/copy.md", "echo hi > notes.md",
    ):
        r = _bash(root, command)
        assert r.returncode == 0, (command, r.stderr)


def test_bash_in_base_repo_is_never_blocked(tmp_path):
    root = _repo(tmp_path, base=True)
    assert _bash(root, f"touch {PLAN}").returncode == 0


def test_bash_odd_input_allows(tmp_path):
    root = _repo(tmp_path)
    env = dict(os.environ, AI_BASE_REPO_ROOT=str(root))
    for payload in ({"tool_name": "Bash"}, {"tool_name": "Bash", "tool_input": {"command": 3}}):
        assert run_hook("guard_plan", payload, env=env).returncode == 0, payload
