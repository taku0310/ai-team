"""scripts/setup/setup_status.py: whether a copied project has finished README の「3. 決まったら、その場で書く」."""
import shutil
import sys

from conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "setup"))
import check  # noqa: E402
import setup_status  # noqa: E402

CLAUDE_DONE = """# CLAUDE.md

## プロジェクト概要

在庫管理の Web アプリ

## 言語・ビルド・テスト

- 言語 / フレームワーク: Python / FastAPI
- ビルド: なし
- テスト: pytest
- lint: ruff
"""
CHECK_DONE = 'QUICK: list[list[str]] = [["ruff", "check", "."]]\nFULL: list[list[str]] = [["pytest"]]\n'
STATUS_DONE = "project: 在庫管理\n"
README_DONE = "# 在庫管理\n"

PLACEHOLDER = "CLAUDE.md: プロジェクト概要の「（何を作るか、誰のためか）」が残っている"
LANG = "CLAUDE.md: 「言語 / フレームワーク:」が空"
BUILD = "CLAUDE.md: 「ビルド:」が空"
TEST = "CLAUDE.md: 「テスト:」が空"
LINT = "CLAUDE.md: 「lint:」が空"
QUICK = "scripts/check.py: QUICK が空"
FULL = "scripts/check.py: FULL が空"
PROJECT = "docs/status/status.yaml: project がベースのまま"
README = "README.md: 冒頭がベースの説明のまま"


def _write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _done(root):
    _write(root, "CLAUDE.md", CLAUDE_DONE)
    _write(root, "scripts/check.py", CHECK_DONE)
    _write(root, "docs/status/status.yaml", STATUS_DONE)
    _write(root, "README.md", README_DONE)
    return root


def test_done_clone_has_no_missing_items(tmp_path):
    assert setup_status.missing_items(_done(tmp_path)) == []


def test_base_templates_are_all_missing(tmp_path):
    # Only the base still has its templates. A copy fills these files in, so there the test has nothing to check
    # (running it there would fail the copy's check.py for good once setup is done).
    if not check.is_base_repo(REPO_ROOT):
        return
    for rel in ("CLAUDE.md", "scripts/check.py", "docs/status/status.yaml", "README.md"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO_ROOT / rel, tmp_path / rel)
    assert setup_status.missing_items(tmp_path) == [
        PLACEHOLDER, LANG, BUILD, TEST, LINT, QUICK, FULL, PROJECT, README]


def test_missing_files_are_reported(tmp_path):
    assert setup_status.missing_items(tmp_path) == [
        "CLAUDE.md がない", "scripts/check.py がない", "docs/status/status.yaml がない", "README.md がない"]


def test_each_item_alone(tmp_path):
    cases = [
        ("CLAUDE.md", CLAUDE_DONE.replace("在庫管理の Web アプリ", "（何を作るか、誰のためか）"), PLACEHOLDER),
        ("CLAUDE.md", CLAUDE_DONE.replace("- lint: ruff", "- lint:"), LINT),
        ("CLAUDE.md", CLAUDE_DONE.replace("- ビルド: なし\n", ""), BUILD),
        ("scripts/check.py", CHECK_DONE.replace('[["ruff", "check", "."]]', "[]"), QUICK),
        ("scripts/check.py", 'QUICK: list[list[str]] = [["ruff"]]\n', FULL),
        ("docs/status/status.yaml", "project: ai-team 個人開発ベース\n", PROJECT),
        ("docs/status/status.yaml", "project:\n", PROJECT),
        ("README.md", "# 在庫管理\n個人開発用のベースリポジトリ。\n", README),
    ]
    for i, (rel, text, expected) in enumerate(cases):
        root = _done(tmp_path / str(i))
        _write(root, rel, text)
        assert setup_status.missing_items(root) == [expected], (rel, text)


def test_readme_phrase_after_line_10_is_fine(tmp_path):
    root = _done(tmp_path)
    _write(root, "README.md", "# 在庫管理\n" + "\n" * 10 + "個人開発用のベースリポジトリから複製した。\n")
    assert setup_status.missing_items(root) == []


def test_blank_fields_count_as_empty(tmp_path):
    root = _done(tmp_path)
    _write(root, "CLAUDE.md", CLAUDE_DONE.replace("- テスト: pytest", "- テスト:\u3000 "))
    assert setup_status.missing_items(root) == [TEST]


def test_comment_only_slots_are_empty(tmp_path):
    root = _done(tmp_path)
    _write(root, "scripts/check.py",
           'QUICK: list[list[str]] = [\n    # e.g. ["npm", "run", "lint"]\n]\nFULL = [["pytest"]]\n')
    assert setup_status.missing_items(root) == [QUICK]


