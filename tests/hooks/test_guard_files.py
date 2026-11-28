from conftest import run_hook


def _p(tool, path):
    return {"tool_name": tool, "tool_input": {"file_path": path}}


def test_blocks_secret_files():
    for tool in ("Read", "Edit", "Write"):
        for path in ("/repo/.env", "/repo/.env.local", "/repo/certs/server.pem", "/repo/x.key", "/home/u/.ssh/id_rsa"):
            r = run_hook("guard_files", _p(tool, path))
            assert r.returncode == 2 and "秘密情報" in r.stderr, (tool, path, r.stderr)


def test_allows_normal_and_example_files():
    for path in ("/repo/.env.example", "/repo/.env.sample", "/repo/README.md", "/repo/id_rsa.pub", "/repo/src/environment.ts"):
        assert run_hook("guard_files", _p("Write", path)).returncode == 0, path


def test_malformed_input_allows():
    assert run_hook("guard_files", "{").returncode == 0
    assert run_hook("guard_files", {"tool_name": "Read", "tool_input": {}}).returncode == 0


def test_grep_on_secret_file_is_blocked():
    r = run_hook("guard_files", {"tool_name": "Grep", "tool_input": {"pattern": "KEY", "path": "/repo/apps/api/.env"}})
    assert r.returncode == 2 and "秘密情報" in r.stderr
    r = run_hook("guard_files", {"tool_name": "Grep", "tool_input": {"pattern": "KEY", "path": "/repo/src"}})
    assert r.returncode == 0


def test_non_dict_tool_input_allows():
    assert run_hook("guard_files", {"tool_name": "Read", "tool_input": "x"}).returncode == 0
