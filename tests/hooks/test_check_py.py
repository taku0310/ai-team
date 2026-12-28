"""scripts/check.py: base checks always run; a copied project must register its own QUICK/FULL."""
import subprocess
import sys

from conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import check  # noqa: E402

OK = [sys.executable, "-c", "pass"]


def _repo(tmp_path, origin=None, marker=None):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    if origin:
        subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", origin], check=True)
    if marker is not None:
        (tmp_path / ".ai-base").write_text(marker, encoding="utf-8")
    return tmp_path


def test_repo_slug_from_common_url_forms(tmp_path):
    for url in ("https://github.com/owner/name.git", "https://github.com/owner/name",
                "git@github.com:owner/name.git", "ssh://git@github.com/owner/name.git"):
        root = _repo(tmp_path / url.replace("/", "_").replace(":", "_"), origin=url)
        assert check.repo_slug(root) == "owner/name", url


def test_base_repo_only_when_marker_matches_origin(tmp_path):
    base = _repo(tmp_path / "base", "https://github.com/owner/base.git", "owner/base\n")
    assert check.is_base_repo(base)
    copy = _repo(tmp_path / "copy", "https://github.com/owner/app.git", "owner/base\n")
    assert not check.is_base_repo(copy)  # marker left behind after copying: not exempt
    none = _repo(tmp_path / "none", "https://github.com/owner/base.git")
    assert not check.is_base_repo(none)
    no_origin = _repo(tmp_path / "local", None, "owner/base\n")
    assert not check.is_base_repo(no_origin)


def test_copied_project_with_empty_quick_fails(tmp_path):
    root = _repo(tmp_path, "https://github.com/owner/app.git")
    commands, error = check.plan(["--quick"], root, base=[OK], quick=[], full=[])
    assert commands == [] and "QUICK" in error


def test_copied_project_full_needs_full(tmp_path):
    root = _repo(tmp_path, "https://github.com/owner/app.git")
    commands, error = check.plan([], root, base=[OK], quick=[OK], full=[])
    assert commands == [] and "FULL" in error
    commands, error = check.plan(["--quick"], root, base=[OK], quick=[OK], full=[])
    assert error is None and commands == [OK, OK]


def test_base_repo_may_leave_project_slots_empty(tmp_path):
    root = _repo(tmp_path, "https://github.com/owner/base.git", "owner/base")
    commands, error = check.plan([], root, base=[OK], quick=[], full=[])
    assert error is None and commands == [OK]


def test_main_reports_empty_slot(tmp_path):
    root = _repo(tmp_path, "https://github.com/owner/app.git")
    r = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, sys.argv[1]); import check; "
                        "check.BASE[:] = []; check.QUICK[:] = []; check.FULL[:] = []; check.REPO_ROOT = __import__('pathlib').Path(sys.argv[2]); "
                        "sys.exit(check.main(['--quick']))",
                        str(REPO_ROOT / "scripts"), str(root)], capture_output=True, text=True)
    assert r.returncode == 1
    assert "QUICK" in r.stdout and "複製後にやること" in r.stdout


def test_copied_project_with_filled_slots_runs_everything(tmp_path):
    root = _repo(tmp_path, "https://github.com/owner/app.git", "owner/base")  # leftover marker
    commands, error = check.plan([], root, base=[OK], quick=[OK], full=[OK])
    assert error is None and commands == [OK, OK, OK]


def test_slug_match_ignores_case(tmp_path):
    root = _repo(tmp_path, "https://github.com/Owner/Base.git", "owner/base")
    assert check.is_base_repo(root)


def test_commands_get_closed_stdin(tmp_path):
    # Some tools (astro check) wait on an open stdin and never finish. check.py must give
    # every command an empty stdin, whatever stdin it was itself started with.
    root = _repo(tmp_path, "https://github.com/owner/app.git")
    reader = [sys.executable, "-c", "import sys; sys.stdin.read()"]
    p = subprocess.Popen([sys.executable, "-c",
                          "import sys; sys.path.insert(0, sys.argv[1]); import check; "
                          "check.BASE[:] = []; check.QUICK[:] = [" + repr(reader) + "]; check.FULL[:] = []; "
                          "check.REPO_ROOT = __import__('pathlib').Path(sys.argv[2]); "
                          "sys.exit(check.main(['--quick']))",
                          str(REPO_ROOT / "scripts"), str(root)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        p.wait(timeout=10)  # stdin left open on purpose: never written to, never closed
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise AssertionError("check.py の子プロセスが開いたままの stdin を待って止まった")
    assert p.returncode == 0
    p.stdin.close()
    p.stdout.close()


def test_gitignore_build_is_only_the_root_output():
    # The dashboard writes build/ at the root. A bare `build/` rule also hid tests/build/
    # (a copied web app's post-build tests) from git.
    def ignored(path):
        return subprocess.run(["git", "-C", str(REPO_ROOT), "check-ignore", "-q", "--no-index", path]).returncode == 0
    assert ignored("build/dashboard.html")
    assert not ignored("tests/build/pages.test.ts")
    assert not ignored("src/build/x.py")


def test_repo_slug_gives_up_on_a_hanging_git(tmp_path):
    # QR-REL-01: the git call has a timeout; a hanging git means "unknown origin", not a hang.
    import os
    import time
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "git").write_text("#!/bin/sh\nsleep 10\n", encoding="utf-8")
    (fake / "git").chmod(0o755)
    old_path, old_timeout = os.environ["PATH"], check.GIT_TIMEOUT_SECONDS
    os.environ["PATH"] = f"{fake}{os.pathsep}{old_path}"
    check.GIT_TIMEOUT_SECONDS = 0.5
    try:
        start = time.monotonic()
        assert check.repo_slug(tmp_path) is None
        assert time.monotonic() - start < 5
    finally:
        os.environ["PATH"], check.GIT_TIMEOUT_SECONDS = old_path, old_timeout