def test_main_exit_codes(tmp_path):
    import io
    from contextlib import redirect_stdout
    out = io.StringIO()
    with redirect_stdout(out):
        assert setup_status.main([], root=_done(tmp_path / "done")) == 0
    assert out.getvalue() == "準備は済んでいます\n"
    out = io.StringIO()
    empty = tmp_path / "empty"
    empty.mkdir()
    with redirect_stdout(out):
        assert setup_status.main([], root=empty) == 1
    assert out.getvalue() == (
        "CLAUDE.md がない\nscripts/check.py がない\ndocs/status/status.yaml がない\nREADME.md がない\n")


def test_non_literal_slots_count_as_filled(tmp_path):
    # Final review: check.py accepts these at run time, so the gate must not call them empty forever.
    for i, text in enumerate((
        'QUICK = []\nQUICK += [["ruff"]]\nFULL = [["pytest"]]\n',
        'LINT = [["ruff"]]\nQUICK = LINT\nFULL = LINT + [["pytest"]]\n',
        'QUICK = lint()\nFULL: list[list[str]] = tests()\n',
    )):
        root = _done(tmp_path / str(i))
        _write(root, "scripts/check.py", text)
        assert setup_status.missing_items(root) == [], text


def test_empty_literals_and_empty_augassign_stay_empty(tmp_path):
    root = _done(tmp_path)
    _write(root, "scripts/check.py", 'QUICK = ()\nQUICK += []\nFULL = [["pytest"]]\n')
    assert setup_status.missing_items(root) == [QUICK]


def test_annotation_without_value_is_empty(tmp_path):
    root = _done(tmp_path)
    _write(root, "scripts/check.py", 'QUICK: list[list[str]]\nFULL = [["pytest"]]\n')
    assert setup_status.missing_items(root) == [QUICK]


def test_quoted_project_values_are_unquoted(tmp_path):
    # Review: YAML quotes are not part of the value, so a quoted base name or "" is still not done.
    for i, line in enumerate(('project: "ai-team 個人開発ベース"', "project: 'ai-team 個人開発ベース'",
                              'project: ""', "project: ''", "project:   # まだ決めていない")):
        root = _done(tmp_path / str(i))
        _write(root, "docs/status/status.yaml", line + "\n")
        assert setup_status.missing_items(root) == [PROJECT], line
    root = _done(tmp_path / "ok")
    _write(root, "docs/status/status.yaml", 'project: "在庫管理"  # 決まった\n')
    assert setup_status.missing_items(root) == []


def test_later_empty_assignment_wins(tmp_path):
    # Review: the last assignment decides, as it does when check.py runs.
    for i, text in enumerate((
        'QUICK = [["ruff"]]\nQUICK = []\nFULL = [["pytest"]]\n',
        'QUICK: list[list[str]] = [["ruff"]]\nQUICK: list[list[str]] = []\nFULL = [["pytest"]]\n',
    )):
        root = _done(tmp_path / str(i))
        _write(root, "scripts/check.py", text)
        assert setup_status.missing_items(root) == [QUICK], text
    root = _done(tmp_path / "refilled")
    _write(root, "scripts/check.py", 'QUICK = []\nQUICK = [["ruff"]]\nFULL = [["pytest"]]\n')
    assert setup_status.missing_items(root) == []


def test_unreadable_files_name_the_file(tmp_path):
    # Review: a broken check.py or a non-UTF-8 file must not end in a bare traceback.
    root = _done(tmp_path / "syntax")
    _write(root, "scripts/check.py", "QUICK = [\n")
    try:
        setup_status.missing_items(root)
    except setup_status.UnreadableFile as e:
        assert str(e).startswith("scripts/check.py が読めない（SyntaxError"), str(e)
    else:
        raise AssertionError("UnreadableFile was not raised")
    root = _done(tmp_path / "bytes")
    (root / "CLAUDE.md").write_bytes(b"\xff\xfe\xfa")
    try:
        setup_status.missing_items(root)
    except setup_status.UnreadableFile as e:
        assert str(e).startswith("CLAUDE.md が読めない（UnicodeDecodeError"), str(e)
    else:
        raise AssertionError("UnreadableFile was not raised")


def test_main_reports_unreadable_file(tmp_path):
    import io
    from contextlib import redirect_stdout
    root = _done(tmp_path)
    _write(root, "scripts/check.py", "QUICK = [\n")
    out = io.StringIO()
    with redirect_stdout(out):
        assert setup_status.main([], root=root) == 2
    assert out.getvalue().startswith("判定できませんでした: scripts/check.py が読めない（SyntaxError"), out.getvalue()
