# 進捗ダッシュボード 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 1回のコマンドで、目的・成果・課題・リスクを1枚にまとめた `build/dashboard.html` を生成する。

**Architecture:** 3つのファイルに分ける。
- `scripts/dashboard/collect.py`: 台帳、計画書、git、レビュー CSV を読み、dataclass に集計する。
- `scripts/dashboard/render.py`: 集計結果から、外部に依存しない HTML と SVG を組み立てる。
- `scripts/dashboard/build.py`: コマンドラインの入り口。

公開は `/dashboard` コマンドの手順として行い、Artifact を使う。

**Tech Stack:** Python 3 の標準ライブラリ、`git` コマンド、既存の `scripts/simple_yaml.py`、`scripts/qframework.py`、`scripts/quality-gate/evaluate.py`。

**Spec:** `docs/superpowers/specs/2026-11-29-progress-dashboard-design.md`

## Global Constraints

- Python 3 の標準ライブラリだけを使う。YAML は `scripts/simple_yaml.load_simple_yaml` で読む。
- HTML は1ファイルで完結させる。外部の CSS・JS・フォント・画像は読み込まない。グラフはインライン SVG で描く。
- ライトモードとダークモード（`prefers-color-scheme`）の両方に対応し、印刷しても読めるようにする。
- 入力がない、または壊れているときも、生成は止めない。その欄に「データなし」と出すか、先頭に警告を出す。
- 完了率は Task 単位で数える。Task の状態は「完了」「進行中」「未着手」の三つ。
- Quality Gate が条件6以外を満たしたときの表示は、「条件6以外は合格（台帳の転記は未確認）」とする。単に「合格」とは書かない。
- 3×3 の表と要約の数字は、台帳のリスクだけから作る。レビュー由来のリスクは「設計レビューから」という別の一覧に載せ、`WONT_FIX` は含めない。
- 課題として数える指摘の状態は、`OPEN` / `FIX_APPLIED` / `DISPUTED` / `BLOCKED_HUMAN` の四つ。
- `.claude/` に、特定のプロジェクトの情報を書かない。サンプルにも、特定のプロジェクト名を入れない（`scripts/ci/check_no_project_names.py` が検査する）。
- テストは `tests/dashboard/` に置き、`tests/run_tests.py` で動かす（pytest は使わない）。
- 出力先は `build/dashboard.html` とし、`build/` は `.gitignore` に加える。

## Review Focus

1. **計画書の書き方の揺れ**。`- [X]`（大文字）、字下げされたチェックボックス、最初の `### Task` より前にあるチェックボックス（無視する）、Step が1つもない Task（未着手として扱う）。→ Task 2 の `test_parse_plan_variants`
2. **HTML に埋め込む文字の扱い**。コミットの件名やリスクの文に `<`、`&`、`"` が入っていても、表示が崩れず、スクリプトとして実行もされない。→ Task 4 の `test_render_escapes_text`
3. **git リポジトリでない、またはコミットが1件もない場所**で実行しても落ちない。そのときは警告を出し、成果の欄に「データなし」と出す。→ Task 3 の `test_commits_outside_git`
4. **台帳が空、またはない**場合。`goals:` が空、`risks: []`、ファイル自体がない、のどれでも落ちない。ファイルがないときは「台帳がありません（docs/status/status.yaml）」と案内する。→ Task 1 の `test_load_status_empty_and_missing`
5. **期限を過ぎた目的**。残り日数がマイナスになるので、「期限切れ（N 日超過）」と出す。→ Task 4 の `test_render_goal_overdue`

---

### Task 1: 目的とリスクの台帳

**Files:**
- Create: `scripts/dashboard/__init__.py`（空）、`scripts/dashboard/collect.py`、`docs/status/status.yaml`
- Create: `tests/dashboard/conftest.py`（`scripts/` と `scripts/dashboard/` と `scripts/quality-gate/` を `sys.path` に加え、`REPO_ROOT` を定義する）、`tests/dashboard/test_status.py`
- Modify: `.claude/hooks/check_docs.py`（`docs/status/status.yaml` の検査を加える）、`tests/hooks/test_check_docs.py`

