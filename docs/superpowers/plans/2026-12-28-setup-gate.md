# 複製後の準備が済むまで計画書を書かせない hook 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 複製先で、準備（CLAUDE.md・check.py・台帳・README）が済むまで、計画書の Write を hook で止める。

**Architecture:** 判定は `scripts/setup/setup_status.py`（人もコマンドで動かせる）に置く。PreToolUse(Write) の hook `.claude/hooks/guard_plan.py` は、パスが計画書のときだけ判定を呼び、ベースのリポジトリでは何もしない。

**Tech Stack:** Python 3 の標準ライブラリだけ（`ast`、`re`、`pathlib`）。テストは `tests/run_tests.py`（pytest なし、`tmp_path` あり）。

**Spec:** `docs/superpowers/specs/2026-12-28-setup-gate-design.md`

## Global Constraints

- 標準ライブラリだけを使う（依存を足さない）。
- hook の約束（hooklib）：止めるときは理由を stderr に書いて終了コード 2。壊れた入力や不具合では止めない（終了コード 0）。
- 判定は4つ（設計書の表のとおり）。ファイルがないときは「済んでいない」。
- ベースのリポジトリの見分けは `scripts/check.py` の `is_base_repo(root)` を使い回す。
- 抜け道（環境変数などで止めないようにする仕組み）を作らない。テスト用の `AI_BASE_REPO_ROOT`（判定するリポジトリの場所を差し替える）は、今の `stop_check.py` の `AI_BASE_CHECK_CMD` と同じ扱いのテスト用の差し替えで、抜け道ではない。
- 検査の期待値は決め打ちの文字列で書く（CLAUDE.md の決まり）。

## Review Focus

- 相対パスの `docs/superpowers/plans/x.md` が来る → 絶対パスと同じく判定する（Task 2 のテスト `test_relative_plan_path_is_judged`）。
- `docs/superpowers/plans/../specs/x.md` のように `..` を含む → 正規化して計画書ではないと扱う（Task 2 の `test_dotdot_path_is_not_plan`）。
- 計画書のフォルダの `.md` 以外（`notes.txt`）や、別のリポジトリの同じ名前のフォルダ → 判定しない（Task 2 の `test_non_plan_paths_pass`）。
- CLAUDE.md の欄が空白だけ（全角スペースを含む）→ 空とみなす（Task 1 の `test_blank_fields_count_as_empty`）。
- `QUICK = [ # e.g. ... ]` のようにコメントだけ → 空とみなす（Task 1 の `test_comment_only_slots_are_empty`）。

## ファイル

| ファイル | 役目 |
|---|---|
| Create `scripts/setup/setup_status.py` | 4つの判定と、そのコマンド |
| Create `tests/hooks/test_setup_status.py` | 判定のテスト |
| Create `.claude/hooks/guard_plan.py` | 計画書の Write を止める hook |
| Create `tests/hooks/test_guard_plan.py` | hook のテスト |
| Modify `.claude/settings.json`、`tests/hooks/test_settings.py` | hook の登録とその検査 |
| Modify `README.md` | 「3. 決まったら、その場で書く」と hook の表に書き足す |

---

### Task 1: 準備の判定 `setup_status.py`

**Files:**
- Create: `scripts/setup/setup_status.py`
- Test: `tests/hooks/test_setup_status.py`

**Interfaces:**
- Consumes: なし。
- Produces: `missing_items(root: Path) -> list[str]`（足りない項目。済んでいれば空のリスト。順番は下の表の順）、`main(argv: list[str]) -> int`（`root` はスクリプトの2つ上のフォルダ。足りない項目を1行ずつ表示して 1、済んでいれば「準備は済んでいます」を表示して 0）。

足りない項目の文字列（決め打ち。テストもこのとおりに書く）：

| 条件 | 文字列 |
|---|---|
| CLAUDE.md がない | `CLAUDE.md がない` |
| かっこ書きが残っている | `CLAUDE.md: プロジェクト概要の「（何を作るか、誰のためか）」が残っている` |
| 欄が空、または行がない（4つそれぞれ） | `CLAUDE.md: 「言語 / フレームワーク:」が空`（`ビルド:` `テスト:` `lint:` も同じ形） |
| check.py がない | `scripts/check.py がない` |
| 空、または代入がない | `scripts/check.py: QUICK が空`、`scripts/check.py: FULL が空` |
| status.yaml がない | `docs/status/status.yaml がない` |
| project がベースのまま、または空 | `docs/status/status.yaml: project がベースのまま` |
| README がない | `README.md がない` |
| 先頭10行に「個人開発用のベースリポジトリ」がある | `README.md: 冒頭がベースの説明のまま` |

