import os
import shlex
import subprocess
import sys

from conftest import REPO_ROOT, run_hook

PY = shlex.quote(sys.executable)


def _env(cmd, **extra):
    return {**os.environ, "AI_BASE_CHECK_CMD": cmd, **extra}


def test_passing_check_allows():
    r = run_hook("stop_check", {"stop_hook_active": False}, env=_env(f"{PY} -c pass"))
    assert r.returncode == 0, r.stderr


def test_failing_check_blocks_with_output():
    r = run_hook("stop_check", {"stop_hook_active": False},
                 env=_env(f"{PY} -c \"import sys; print('boom'); sys.exit(1)\""))
    assert r.returncode == 2 and "boom" in r.stderr, r.stderr


def test_stop_hook_active_never_blocks():
    r = run_hook("stop_check", {"stop_hook_active": True}, env=_env(f"{PY} -c \"import sys; sys.exit(1)\""))
    assert r.returncode == 0


def test_timeout_warns_but_allows():
    r = run_hook("stop_check", {"stop_hook_active": False},
                 env=_env(f"{PY} -c \"import time; time.sleep(5)\"", AI_BASE_CHECK_TIMEOUT="1"))
    assert r.returncode == 0 and "時間切れ" in r.stderr, r.stderr


def test_malformed_input_allows():
    r = run_hook("stop_check", "", env=_env(f"{PY} -c pass"))
    assert r.returncode == 0


def test_check_py_quick_passes_on_base():
    # check.py itself runs this suite; skip when we are already inside check.py to avoid recursion.
    if os.environ.get("AI_BASE_IN_CHECK"):
        return
    r = subprocess.run([sys.executable, "scripts/check.py", "--quick"], cwd=REPO_ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


def test_check_py_stops_at_first_failure(tmp_path):
    if os.environ.get("AI_BASE_IN_CHECK"):
        return
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check

    marker = tmp_path / "ran"
    check.BASE[:] = []
    check.QUICK[:] = [[sys.executable, "-c", "import sys; sys.exit(3)"],
                      [sys.executable, "-c", f"open({str(marker)!r}, 'w')"]]
    assert check.main(["--quick"]) == 3
    assert not marker.exists()


def test_timeout_kills_grandchildren(tmp_path):
    # A timed-out check must not leave its child processes running after the hook ends.
    import time
    marker = tmp_path / "survived"
    # The touch runs in a background subshell (a grandchild), so killing only `sh` would not stop it.
    cmd = f"sh -c \"(sleep 3; touch {shlex.quote(str(marker))}) & wait\""
    r = run_hook("stop_check", {"stop_hook_active": False}, env=_env(cmd, AI_BASE_CHECK_TIMEOUT="1"))
    assert r.returncode == 0 and "時間切れ" in r.stderr, r.stderr
    time.sleep(4)
    assert not marker.exists()
