"""scripts/status/check_plan_prs.py: unchecked plan Steps whose PR is already merged."""
import io
from contextlib import redirect_stdout

import check_plan_prs

PLAN = """# 計画

- [x] **Step 1:** PR を作る（PR #12）
- [ ] **Step 2:** PR を作る（PR #123）
- [ ] **Step 3:** テストを書く
- [ ] **Task 5:** PR（#13・#14）
"""


def test_unchecked_steps_with_pr_numbers():
    steps = check_plan_prs.unchecked_pr_steps(PLAN)
    assert steps == [
        (4, "- [ ] **Step 2:** PR を作る（PR #123）", [123]),
        (6, "- [ ] **Task 5:** PR（#13・#14）", [13, 14]),
    ]


def _main(tmp_path, states):
    f = tmp_path / "plan.md"
    f.write_text(PLAN, encoding="utf-8")
    out = io.StringIO()
    with redirect_stdout(out):
        code = check_plan_prs.main([str(f)], pr_state=lambda n: states.get(n, "OPEN") if states is not None else None)
    return code, out.getvalue()


def test_merged_pr_on_unchecked_step_returns_1(tmp_path):
    code, out = _main(tmp_path, {123: "MERGED"})
    assert code == 1
    assert "plan.md:4" in out and "#123" in out
    assert "#13" not in out


def test_number_prefix_is_not_confused(tmp_path):
    # PR #12 is merged but its Step is checked; #123 is open.
    code, out = _main(tmp_path, {12: "MERGED"})
    assert code == 0


def test_no_merged_prs_returns_0(tmp_path):
    assert _main(tmp_path, {})[0] == 0


def test_without_gh_skips_and_returns_0(tmp_path):
    code, out = _main(tmp_path, None)
    assert code == 0
    assert "飛ばし" in out


def test_number_that_is_not_a_pr_is_noted_and_does_not_stop_the_check(tmp_path):
    code, out = _main(tmp_path, {123: "NOT_FOUND", 14: "MERGED"})
    assert code == 1
    assert "#123 という PR はありません" in out
    assert "PR #14 はマージ済み" in out


BODY_PLAN = """# 計画

### Task 1

- [ ] **Step 1: PR を作る**

  `gh pr create` で PR を作る（PR #20）。

- [ ] **Step 2: 片付ける**

  何もしない。

### Task 2

本文の #30 はどの Step にも入らない。
"""


def test_pr_number_in_step_body_is_found():
    assert check_plan_prs.unchecked_pr_steps(BODY_PLAN) == [
        (5, "- [ ] **Step 1: PR を作る**", [20]),
    ]


def test_one_gh_failure_does_not_hide_other_findings(tmp_path):
    f = tmp_path / "plan.md"
    f.write_text(PLAN, encoding="utf-8")
    out = io.StringIO()
    with redirect_stdout(out):
        code = check_plan_prs.main([str(f)], pr_state=lambda n: None if n == 13 else ("MERGED" if n == 123 else "OPEN"))
    text = out.getvalue()
    assert code == 1
    assert "PR #123 はマージ済み" in text
    assert "#13" in text and "飛ばし" in text


FENCE_PLAN = """# 計画

- [ ] **Step 5: PR を作る**

  ```bash
  # push
  git push
  ```

  PR #20 を作る。

## 次の節

- [ ] **Step 6:** 片付ける
"""


def test_comment_in_code_block_does_not_end_step_body():
    assert check_plan_prs.unchecked_pr_steps(FENCE_PLAN) == [
        (3, "- [ ] **Step 5: PR を作る**", [20]),
    ]
