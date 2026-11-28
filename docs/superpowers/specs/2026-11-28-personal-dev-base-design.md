# 個人開発ベース（ai-team）設計書

- 日付: 2026-11-28
- 対象リポジトリ: `ai-team`（`main` ブランチ）

## 1. 目的と背景

新しいプロジェクトを始めるたびに、同じ準備（Claude Code のエージェント定義、設計ドキュメントの型、CI、CLAUDE.md、`.gitignore`）を手作業で作り直している。これをなくすため、`ai-team` を **どのプロジェクトでも最初に複製して使う、言語非依存のベース** にする。

対象のプロジェクトは Web アプリ、iPhone アプリ、ソフト PLC など幅広い。そのためベースには言語・ビルド系に依存するものを入れず、**AI との開発の進め方と、その守り方** だけを入れる。

実際に既存リポジトリ（`soft-program-app`、`velocity-dashboard`、`gazebo-keyboard-control`、`ai-scrum-main`、`book-meter`）で毎回作り直されていたもの:

- `.claude/agents/` のレビュー役・テスト役・設計役
- `docs/` の要件・アーキテクチャ・ADR
- `.github/workflows/ci.yml`
- CLAUDE.md
- `.gitignore`

## 2. ゴール / 非ゴール / アンチゴール

**ゴール**
- 新プロジェクトを、このリポジトリを複製するだけで、次の状態から始められる
  - Superpowers が有効
  - 文書レビュー基盤が使える
  - hook が効いている
  - CI が緑
- 普段の開発は Superpowers の流れ（brainstorming → writing-plans → TDD → レビュー）で進める
- 設計書をきちんと残したいプロジェクト（ソフト PLC など）では、文書レビュー基盤（`/design` `/review` `/fix` `/re-review` `/quality-gate` `/run-cycle`）を使える
- hook で、危ない操作の防止・文書の形式検査・作業終了時のチェックを自動で行う
- CI で、ベース自身（レビュー基盤のスクリプト、hook）のテストと、複製先のテストの入り口を回す

**非ゴール**
- 言語・スタックごとのひな形（Next.js、Xcode プロジェクト、CODESYS/TwinCAT プロジェクトなど）。複製先で足す
- スクラム自動化（`ai-scrum-main` 系）、GitHub Copilot 向け設定
- Bitbucket Pipelines（使わない）
- ベースを更新したときに、複製済みのプロジェクトへ自動で反映する仕組み

**アンチゴール**（技術的に動いても失敗とみなすもの）
- 小さな Web アプリでも、文書レビュー基盤を使わないと先に進めない（基盤は使いたいときだけ使う）
- hook が普段の作業を頻繁に止める、または遅くする
- ベースの中に特定プロジェクト固有の情報（用語・制約・`softplc` 等の名前）が残っている
- 複製した直後に CI が赤い

## 3. 制約

- **GitHub のみ**。CI は GitHub Actions。
- **追加依存なし**。hook・スクリプト・テストは Python 3 の標準ライブラリだけで書く。移植元のレビュー基盤も同じ方針で、pytest も使わない。テストは既存の `run_tests.py` 方式で動かす。
- **Claude Code 前提**。Superpowers はプロジェクト設定で有効化する。
  - `.claude/settings.json` に `"enabledPlugins": {"superpowers@claude-plugins-official": true}` を書く
  - `claude-plugins-official` マーケットプレイスに `superpowers` があることは確認済み
- **複製の方法**。GitHub では自分のリポジトリを同じアカウントに fork できない。そのため「fork」ではなく、**GitHub の Template repository 機能（Use this template）** で複製する前提にする。README に手順を書く。テンプレート化の設定変更はユーザーが GitHub 上で行う。
- 作業環境は macOS / Linux を主とする。hook の起動コマンドは `python3`（Windows で使う場合の注意は README に書く）。

## 4. 検討したアプローチ

| 案 | 内容 | トレードオフ |
|---|---|---|
| **A. Superpowers ＋ ウォーターフォール文書レビュー（採用）** | 普段は Superpowers、設計書を残したいときだけ文書レビュー基盤を使う | 手元の Claude Code 資産をそのまま活かせ、プロジェクトの重さに合わせられる。スクラムは使えない |
| B. 文書レビューを全プロジェクトで必須 | 毎回、要件定義書から段階的に作る | 品質と追跡性は最高。小さなアプリでは重すぎる |
| C. スクラム中心 | `ai-scrum-main` を Claude Code 向けに作り直す | 移植コストが大きい。一人で仮想メンバーを回すのは手間に見合わない |