**Interfaces:**
- Produces:

  ```python
  IMPACT_LEVELS = ("高", "中", "低")
  RISK_STATUSES = ("監視中", "対策中", "解消")

  @dataclass
  class Goal:
      id: str
      title: str
      due: str | None  # "YYYY-MM-DD"

  @dataclass
  class Risk:
      id: str
      goal: str
      title: str
      impact: str
      likelihood: str
      countermeasure: str
      status: str
      updated: str | None

  @dataclass
  class StatusData:
      exists: bool
      project: str | None
      updated: str | None
      goals: list[Goal]
      risks: list[Risk]

  def load_status(path: Path) -> tuple[StatusData, list[str]]
  ```

  - 2つ目の戻り値は警告の一覧（日本語）。
  - ファイルがないときは `StatusData(exists=False, ...)` と空の警告を返す。
  - 読めないとき（simple_yaml の例外）は、`exists=True` で中身を空にし、警告を1件返す。

- [x] **Step 1: 失敗するテストを書く**（`tests/dashboard/test_status.py`）
  - `test_load_status_valid`: 設計書の例と同じ YAML を読む。
    - `goals[0].id == "G1"`、`goals[0].due == "2026-12-20"`
    - `risks[0].impact == "高"`、`risks[0].goal == "G1"`
    - 警告は `[]`
  - `test_load_status_unknown_goal_and_bad_values`: 次の YAML を読むと、警告が3件出て、それぞれに `R1` が含まれる。
    - `goal: G9` で、目的が存在しない
    - `impact: 特大`
    - `status: 完了`
  - `test_load_status_empty_and_missing`:
    - ファイルがない → `exists is False`、`goals == []`、`risks == []`
    - `goals:` が空で `risks: []` → `exists is True`、両方とも `[]`、警告は `[]`
  - `test_load_status_unparseable`: `goals: [a, b]`（flow 形式）→ 警告が1件、`goals == []`

- [x] **Step 2: テストが失敗することを確かめる**
  Run: `python3 tests/run_tests.py tests/dashboard`
  Expected: FAIL（`collect` が見つからない）

- [x] **Step 3: `load_status` を実装する**
  - 値の検査には `IMPACT_LEVELS` を使う。`likelihood` にも同じものを使う。
  - 必須の項目が欠けている場合も警告にする。必須は、目的では `id`・`title`、リスクでは `id`・`goal`・`title`・`impact`・`likelihood`・`status`。
  - 日付は文字列のまま持つ。

- [x] **Step 4: ひな形 `docs/status/status.yaml` を置く**
  中身は次のとおり。
  - `project:` と `updated:` は空
  - `goals: []` と `risks: []`
  - 設計書の記入例を、そのまま `#` のコメントとして書く
  - 「値の中に `#` を書かない（コメントとして消える）」という注意書き

- [x] **Step 5: テストが通ることを確かめる**
  Run: `python3 tests/run_tests.py tests/dashboard`
  Expected: 全件 PASS

- [x] **Step 6: hook に検査を加える**
  - テスト（`tests/hooks/test_check_docs.py`）を先に書く。
    - `test_status_yaml_with_bad_value_reports`: `tmp_path/docs/status/status.yaml` に `impact: 特大` のリスクを書くと、`check_docs.check_file` が `None` 以外を返す。
    - `test_valid_status_yaml_passes`: 正しい台帳なら `None` を返す。
  - 実装: `check_file` で `rel == Path("docs/status/status.yaml")` のときに `collect.load_status` を呼ぶ。警告があれば、`台帳 docs/status/status.yaml に問題があります。直してください:` に続けて警告を並べた文を返す。

- [x] **Step 7: 確かめる**
  Run: `python3 tests/run_tests.py tests/hooks && python3 tests/run_tests.py tests/dashboard`
  Expected: 全件 PASS

