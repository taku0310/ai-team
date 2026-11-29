# 公開・残課題の修正・試用 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ベースを GitHub に PR として出し、安く直せる残課題を直す。使い捨ての試作で一度ひととおり通し、見つかった問題も同じ PR で直す。

**Architecture:** 作業はすべて `feature/personal-dev-base` に積む。試作はリポジトリの外（scratchpad）に複製した別リポジトリで行い、GitHub には出さない。

**Tech Stack:** Python 3 標準ライブラリ、GitHub CLI（gh）、GitHub Actions、Claude Code（文書レビュー基盤の Agent）

**Spec:** `docs/superpowers/specs/2026-11-28-publish-and-trial-design.md`

## Global Constraints

- 追加依存なし（Python 3 標準ライブラリのみ、pytest 不使用）。テストは `python3 tests/run_tests.py <dir>`。
- `gh auth login` はユーザーが行う。マージと Template repository の設定もユーザーが行う。
- PR は draft で作る。
- 直さないもの: `bash -c` / `$(...)` の中身の検査、`.env.example` の Read 禁止。
- 試作物は GitHub に出さない。ベースに持ち込むのは修正だけ。

## Review Focus

1. **タイムアウトしたチェックの孫プロセス**（`sh -c 'sleep 30'` のようなもの）が、Stop hook の終了後に残らない。→ Task 3 `test_timeout_kills_grandchildren`
2. **`rm -rf ..` や `rm -rf ${HOME}/` を止めるようにしても、`rm -rf ../build` や `rm -rf ./..foo` は通る。** → Task 4 `test_new_rm_targets_do_not_overblock`
3. **CI の起動条件を変えても、`main` への push と PR の両方でジョブが走る。** → Task 5 の YAML 検証
4. **試作で `scripts/check.py` を複製直後に実行すると、緑になる。** → Task 6 Step 3
5. **試作の中で hook が普段の作業を止めない。** 止められたら、そのコマンドと理由を記録する。→ Task 6 Step 5

---

### Task 1: gh を入れて、PR を出す

- [ ] **Step 1:** `brew install gh` を実行する。Expected: `gh --version` が表示される。
- [ ] **Step 2:** ユーザーに `gh auth login` の実行を頼み、終わるのを待つ。Expected: `gh auth status` で Logged in。
- [ ] **Step 3:** `git push -u origin feature/personal-dev-base`
- [ ] **Step 4:** `gh pr create --draft --base main --title "個人開発ベースを作る" --body <下記>`
  - 本文に入れるもの: 概要、中身の表、テスト件数、レビューで直した点、後続の修正（Task 3〜6）も同じ PR に積むこと、最後に `🤖 Generated with [Claude Code](https://claude.com/claude-code)`。
- [ ] **Step 5:** `gh pr checks --watch`。Expected: `check` が pass。失敗したらログを読んで直す（systematic-debugging）。

### Task 2: 設計書の「本PoC」参照を直す

**Files:** Modify `docs/ai-design-review-framework.md`（`grep -n 'PoC\|本セッション'` で見つかる行）

- [x] **Step 1:** 存在しない文書（`system-architecture.md` §4、§15、`system-requirements.md` §6 など）を指す文を、「例: 」などの一般的な書き方に直す。経緯だけを述べている文は、「あるプロジェクトでの実例」として残してよい。
- [x] **Step 2:** Run: `grep -n 'system-architecture.md\|system-requirements.md\|本PoC' docs/ai-design-review-framework.md`。Expected: 存在しない文書への参照が残っていない。
- [x] **Step 3:** `python3 scripts/check.py` が成功することを確かめてコミットする。

### Task 3: Stop hook のタイムアウトで、孫プロセスまで止める

**Files:** Modify `.claude/hooks/stop_check.py`、Test `tests/hooks/test_stop_check.py`

**Interfaces:**
- 関数の形は変えない。
- `subprocess.Popen(..., start_new_session=True)` で起動する。タイムアウトしたら `os.killpg(proc.pid, signal.SIGKILL)` で止め、そのあと `wait()` する。
- Windows（`os.killpg` がない環境）では、`proc.kill()` にフォールバックする。

- [x] **Step 1: 失敗するテストを書く**

```python
def test_timeout_kills_grandchildren(tmp_path):
    marker = tmp_path / "survived"
    cmd = f"sh -c \"sleep 3; touch {marker}\""
    r = run_hook("stop_check", {"stop_hook_active": False}, env=_env(cmd, AI_BASE_CHECK_TIMEOUT="1"))
    assert r.returncode == 0
    import time; time.sleep(4)
    assert not marker.exists()
```