ユーザーは A を選んだ。理由は、作るものが幅広く、必要な重さが毎回違うため。

## 5. 決まった構成

### 5.1 ディレクトリ構成

```text
README.md                         ベースの説明、複製手順、複製後にやること
CLAUDE.md                         共通ルール（下記 5.2）＋複製先で埋める欄
.gitignore                        言語非依存の共通分（OS・エディタ・.env・Python キャッシュ等）
.claude/
  settings.json                   Superpowers 有効化、hook 登録、permissions.deny
  hooks/                          hook スクリプト（下記 5.3）
  agents/                         design-agent / review-agent / traceability-auditor（移植）
  commands/                       design / review / fix / re-review / quality-gate / run-cycle（移植）
  skills/                         doc-design / doc-review / doc-quality-common /
                                  review-management / version-management（移植）
config/
  document-types/*.yaml           文書種別の定義（移植、汎用のまま）
  projects/example.yaml           プロジェクト設定のひな形（softplc 用を汎用化）
docs/
  ai-design-review-framework.md   文書レビュー基盤の設計の正本（移植、汎用化）
  adr/0000-template.md            ADR のひな形
  superpowers/specs/              Superpowers の設計書置き場（本書）
reviews/.gitkeep                  レビュー CSV 置き場（空）
traceability/.gitkeep             トレーサビリティ CSV 置き場（空）
scripts/
  check.py                        複製先のチェックの共通入り口（下記 5.4）
  qframework.py, simple_yaml.py   移植
  review-management/ quality-gate/ traceability/   移植
tests/
  quality-framework/unit/         移植したレビュー基盤のテスト
  hooks/                          hook のテスト（新規）
.github/workflows/ci.yml          CI（下記 5.5）
```

### 5.2 文書レビュー基盤の移植

移植元は `../soft-program-app`（`.claude/`、`config/`、`scripts/`、`tests/quality-framework/`、`docs/ai-design-review-framework.md`）。

- **汎用部分はそのまま持ってくる**: Agent・Skill・Command 定義、文書種別の設定、スクリプト、単体テスト
- **プロジェクト固有の部分は外す**
  - `config/projects/softplc-digital-twin.yaml` → 同じキー構造の `example.yaml` に置き換える（値はプレースホルダ）
  - `traceability/softplc-digital-twin.csv`、実際の設計書、レビュー CSV → 持ってこない
  - `softplc` 等への言及が残っているファイル（`.claude/commands/design.md`、`scripts/traceability/check_coverage.py`、`scripts/quality-gate/loop_guard.py`、`scripts/quality-gate/evaluate.py`）→ 汎用化する
  - `docs/ai-design-review-framework.md` の §9「今回のPoCへの適用」など PoC 固有の節 → 削るか、一般的な適用例に書き換える
- **移植後も、移植元の単体テストがすべて通ること**

CLAUDE.md は新しく書き、短く保つ。基盤を使わない小さなアプリでも常に読み込まれるため。次の内容を入れる:

- 進め方の使い分け
  - 普段は Superpowers
  - 設計書を残すときは `/run-cycle` など
- `.claude/` と `config/` の境界ルール（移植元 CLAUDE.md から）
- 誠実さの原則（完了を偽らない）
- 文書レビュー基盤の詳しいルールへのリンク（下記）
- 複製先が埋める欄
  - プロジェクト概要
  - 使う言語・ビルド・テストコマンド
  - 固有の制約

**文書レビュー基盤の詳しいルールは別ファイルに分ける**（判断: 設計者）。移植元 CLAUDE.md の大部分は基盤の運用ルールで、Agent の独立起動、Status 遷移図、CLOSE 権限などがある。これを `docs/ai-design-review-rules.md` に移す。移植するスクリプト・テスト・Skill・Command の中で「CLAUDE.md の〜」と参照している箇所（`qframework.py`、`transition.py`、`test_transition_rules.py` など）は、このファイルを指すように書き換える。CLAUDE.md からは1行でリンクする。

### 5.3 hook

すべて `.claude/hooks/` の Python スクリプトで、`.claude/settings.json` に登録する。各 hook は stdin の JSON を読み、ブロックするときは exit 2 と理由（stderr）を返す。