- [x] **Step 8: コミットする**（`目的とリスクの台帳を読み、hook で検査する`）

### Task 2: 計画書の Task の状態と「チェックが古い」警告

**Files:**
- Modify: `scripts/dashboard/collect.py`
- Create: `tests/dashboard/gitutil.py`（テスト用の補助）、`tests/dashboard/test_plans.py`

**Interfaces:**
- Consumes: なし
- Produces:

  ```python
  @dataclass
  class PlanTask:
      number: int
      title: str
      done: int
      total: int
      @property
      def state(self) -> str: ...  # "完了" | "進行中" | "未着手"

  @dataclass
  class Plan:
      path: str                # リポジトリからの相対パス
      title: str               # 最初の "# " 見出し。なければファイル名
      tasks: list[PlanTask]
      stale_commits: int       # 0 なら警告なし

  def parse_plan(text: str) -> tuple[str | None, list[PlanTask]]
  def plan_stale_commits(root: Path, rel_path: str, text: str) -> int
  def collect_plans(root: Path) -> list[Plan]   # docs/superpowers/plans/*.md をファイル名順に
  ```

- `state` の決め方:
  - `total > 0` かつ `done == total` → 完了
  - `done > 0` → 進行中
  - それ以外（`total == 0` も含む）→ 未着手

- テスト用の補助 `tests/dashboard/gitutil.py`:
  - `init_repo(path) -> None`
  - `commit(path, files: dict[str, str], message: str, date: str) -> str`
  - `date` は ISO 形式で、`GIT_AUTHOR_DATE` と `GIT_COMMITTER_DATE` に渡す。`user.name` と `user.email` はリポジトリ内に設定する。戻り値はコミットの SHA。

- [ ] **Step 1: 失敗するテストを書く**
  - `test_parse_plan_basic`: Task 1（2/2）、Task 2（1/3）、Task 3（0/1）を持つ文書を読む。
    - 状態はそれぞれ `["完了", "進行中", "未着手"]`
    - タイトルは `# ` 見出しの文字列
  - `test_parse_plan_variants`:
    - `- [X]` は完了として数える
    - `  - [x]`（字下げあり）も数える
    - 最初の `### Task` より前の `- [ ]` は数えない
    - Step のない `### Task 4: 空` は `total == 0` で、状態は `"未着手"`
  - `test_stale_commits_counts_only_mentioned_files`: 一時リポジトリを作る。
    1. 計画書（`src/a.py` を本文で参照し、`- [ ]` が1つある）と `src/a.py`、`src/b.py` をコミットする
    2. `src/a.py` を変えるコミットを2件作る
    3. `src/b.py` を変えるコミットを1件作る

    この状態で `plan_stale_commits` は `2` を返す。
  - `test_stale_commits_zero_when_all_done`: 同じ状況でも、全 Step が `- [x]` なら `0` を返す。
  - `test_stale_commits_uncommitted_plan`: まだコミットされていない計画書なら `0` を返す。

- [ ] **Step 2: テストが失敗することを確かめる**
  Run: `python3 tests/run_tests.py tests/dashboard`
  Expected: 新しいテストが FAIL

- [ ] **Step 3: 実装する**
  - 見出しは正規表現 `^###\s+Task\s+(\d+):\s*(.+)$` で拾う。
  - チェックボックスは `^\s*- \[([ xX])\]` で拾う。
  - `plan_stale_commits` の流れ:
    1. 未完了の Task がなければ `0` を返す。
    2. `git log -1 --format=%H -- <rel_path>` で、計画書の最後のコミットを得る。なければ `0` を返す。
    3. 本文のバッククォートの中身のうち、`git ls-files` に載っているファイルを集める（計画書自身は除く）。
    4. `git rev-list --count <sha>..HEAD -- <files>` の値を返す。
    5. 対象のファイルがない場合や、git が失敗した場合は `0` を返す。

- [ ] **Step 4: テストが通ることを確かめる**
  Run: `python3 tests/run_tests.py tests/dashboard`
  Expected: 全件 PASS

