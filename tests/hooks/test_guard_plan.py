"""guard_plan.py: in a copied project, writing a plan is blocked until README の「3. 決まったら、その場で書く」 is done."""
import os
import subprocess
import time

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


def test_judging_is_fast(tmp_path):
    root = _repo(tmp_path)
    start = time.monotonic()
    r = _write(root, str(root / PLAN))
    assert r.returncode == 2 and "計画書を書く前に" in r.stderr, r.stderr
    assert time.monotonic() - start < 1.0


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
    start = time.monotonic()
    r = _write(root, str(root / PLAN))
    assert r.returncode == 0, r.stderr
    assert time.monotonic() - start < 1.0
