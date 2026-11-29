# 高・中の課題の対応 実装計画

- 日付: 2026-11-29
- 元: 「ai-team 個人開発ベース：実績と課題」の課題表と今後の方針（着手の順番 2・3）
- 決定（ユーザー、2026-11-29）:
  1. 要求仕様書の Quality Gate: 文書種別の設定で、外す条件を指定できるようにする
  2. 台帳の目的: 「最初の実プロジェクトを、このベースから複製して始める」
  3. ブランチ保護: 設定する。管理者にも適用する。複製先用のスクリプトも作る
  4. check と CI: 複製先のコマンド枠が空なら失敗にする。CI は push と PR で分ける。Quality Gate の CI 必須化は後回し

## 判断（設計者）

- 文書の種別は文書本体に書かれていない。そのため `config/projects/<project>.yaml` の `documents:`（文書ファイル名 → 文書種別）で対応を持つ。`/design` の新規作成時に追記し、`/quality-gate` とダッシュボードがこれを読む。
- 外せる条件は、機械で判定する条件に限る。条件6（台帳の転記）と人の承認に関わる条件は外せない。
- ベースのリポジトリかどうかは、目印ファイル `.ai-base` に書いた `owner/repo` と、`git remote get-url origin` を比べて決める。Template で複製した先では origin が変わるので、目印を消し忘れても免除されない。
- category の値は、レビュー観点の `id`（共通観点と、文書種別のレンズ）とする。
- 番号（review_id）を振るのは、`/review` コマンドが呼ぶ `assign_ids.py` だけ。Agent B はスクリプトを呼ばない。

### Task 1: 要求仕様書の Quality Gate を文書種別で外せるようにする

- [x] Step 1: `evaluate()` に外す条件の引数を加える。テストを先に書く
- [x] Step 2: `evaluate.py --document-type` で `config/document-types/` の `skip_close_conditions` を読む
- [x] Step 3: `requirements-spec.yaml` に `skip_close_conditions: [requirement_coverage_100]` を書き、`validate_configs.py` で値を検査する
- [x] Step 4: `config/projects/example.yaml` に `documents:` を加え、`/quality-gate` と `/design` の手順を直す
- [x] Step 5: ダッシュボードの Quality Gate 判定も `documents:` を使う

### Task 2: 複製先のコマンド枠が空なら check.py を失敗にする

- [x] Step 1: `check.py` を、ベースのテスト（`BASE`）と複製先の枠（`QUICK` / `FULL`）に分ける。テストを先に書く
- [x] Step 2: 目印ファイル `.ai-base` による免除
- [x] Step 3: README の「複製後にやること」を直す

### Task 3: CI を push と PR で分ける

- [x] Step 1: feature ブランチへの push は形式チェックと `--quick`、PR と main への push は全部
- [x] Step 2: README の CI の説明を直す

### Task 4: 手順書の残りの食い違い

- [x] Step 1: 採番の担当を `/review` コマンドに統一する（doc-review SKILL）
- [x] Step 2: 初回レビューにも ledger の転記確認を入れる
- [x] Step 3: category の値の一覧（観点の id）を定め、`validate_csv.py --document-type` で検査する
- [x] Step 4: OPEN の指摘を取り出すスクリプト `list_open.py`
- [x] Step 5: ledger CSV の検証スクリプト `validate_ledger.py` と、編集直後の hook での検査

### Task 5: 目的とリスクの台帳

- [x] Step 1: `docs/status/status.yaml` に目的とリスクの下書きを書く（内容はユーザーが確認する）

### Task 6: 複製先で hook が効くかを確かめる

- [x] Step 1: 手元の一時フォルダに複製し、複製先の hook と check.py の挙動を確かめる

### Task 7: ブランチ保護

- [x] Step 1: 複製先でも使える設定スクリプト `scripts/setup/protect_main.sh`
- [ ] Step 2: このリポジトリの main に設定し、設定内容を確かめる
