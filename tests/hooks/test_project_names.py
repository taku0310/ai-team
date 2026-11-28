"""Base repository only: delete this file together with scripts/ci/check_no_project_names.py after copying."""
import subprocess
import sys

from conftest import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "ci" / "check_no_project_names.py"


def _run(root):
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)], capture_output=True, text=True)


def test_project_names_found(tmp_path):
    (tmp_path / "a.md").write_text("This mentions SoftPLC here\n")
    r = _run(tmp_path)
    assert r.returncode == 1 and "a.md:1" in r.stdout


def test_project_names_ignored_in_superpowers(tmp_path):
    (tmp_path / "docs" / "superpowers").mkdir(parents=True)
    (tmp_path / "docs" / "superpowers" / "x.md").write_text("softplc\n")
    assert _run(tmp_path).returncode == 0


def test_untracked_files_are_ignored_in_a_git_repo(tmp_path):
    # Review M-1: a local .venv etc. must not make the check (and the Stop hook) fail.
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "lib.py").write_text("from urllib.request import build_opener\n")
    assert _run(tmp_path).returncode == 0
    (tmp_path / "tracked.md").write_text("SoftPLC\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "tracked.md"], check=True)
    assert _run(tmp_path).returncode == 1


def test_base_repo_has_no_project_names():
    r = _run(REPO_ROOT)
    assert r.returncode == 0, r.stdout