- [ ] **Step 5: コミットする**（`計画書の Task の状態と、チェックが古い計画書を集計する`）

### Task 3: コミット履歴とレビュー CSV、Quality Gate、全体の集計

**Files:**
- Modify: `scripts/dashboard/collect.py`
- Create: `tests/dashboard/test_commits_reviews.py`

**Interfaces:**
- Consumes:
  - Task 1 の `load_status`、`StatusData`
  - Task 2 の `collect_plans`、`Plan`
  - `qframework.read_csv_strict`、`REVIEW_CSV_COLUMNS`、`TRACEABILITY_CSV_COLUMNS`、`SchemaViolation`
  - `evaluate.evaluate(review_rows, trace_rows, ledger_verified_by)`。`scripts/quality-gate/` を `sys.path` に加えて import する。
- Produces:

  ```python
  UNRESOLVED_STATUSES = ("OPEN", "FIX_APPLIED", "DISPUTED", "BLOCKED_HUMAN")
  GATE_PASS_EXCEPT_LEDGER = "条件6以外は合格（台帳の転記は未確認）"
  GATE_FAIL = "不合格"
  GATE_UNKNOWN = "判定できず"

  @dataclass
  class Commit:
      sha: str      # 短い SHA
      date: str     # "YYYY-MM-DD"
      subject: str

  @dataclass
  class ReviewDoc:
      csv_path: str
      project: str | None
      document: str                    # "<doc>.md"
      by_status: dict[str, int]
      unresolved_by_severity: dict[str, int]
      gate: str                        # 上の3つの定数のどれか
      gate_reasons: list[str]          # 条件6の理由は含めない
      review_risks: list[dict[str, str]]  # ACCEPTED_RISK の行と、未解決の Critical/High の行

  @dataclass
  class Dashboard:
      project: str
      generated_at: str                # "YYYY-MM-DD HH:MM"
      last_commit: Commit | None
      warnings: list[str]
      status: StatusData
      plans: list[Plan]
      commits: list[Commit]            # 新しい順
      weekly: list[tuple[str, int]]    # (週の月曜 "YYYY-MM-DD", 件数)。古い順に 12 週
      reviews: list[ReviewDoc]

  def collect_commits(root: Path) -> tuple[list[Commit], list[str]]
  def weekly_counts(commits: list[Commit], today: date, weeks: int = 12) -> list[tuple[str, int]]
  def collect_reviews(root: Path) -> tuple[list[ReviewDoc], list[str]]
  def collect(root: Path, now: datetime) -> Dashboard
  ```

- [ ] **Step 1: 失敗するテストを書く**
  - `test_collect_commits_and_weekly`: 一時リポジトリに、2026-11-16、2026-11-18、2026-11-25 のコミットを作る。
    - `collect_commits` は3件を新しい順に返す
    - `weekly_counts(..., today=date(2026,11,29), weeks=3)` は `[("2026-11-09",0),("2026-11-16",2),("2026-11-23",1)]` を返す
  - `test_commits_outside_git`: git でない `tmp_path` に対して、`([], [警告1件])` を返す。コミットが0件の `git init` 直後でも、`[]` を返して落ちない。
  - `test_collect_reviews_gate_except_ledger`:
    - 用意するもの: `reviews/p1/arch.review.csv` に `CLOSED` の Medium が1行、`traceability/p1.csv` に REQ と DES の対応が1行
    - 結果: `gate == GATE_PASS_EXCEPT_LEDGER`、`document == "arch.md"`、`project == "p1"`、`gate_reasons == []`
  - `test_collect_reviews_fail_and_risks`:
    - 用意するもの: `OPEN` の High が1行、`ACCEPTED_RISK` の Low が1行、`WONT_FIX` の Critical が1行
    - 結果: `gate == GATE_FAIL`。`review_risks` は OPEN High と ACCEPTED_RISK の2行で、WONT_FIX は含まない。`unresolved_by_severity == {"High": 1}`
  - `test_collect_reviews_no_traceability`: traceability の CSV がないとき、`gate == GATE_UNKNOWN`
  - `test_collect_reviews_bad_schema`: 列が壊れた CSV は結果に含めず、警告を1件出す。
  - `test_collect_project_name`:
    - 台帳の `project` があれば、それを使う
    - なければ `root` のディレクトリ名を使う
    - `warnings` に、台帳の警告とコミットの警告が合わさっている