- [x] **Step 2:** `python3 tests/run_tests.py tests/hooks`。Expected: このテストだけ FAIL（marker ができる）。
- [x] **Step 3:** 実装する。
- [x] **Step 4:** `python3 tests/run_tests.py tests/hooks`。Expected: 全件 PASS。
- [x] **Step 5:** コミットする。

### Task 4: rm の危険な対象を増やす

**Files:** Modify `.claude/hooks/guard_bash.py`（`DANGEROUS_RM_TARGETS`）、Test `tests/hooks/test_guard_bash.py`

- [x] **Step 1: 失敗するテストを書く**

```python
def test_more_dangerous_rm_targets():
    for c in ["rm -rf ..", "rm -rf ../", "rm -rf ${HOME}/", "rm -rf $HOME/*", "rm -rf ~/*", "/bin/rm -rf /"]:
        assert guard_bash.check_command(c) is not None, c

def test_new_rm_targets_do_not_overblock():
    for c in ["rm -rf ../build", "rm -rf ./..foo", "rm -rf $HOME/tmp/cache"]:
        assert guard_bash.check_command(c) is None, c
```

- [x] **Step 2:** テストを実行する。Expected: `test_more_dangerous_rm_targets` が FAIL。
- [x] **Step 3:** `DANGEROUS_RM_TARGETS` に `..`、`../`、`${HOME}/`、`${HOME}/*`、`$HOME/*` を加える。
- [x] **Step 4:** テストを実行する。Expected: 全件 PASS。
- [x] **Step 5:** README の hook の表の `guard_bash.py` の行に `..` を加えて、コミットする。

### Task 5: CI の起動条件と permissions

**Files:** Modify `.github/workflows/ci.yml`

- [x] **Step 1:** `on:` を `push: branches: ["main"]` と `pull_request:` にする。トップレベルに `permissions: contents: read` を加える。
- [x] **Step 2:** Run: `ruby -ryaml -e 'y=YAML.load_file(".github/workflows/ci.yml"); p y[true] || y["on"]; p y["permissions"]'`。Expected: `push` が main のみ、`pull_request` がある、`permissions` が `{"contents"=>"read"}`。
- [x] **Step 3:** コミットしてプッシュする。`gh pr checks --watch` で、pull_request の実行だけが走り、pass することを確かめる。

### Task 6: 試作で試す

作業フォルダ: `$SCRATCH/trial-kakeibo`（`$SCRATCH` = この会話の scratchpad）

- [ ] **Step 1:** `git clone /Users/nakazawatakuma/Public/github/ai-team $SCRATCH/trial-kakeibo -b feature/personal-dev-base` で複製し、`git remote remove origin` する。
- [ ] **Step 2:** README の「複製後にやること」を上から実行する。
  - CLAUDE.md を「家計簿 Web アプリ（架空）」で埋める。
  - `config/projects/kakeibo.yaml` を作る。
  - ベース専用のチェックを消す。
  - `docs/superpowers/` を空にする。
- [ ] **Step 3:** `python3 scripts/check.py` を実行する。Expected: 成功。失敗したら、README の手順の抜けとして記録する。
- [ ] **Step 4:** 要求の入力として `docs/system-concept.md` を書く。架空の家計簿アプリの、目的・利用者・主な機能3〜5個を、半ページ程度で。
- [ ] **Step 5:** 試作のフォルダの中で `/run-cycle requirements_spec kakeibo` の手順を実行する。
  - `.claude/commands/run-cycle.md` の状態遷移に従う。
  - design-agent / review-agent はサブエージェントとして起動し、作業ディレクトリを試作のフォルダにする。
  - BLOCKED か COMPLETED に達するまで、または `max_iterations` に達するまで続ける。
  - 次のことを記録する。
    - どの状態で止まったか
    - hook に止められたコマンドと理由
    - スクリプトのエラー
    - 手順書と実際の動きの食い違い
- [ ] **Step 6:** 記録した問題のうち、ベース側の不具合は、ベースのリポジトリで直す。
  - hook やスクリプトの不具合は、テストを先に書いてから直す。
  - 手順書の不具合は、文書を直す。
  - それぞれコミットしてプッシュする。
- [ ] **Step 7:** 結果を「ai-team 個人開発ベース：実績と課題」ドキュメントに追記する（「試用の結果」の節を追加する。課題の表と次にやることも更新する）。
- [ ] **Step 8:** `gh pr checks --watch` で緑を確かめ、ユーザーにマージと Template repository の設定を頼む。