| hook | イベント | 内容 |
|---|---|---|
| `guard_bash.py` | PreToolUse（Bash） | 危ないコマンドを止める。①ルート・ホーム・リポジトリ全体などの広範囲な `rm -rf`、②`main`/`master` への強制プッシュ（`--force` / `-f`。`--force-with-lease` で別ブランチへは許可）、③`.env`・秘密鍵（`*.pem`、`id_rsa*` 等）の中身を読む・送るコマンド |
| `guard_files.py` | PreToolUse（Read / Edit / Write） | `.env`、`*.pem`、`*.key`、`id_rsa*` 等の秘密情報ファイルの読み書きを止める。`.env.example` は許可 |
| `check_docs.py` | PostToolUse（Edit / Write） | 編集されたファイルが `reviews/*.csv` ならレビュー CSV 検査（移植した `validate_csv.py`）を、`config/**/*.yaml` なら YAML の読み込み検査を走らせる。違反は exit 2 で AI に返して直させる。それ以外のファイルでは何もしない |
| `stop_check.py` | Stop | `scripts/check.py --quick` を実行。失敗したら exit 2 で AI に結果を返す。入力の `stop_hook_active` が true のときはブロックしない（無限ループ防止）。60 秒でタイムアウトし、そのときはブロックせずに「時間切れでチェックを打ち切った」と警告だけ出す（判断: 設計者。重いビルドで作業が止まらないようにするため） |

`.claude/settings.json` の `permissions.deny` にも秘密情報ファイルの Read を入れて、hook と二重で守る。

### 5.4 `scripts/check.py`（チェックの共通入り口）

- 複製先が、自分の言語のチェックコマンド（lint・ビルド・テスト）を書き込む場所。ファイル冒頭に **2つのリスト** を設ける（判断: 設計者）。
  - `QUICK`: 数秒〜数十秒で終わる軽いもの（lint、速い単体テスト）。Stop hook が `--quick` で呼ぶ
  - `FULL`: `QUICK` に加えて重いもの（フルビルド、結合テスト）。CI が引数なしで呼ぶ
- ベース状態では、どちらのリストにもベース自身のテスト（レビュー基盤の単体テストと hook のテスト）が入っている。
- 終了コードで成否を返す。

### 5.5 CI（`.github/workflows/ci.yml`）

- トリガー: すべてのブランチへの push と pull_request
- 実行環境: ubuntu-latest、Python 3（`actions/setup-python`）
- ジョブ（またはステップ）:
  1. 設定ファイルの形式チェック。`.claude/settings.json` などの JSON と、`config/` 以下の YAML を読み込めるか
  2. レビュー基盤の単体テスト
  3. hook のテスト。危ないコマンド・ファイルが止まり、安全なものは通ることを、実際に JSON を流し込んで確認する
  4. レビュー CSV の形式検査。`reviews/` 以下に CSV があるときだけ `validate_csv.py` を実行する。レビューが未完了（OPEN 等が残っている）でも **CI は失敗にしない**（判断: 設計者）。`/run-cycle` の途中で push するたびに赤くなるのを避けるため。完了判定はこれまでどおり `/quality-gate` コマンドで人が行う
  5. プロジェクト固有名の混入チェック。`softplc`、`soft-program-app`、`digital-twin` などが残っていないかを grep で確認する。`docs/superpowers/` は対象外。**このチェックはベースのリポジトリでだけ動かし**、複製先では README の手順でステップごと消す
  6. `scripts/check.py`（FULL）
- 複製直後（設計書もレビューもない状態）で緑になること。

### 5.6 ベース自身の開発記録

本書のように、ベースを作るときに書く設計書・計画は `docs/superpowers/` に置き、ベースのリポジトリには残す（判断: 設計者）。複製先では不要なので、README の「複製後にやること」に「`docs/superpowers/` の中身を消す」を入れる。

## 6. 実装者に任せること

- hook の危険コマンド判定の具体的なパターン（正規表現など）。ただし、誤ってブロックしやすいもの（`git reset --hard`、通常の `rm`、`git push --force-with-lease` で別ブランチ）は止めないこと
- `scripts/check.py` のコマンドリストの書式
- CI を1ジョブにまとめるか、複数ジョブに分けるか
- `.gitignore` の具体的な中身
- README の構成。ただし複製手順と、複製後にやること（CLAUDE.md を埋める、`scripts/check.py` にコマンドを書く、`config/projects/` を作る）は必ず書く
- `docs/ai-design-review-framework.md` の PoC 固有の節を、削るか書き換えるか

## 7. 完了の定義

- 上記のファイルが揃い、`docs/superpowers/` 以外に `softplc` などのプロジェクト固有の名前が残っていない（CI の grep で確認）
- 移植元の単体テストがすべて通る
- `python3 scripts/check.py` がローカルで成功する
- hook のテストで、ブロックすべきケースとすべきでないケースの両方が通る
- CI がこのブランチで緑
