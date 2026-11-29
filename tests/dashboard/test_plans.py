from __future__ import annotations

import gitutil
from collect import parse_plan, plan_stale_commits

PLAN = """# 計画書タイトル

- [ ] 前置きのチェック（数えない）

### Task 1: 一つ目

- [x] **Step 1**
- [x] **Step 2**

### Task 2: 二つ目

- [x] a
- [ ] b
- [ ] c

### Task 3: 三つ目

- [ ] a
"""


def test_parse_plan_basic():
    title, tasks = parse_plan(PLAN)
    assert title == "計画書タイトル"
    assert [t.state for t in tasks] == ["完了", "進行中", "未着手"]
    assert [(t.number, t.done, t.total) for t in tasks] == [(1, 2, 2), (2, 1, 3), (3, 0, 1)]
    assert tasks[0].title == "一つ目"


def test_parse_plan_variants():
    text = "- [ ] 前\n### Task 1: A\n- [X] one\n  - [x] two\n- [ ] three\n### Task 4: 空\n本文だけ\n"
    title, tasks = parse_plan(text)
    assert title is None
    assert (tasks[0].done, tasks[0].total) == (2, 3)
    assert tasks[1].number == 4 and tasks[1].total == 0 and tasks[1].state == "未着手"


def _make_repo(tmp_path, plan_text):
    gitutil.init_repo(tmp_path)
    gitutil.commit(tmp_path, {"docs/superpowers/plans/p.md": plan_text, "src/a.py": "1\n", "src/b.py": "1\n"},
                   "init", "2026-01-01T00:00:00+00:00")
    gitutil.commit(tmp_path, {"src/a.py": "2\n"}, "a2", "2026-01-02T00:00:00+00:00")
    gitutil.commit(tmp_path, {"src/a.py": "3\n"}, "a3", "2026-01-03T00:00:00+00:00")
    gitutil.commit(tmp_path, {"src/b.py": "2\n"}, "b2", "2026-01-04T00:00:00+00:00")


def test_stale_commits_counts_only_mentioned_files(tmp_path):
    text = "# P\n\n### Task 1: x\n\n- [ ] edit `src/a.py`\n"
    _make_repo(tmp_path, text)
    assert plan_stale_commits(tmp_path, "docs/superpowers/plans/p.md", text) == 2


def test_stale_commits_zero_when_all_done(tmp_path):
    text = "# P\n\n### Task 1: x\n\n- [x] edit `src/a.py`\n"
    _make_repo(tmp_path, text)
    assert plan_stale_commits(tmp_path, "docs/superpowers/plans/p.md", text) == 0


def test_stale_commits_uncommitted_plan(tmp_path):
    gitutil.init_repo(tmp_path)
    gitutil.commit(tmp_path, {"src/a.py": "1\n"}, "init", "2026-01-01T00:00:00+00:00")
    text = "# P\n\n### Task 1: x\n\n- [ ] edit `src/a.py`\n"
    (tmp_path / "docs/superpowers/plans").mkdir(parents=True)
    (tmp_path / "docs/superpowers/plans/p.md").write_text(text, encoding="utf-8")
    assert plan_stale_commits(tmp_path, "docs/superpowers/plans/p.md", text) == 0


def test_stale_commits_non_ascii_path(tmp_path):
    rel = "docs/superpowers/plans/p.md"
    text = "# P\n\n### Task 1: x\n\n- [ ] edit `docs/設計.md`\n"
    gitutil.init_repo(tmp_path)
    gitutil.commit(tmp_path, {rel: text, "docs/設計.md": "1\n"}, "init", "2026-01-01T00:00:00+00:00")
    gitutil.commit(tmp_path, {"docs/設計.md": "2\n"}, "d2", "2026-01-02T00:00:00+00:00")
    assert plan_stale_commits(tmp_path, rel, text) == 1


def test_collect_plans_survives_bad_file(tmp_path):
    from collect import collect_plans
    d = tmp_path / "docs/superpowers/plans"
    d.mkdir(parents=True)
    (d / "a.md").write_bytes(b"# \xff\xfe broken \x80\n")
    (d / "b.md").write_text("# Good\n\n### Task 1: x\n\n- [x] a\n", encoding="utf-8")
    (d / "c.md").mkdir()
    plans = collect_plans(tmp_path)
    assert [p.path.rsplit("/", 1)[1] for p in plans] == ["a.md", "b.md"]
    assert plans[0].tasks == [] and plans[0].stale_commits == 0 and plans[0].title == "a.md"
    assert plans[1].title == "Good" and plans[1].tasks[0].state == "完了"
