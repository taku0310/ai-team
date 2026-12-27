# /verify の改訂 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 複製先での振り返りを、`/verify` の手順・スクリプトと CLAUDE.md に反映する。

**Architecture:** 手順は `.claude/`（コマンド・エージェント・スキル）、決定的な処理は標準ライブラリだけの Python スクリプト。

**Tech Stack:** Python 3 標準ライブラリ、`tests/run_tests.py`。

**Spec:** `docs/superpowers/specs/2026-12-15-verify-design.md` の「改訂（2026-12-27）」

## Global Constraints

- `.claude/` に特定のプロジェクト名を書かない（`scripts/ci/check_no_project_names.py`）
- 言い切りの語: だけ・唯一・最初・初めて・最も・最大・最古・世界一
- 差分の照合は2回まで。見るのは `mismatch` と `unsupported` だけ
- `check_plan_prs.py`: 挙げるものがあれば 1、なければ 0。`gh` が使えなければ 0
- verify-agent の道具は `Read, Glob, Grep, WebFetch` のまま

## Review Focus

1. 言い切りの語がコードブロックや URL の中にある → それでも挙げてよい（見落とすより挙げすぎがよい）
2. 1行に言い切りの語が2つ → 1行として1回だけ挙げる
3. `PR #12` と `#123` のような番号の前方一致 → 別の番号として扱う
4. チェック済みの Step の PR → 挙げない
5. `gh` がない・失敗する → 飛ばしたことを表示し、0 を返す

---

### Task 1: 言い切りの語を拾う `find_assertions.py`

**Files:** Create `scripts/verification/find_assertions.py`、Test `tests/quality-framework/unit/test_find_assertions.py`

**Interfaces:** Produces `find_assertions(path: Path) -> list[tuple[int, str, list[str]]]`（行番号・行・見つかった語）、`main(argv) -> int`（常に 0。見つかった行を `<path>:<行>: [語,...] <行>` で表示）

- [x] **Step 1:** テストを書く（1行に語2つで1件、語のない行は挙げない、行番号は1始まり、`main` の出力形式）
- [x] **Step 2:** テストが落ちることを確かめる
- [x] **Step 3:** 実装する
- [x] **Step 4:** テストが通ることを確かめる

### Task 2: 計画書のチェック漏れの道具 `check_plan_prs.py`

**Files:** Create `scripts/status/check_plan_prs.py`、Test `tests/quality-framework/unit/test_check_plan_prs.py`、Modify `tests/quality-framework/unit/conftest.py`（`scripts/status` を path に足す）

**Interfaces:** Produces `unchecked_pr_steps(text: str) -> list[tuple[int, str, list[int]]]`、`main(argv, pr_state=<gh を呼ぶ関数>) -> int`

- [x] **Step 1:** テストを書く（未チェックの Step の PR 番号を拾う、チェック済みは拾わない、`#12` と `#123` を分ける、マージ済みで 1、未マージで 0、`pr_state` が None を返す（gh なし）と 0 で「飛ばした」を表示）
- [x] **Step 2:** テストが落ちることを確かめる
- [x] **Step 3:** 実装する
- [x] **Step 4:** テストが通ることを確かめる

### Task 3: 手順と CLAUDE.md

**Files:** Modify `.claude/skills/verification/SKILL.md`、`.claude/commands/verify.md`、`.claude/agents/verify-agent.md`、`CLAUDE.md`、`README.md`、`.gitignore`、Test `tests/quality-framework/unit/test_verify_procedure.py`

- [x] **Step 1:** テストを足す（verify-agent に `source-doubt` と引用の決まり、verify.md に `find_assertions.py` と差分の照合、SKILL.md に「照合し直さない」がない、`.gitignore` に `.cache/`）
- [x] **Step 2:** テストが落ちることを確かめる
- [x] **Step 3:** 手順の文面を直し、CLAUDE.md・README・`.gitignore` に足す
- [x] **Step 4:** `python3 scripts/check.py --quick` が通ることを確かめる

### Task 4: PR

- [ ] **Step 1:** push して main 向けの draft PR を作る（PR 番号はこの行に書き足す）
