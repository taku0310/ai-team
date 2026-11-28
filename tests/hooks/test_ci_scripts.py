import subprocess
import sys

from conftest import REPO_ROOT

CI = REPO_ROOT / "scripts" / "ci"


def _run(script, root):
    return subprocess.run([sys.executable, str(CI / script), "--root", str(root)], capture_output=True, text=True)


def test_validate_configs_detects_broken_json(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "x.json").write_text("{")
    assert _run("validate_configs.py", tmp_path).returncode == 1
    (tmp_path / ".claude" / "x.json").write_text("{}")
    assert _run("validate_configs.py", tmp_path).returncode == 0


def test_validate_configs_detects_broken_yaml(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "a.yaml").write_text("key: [unsupported\n")
    assert _run("validate_configs.py", tmp_path).returncode == 1


def test_validate_reviews_skips_when_empty(tmp_path):
    r = _run("validate_reviews.py", tmp_path)
    assert r.returncode == 0 and "スキップ" in r.stdout


def test_validate_reviews_detects_invalid_csv(tmp_path):
    (tmp_path / "reviews" / "p").mkdir(parents=True)
    (tmp_path / "reviews" / "p" / "a.review.csv").write_text("wrong,header\n1,2\n")
    assert _run("validate_reviews.py", tmp_path).returncode == 1


def test_project_names_found(tmp_path):
    (tmp_path / "a.md").write_text("This mentions SoftPLC here\n")
    r = _run("check_no_project_names.py", tmp_path)
    assert r.returncode == 1 and "a.md:1" in r.stdout


def test_project_names_ignored_in_superpowers(tmp_path):
    (tmp_path / "docs" / "superpowers").mkdir(parents=True)
    (tmp_path / "docs" / "superpowers" / "x.md").write_text("softplc\n")
    assert _run("check_no_project_names.py", tmp_path).returncode == 0


def test_base_repo_is_clean():
    for script in ("validate_configs.py", "validate_reviews.py", "check_no_project_names.py"):
        r = _run(script, REPO_ROOT)
        assert r.returncode == 0, (script, r.stdout, r.stderr)