- [x] **Step 1: 失敗するテストを書く**

  テスト用に、済んだ状態の複製を作るヘルパー `_done(tmp_path) -> Path` を置く（CLAUDE.md は「## プロジェクト概要\n\n在庫管理の Web アプリ」と、4つの欄に値を入れた行。check.py は `QUICK: list[list[str]] = [["ruff", "check", "."]]` と `FULL: list[list[str]] = [["pytest"]]`。status.yaml は `project: 在庫管理`。README は `# 在庫管理`）。

  - `test_done_clone_has_no_missing_items`：`missing_items(_done(tmp_path)) == []`
  - `test_base_templates_are_all_missing`：このリポジトリの CLAUDE.md・scripts/check.py・docs/status/status.yaml・README.md を tmp にコピーすると、`missing_items` が上の表の順に `CLAUDE.md: プロジェクト概要の「（何を作るか、誰のためか）」が残っている`、4つの欄の空、`QUICK が空`、`FULL が空`、`project がベースのまま`、`冒頭がベースの説明のまま` の9件を返す
  - `test_missing_files_are_reported`：空のフォルダでは `["CLAUDE.md がない", "scripts/check.py がない", "docs/status/status.yaml がない", "README.md がない"]`
  - `test_each_item_alone`：`_done` から1か所ずつ壊すと、その1件だけが返る（かっこ書き、`- lint:` を空、`QUICK = []`、`project: ai-team 個人開発ベース`、README の2行目に「個人開発用のベースリポジトリ」）
  - `test_blank_fields_count_as_empty`：`- テスト:　 `（全角スペースと半角スペースだけ）→ `CLAUDE.md: 「テスト:」が空`
  - `test_comment_only_slots_are_empty`：`QUICK: list[list[str]] = [\n    # e.g. ["npm", "run", "lint"]\n]` → `scripts/check.py: QUICK が空`
  - `test_main_exit_codes`：`main` を `_done` に向けて呼ぶと 0、空のフォルダでは 1 で、足りない項目が1行ずつ出る（`main` は `root` を引数で差し替えられるよう、`main(argv, root=None)` にしてよい）

- [x] **Step 2: テストが落ちることを確かめる**

  Run: `python3 tests/run_tests.py tests/hooks | grep -E "setup_status|passed"`
  Expected: `test_setup_status.py` が import できずに FAIL。

- [x] **Step 3: `scripts/setup/setup_status.py` を書く**

  check.py は実行せず `ast` で読む（`QUICK`/`FULL` への代入（`Assign` か `AnnAssign`）の値が要素のある `ast.List` なら空でない）。CLAUDE.md の欄は `^- (言語 / フレームワーク|ビルド|テスト|lint):(.*)$` の最初の一致で、値を `strip()` して空かを見る（全角スペースも `str.strip()` で消える）。status.yaml は `^project:(.*)$`。

- [x] **Step 4: テストが通ることを確かめる**

  Run: `python3 tests/run_tests.py tests/hooks | tail -3`
  Expected: 全部 PASS。

- [x] **Step 5: コミット**

  ```bash
  git add scripts/setup/setup_status.py tests/hooks/test_setup_status.py
  git commit -m "複製後の準備が済んだかを判定するスクリプトを足す"
  ```

### Task 2: 計画書の Write を止める hook と README

**Files:**
- Create: `.claude/hooks/guard_plan.py`
- Test: `tests/hooks/test_guard_plan.py`
- Modify: `.claude/settings.json`、`tests/hooks/test_settings.py`、`README.md`

**Interfaces:**
- Consumes: `setup_status.missing_items(root: Path) -> list[str]`（Task 1）、`check.is_base_repo(root: Path) -> bool`（既存）。
- Produces: `is_plan_path(root: Path, file_path: str) -> bool`（`guard_plan.py` の中。相対パスは `root` からと読み、`os.path.normpath` で正規化して、`root/docs/superpowers/plans/` の下の `.md` なら True）。

振る舞い：`tool_name` が `Write` で、`is_plan_path` が True のときだけ、`scripts/` を sys.path に足して `setup_status` と `check` を import し、判定する（それ以外では import もファイル読み込みもしない）。`root` は `AI_BASE_REPO_ROOT` があればそれ、なければ hook の2つ上のフォルダ。判定中の例外はすべて握りつぶして終了コード 0。

止めたときのメッセージ（決め打ち）：

```text
計画書を書く前に、複製後の準備を済ませてください（README の「3. 決まったら、その場で書く」）。
足りないもの:
- <missing_items の1件>
...
承認済みの設計書（docs/superpowers/specs/）を読んで書いてください。設計書にない値はユーザーに聞いてください。ダミーの値で埋めないでください。
いま何が足りないかは python3 scripts/setup/setup_status.py で確かめられます。
```