- [ ] **Step 2: テストが失敗することを確かめる**
  Run: `python3 tests/run_tests.py tests/dashboard`
  Expected: 新しいテストが FAIL

- [ ] **Step 3: 実装する**
  - コミット: `git log --format=%h%x09%as%x09%s` を使う。
  - 週の区切り: 月曜始まりとする（`today` の週を最後にする）。
  - レビュー CSV のパス: `reviews/<project>/<doc>.review.csv` に当てはまるものだけ、`project` を決める。`reviews/` 直下にある CSV は `project=None` とし、gate は `GATE_UNKNOWN` にする。
  - gate の判定:
    1. `evaluate(rows, trace_rows, None)` を呼ぶ。
    2. 失敗の理由のうち、`"ledger transcription (condition 6)"` で始まるものを取り除く。
    3. 残りが空なら `GATE_PASS_EXCEPT_LEDGER`、そうでなければ `GATE_FAIL` とする。
  - 計画書で `stale_commits > 0` のものは、`collect` の中で `warnings` に `"<path>: チェックが古い可能性あり（その後のコミット N 件）"` として加える。

- [ ] **Step 4: テストが通ることを確かめる**
  Run: `python3 tests/run_tests.py tests/dashboard`
  Expected: 全件 PASS

- [ ] **Step 5: コミットする**（`コミット履歴、レビュー指摘、Quality Gate を集計する`）

### Task 4: HTML の組み立てと build コマンド

**Files:**
- Create: `scripts/dashboard/render.py`、`scripts/dashboard/build.py`、`tests/dashboard/test_render.py`
- Modify: `scripts/check.py`（`QUICK` に `[sys.executable, "tests/run_tests.py", "tests/dashboard"]` を加える）、`.gitignore`（`build/` を加える）

**Interfaces:**
- Consumes: Task 3 の `Dashboard`、`collect`
- Produces:
  - `render(d: Dashboard, today: date) -> str`（HTML 全文）
  - `build.main(argv: list[str]) -> int`
    - 引数: `--root`（既定はリポジトリのルート）、`--out`（既定は `<root>/build/dashboard.html`）
    - 出力先のパスと警告を標準出力に表示する。警告があっても `0` を返す。

- [ ] **Step 1: 失敗するテストを書く**（`Dashboard` は手で組み立てる）
  - `test_render_sections_in_order`: `"目的"`、`"成果"`、`"課題"`、`"リスク"` の見出しが、この順に現れる。
  - `test_render_escapes_text`: コミットの件名を `<script>alert(1)</script> & "x"` にしても、HTML に `<script>alert` が含まれず、`&lt;script&gt;` が含まれる。
  - `test_render_no_external_resources`: `src="http`、`href="http`、`@import`、`<script src` のどれも含まない。
  - `test_render_empty_data`: すべて空の `Dashboard` で落ちない。「データなし」が出て、台帳がないときの案内 `docs/status/status.yaml` が含まれる。
  - `test_render_goal_overdue`: `due="2026-11-20"`、`today=date(2026,11,29)` のとき、`期限切れ（9 日超過）` が含まれる。期限前なら `残り N 日` が出る。
  - `test_render_risk_matrix_and_counts`:
    - 台帳のリスク: 影響「高」が2件（うち1件は `status="解消"`）、影響「中」が1件
    - 要約の「影響度『高』のリスク」は `1` と表示する（解消済みは数えない）
    - 3×3 の表の、該当するマスの件数が正しい（マスに `data-cell="高-中"` などの属性を付けて調べる）
  - `test_render_gate_label`: `GATE_PASS_EXCEPT_LEDGER` の文書があると、その文言がそのまま出る。`>合格<` だけの表示は出ない。
  - `test_build_writes_file`: `tmp_path` を `--root` にして `main` を呼ぶと、`build/dashboard.html` ができて、`0` を返す。

