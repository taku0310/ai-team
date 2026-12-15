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


def test_validate_configs_ignores_worktrees_and_node_modules(tmp_path):
    # 作業用フォルダ（.claude/worktrees/）と node_modules の中身は検査の対象外
    pkg = tmp_path / ".claude" / "worktrees" / "x" / "node_modules" / "a"
    pkg.mkdir(parents=True)
    (pkg / ".eslintrc.yml").write_text("rules: [2, unix]\n")
    (pkg / "package.json").write_text("{")
    wt_claude = tmp_path / ".claude" / "worktrees" / "x" / ".claude"
    wt_claude.mkdir(parents=True)
    (wt_claude / "settings.json").write_text("{")
    nm = tmp_path / ".claude" / "node_modules" / "b"
    nm.mkdir(parents=True)
    (nm / "c.yaml").write_text("key: [unsupported\n")
    r = _run("validate_configs.py", tmp_path)
    assert r.returncode == 0, r.stdout


def _doc_type(root, name, body):
    d = root / "config" / "document-types"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(body, encoding="utf-8")


def test_validate_configs_rejects_unskippable_condition(tmp_path):
    _doc_type(tmp_path, "a.yaml", "document_type: a\nskip_close_conditions:\n  - ledger_transcribed\n")
    r = _run("validate_configs.py", tmp_path)
    assert r.returncode == 1 and "ledger_transcribed" in r.stdout
    _doc_type(tmp_path, "a.yaml", "document_type: a\nskip_close_conditions:\n  - requirement_coverage_100\n")
    assert _run("validate_configs.py", tmp_path).returncode == 0


def test_validate_configs_checks_project_documents_mapping(tmp_path):
    _doc_type(tmp_path, "a.yaml", "document_type: a\n")
    proj = tmp_path / "config" / "projects"
    proj.mkdir(parents=True)
    (proj / "p.yaml").write_text("project: p\ndocuments:\n  x.md: no_such_type\n", encoding="utf-8")
    r = _run("validate_configs.py", tmp_path)
    assert r.returncode == 1 and "no_such_type" in r.stdout
    (proj / "p.yaml").write_text("project: p\ndocuments:\n  x.md: a\n", encoding="utf-8")
    assert _run("validate_configs.py", tmp_path).returncode == 0, _run("validate_configs.py", tmp_path).stdout


def test_validate_reviews_skips_when_empty(tmp_path):
    r = _run("validate_reviews.py", tmp_path)
    assert r.returncode == 0 and "スキップ" in r.stdout


def test_validate_reviews_detects_invalid_csv(tmp_path):
    (tmp_path / "reviews" / "p").mkdir(parents=True)
    (tmp_path / "reviews" / "p" / "a.review.csv").write_text("wrong,header\n1,2\n")
    assert _run("validate_reviews.py", tmp_path).returncode == 1


def test_base_repo_is_clean():
    for script in ("validate_configs.py", "validate_reviews.py"):
        r = _run(script, REPO_ROOT)
        assert r.returncode == 0, (script, r.stdout, r.stderr)