- [x] **Step 1: 失敗するテストを書く**

  テストは `run_hook("guard_plan", payload, env)` で本物のプロセスとして動かす。`env` は `os.environ` のコピーに `AI_BASE_REPO_ROOT` を足したもの。複製は `git init` と `origin` = `https://github.com/owner/app.git`、ベースはそれに `.ai-base` = `owner/app` を足したもの。準備の中身は Task 1 の `_done` と同じものをこのファイルにも置く（テストのファイルどうしで import しない）。

  - `test_blocks_plan_when_setup_missing`：空の複製で `docs/superpowers/plans/2027-01-05-x.md`（絶対パス）の Write → 終了コード 2。stderr に `README の「3. 決まったら、その場で書く」`、`CLAUDE.md がない`、`README.md がない`、`設計書にない値はユーザーに聞いてください`、`ダミーの値で埋めないでください` がすべて入る
  - `test_allows_plan_when_setup_done`：済んだ複製 → 0
  - `test_base_repo_is_never_blocked`：空のベース → 0
  - `test_relative_plan_path_is_judged`：`docs/superpowers/plans/x.md`（相対）→ 空の複製で 2
  - `test_non_plan_paths_pass`：空の複製で、`docs/superpowers/plans/notes.txt`、`docs/superpowers/specs/x.md`、`/elsewhere/docs/superpowers/plans/x.md` の Write → どれも 0
  - `test_dotdot_path_is_not_plan`：`<root>/docs/superpowers/plans/../specs/x.md` → 0
  - `test_edit_is_not_blocked`：空の複製で計画書のパスの `Edit` → 0
  - `test_malformed_input_allows`：`"{"`、`{"tool_name": "Write"}`、`{"tool_name": "Write", "tool_input": "x"}` → どれも 0
  - `test_judging_error_allows`：空の複製の CLAUDE.md に UTF-8 として読めないバイト列（`b"\xff\xfe\xfa"`）を書いて計画書を Write → 0（判定が例外になっても止めない。`setup_status` はファイルを `encoding="utf-8"` で、エラーを置き換えずに読む）
  - `test_judging_is_fast`：空の複製で計画書の Write を1回動かし、かかった時間が 1 秒未満
  - `test_settings.py` の `expected` に `("PreToolUse", "Write"): "guard_plan.py"` を足す

- [x] **Step 2: テストが落ちることを確かめる**

  Run: `python3 tests/run_tests.py tests/hooks | grep -E "guard_plan|settings|passed"`
  Expected: `test_guard_plan.py` の止めるべきテスト（2を期待するもの）と、`test_hooks_registered_and_files_exist` が FAIL。

- [x] **Step 3: `.claude/hooks/guard_plan.py` を書き、settings.json に登録する**

  settings.json の `PreToolUse` に、`guard_files` の後ろへ `{"matcher": "Write", "hooks": [{"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/guard_plan.py\""}]}` を足す。

- [x] **Step 4: テストが通ることを確かめる**

  Run: `python3 tests/run_tests.py tests/hooks | tail -3`
  Expected: 全部 PASS。

- [x] **Step 5: 品質の目標を確かめる**

  - 機能の正しさ・信頼性：Step 4 で、Task 1 と Task 2 のテストが全部通っていること。
  - 性能：`test_judging_is_fast` と `test_non_plan_paths_pass`（計画書以外では判定しない）が通っていること。
  - 使いやすさ：`test_blocks_plan_when_setup_missing` が通っていること。
  - このリポジトリ自身（ベース）で `python3 scripts/setup/setup_status.py` を動かし、9件が出て終了コード 1 になることを目で確かめる。

- [x] **Step 6: README を書き足す**

  - 「3. 決まったら、その場で書く」の見出しの下に1行：この段が済むまで、hook（`guard_plan.py`）が計画書（`docs/superpowers/plans/`）の書き込みを止める。足りないものは `python3 scripts/setup/setup_status.py` で確かめられる。
  - hook の表に1行：`guard_plan.py` ／ 計画書を書く前 ／ 複製先で、CLAUDE.md の空欄・check.py の `QUICK`/`FULL`・台帳の `project`・README の冒頭のどれかが残っていれば、計画書（`docs/superpowers/plans/` の `.md`）の書き込みを止める。ベースのリポジトリでは何もしない。

- [x] **Step 7: 全体のチェックを通す**

  Run: `python3 scripts/check.py --quick`
  Expected: 終了コード 0。

- [x] **Step 8: コミット**

  ```bash
  git add .claude/hooks/guard_plan.py tests/hooks/test_guard_plan.py .claude/settings.json tests/hooks/test_settings.py README.md
  git commit -m "複製後の準備が済むまで計画書の書き込みを止める hook を足す"
  ```