- [ ] **Step 2: テストが失敗することを確かめる**
  Run: `python3 tests/run_tests.py tests/dashboard`
  Expected: 新しいテストが FAIL

- [ ] **Step 3: `render` を実装する**
  - 画面の並びは、設計書の「画面」のとおりにする。
    1. 見出し
    2. 警告
    3. 目的
    4. 要約の数字（Task の完了率、未解決の指摘の件数、影響度「高」で未解消のリスクの件数）
    5. 成果
    6. 課題
    7. リスク
  - グラフ:
    - 計画ごとの完了率: 横棒
    - 週ごとのコミット数: 棒
    - 指摘の状態の内訳: 積み上げ棒
    - いずれも SVG を Python で組み立てる。
  - 表示するデータの文字列は、すべて `html.escape` を通す。
  - 各欄に、どのファイルから取ったかを小さく添える。
  - 直近のコミットの一覧は 15 件までにする。

- [ ] **Step 4: `build.py` を書き、`check.py` と `.gitignore` を変える**

- [ ] **Step 5: テストが通ることを確かめる**
  Run: `python3 scripts/check.py --quick`
  Expected: 全件 PASS

- [ ] **Step 6: このリポジトリで実際に生成して、目で確かめる**
  - Run: `python3 scripts/dashboard/build.py`
  - Expected: `build/dashboard.html` ができる。
  - 確かめる内容（ブラウザのスクリーンショットで見る）:
    - publish-and-trial の Task 2〜5 が「完了」、Task 1 と Task 6 が「未着手」になっている。
    - personal-dev-base に「チェックが古い可能性あり」が出ている。
    - ライトモードとダークモードの両方で読める。

- [ ] **Step 7: コミットする**（`ダッシュボードの HTML を生成する`）

### Task 5: `/dashboard` コマンドと運用ルール

**Files:**
- Create: `.claude/commands/dashboard.md`
- Modify: `CLAUDE.md`（「進め方」に2行加える）、`README.md`（「中身」の表に1行、使い方の節を1つ）
- Test: `tests/hooks/test_settings.py` のような既存の検査は不要。`check_no_project_names.py` が通ることで確かめる。

- [ ] **Step 1: `.claude/commands/dashboard.md` を書く**
  - frontmatter: `description: 進捗ダッシュボード（目的・成果・課題・リスク）を生成し、求められたら Artifact で公開する`
  - 手順:
    1. `python3 scripts/dashboard/build.py` を実行する。
    2. 出てきた警告を、そのままユーザーに伝える。
    3. 台帳がない、または古いときは、リスクと目的を書くよう提案する（書くかどうかはユーザーが決める）。
    4. ユーザーが公開を求めたときだけ、`build/dashboard.html` を Artifact で公開してリンクを返す。公開は毎回確認する。上司が開けない場合は、HTML ファイルを直接渡すよう案内する。

- [ ] **Step 2: CLAUDE.md の「進め方」に次の2行を加える**
  - `計画書の Step を終えたら、その場でチェック（- [x]）を付けてから次へ進む。進捗ダッシュボードの数字がこれで決まる。`
  - `作業中に、目的の達成を妨げるおそれ（リスク）に気づいたら、docs/status/status.yaml への追記を提案する。追記するかどうかはユーザーが決める。`

- [ ] **Step 3: README を更新する**
  - 「中身」の表に、ダッシュボードの行を加える。
  - 「進捗ダッシュボード」の節を加える。中身は、生成のコマンド、台帳の場所、公開のしかた。

- [ ] **Step 4: 確かめる**
  Run: `python3 scripts/check.py && python3 scripts/ci/check_no_project_names.py`
  Expected: どちらも成功

- [ ] **Step 5: コミットする**（`/dashboard コマンドと、チェックとリスクの運用ルールを加える`）
