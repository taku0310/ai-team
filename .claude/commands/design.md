---
description: 設計書を新規作成、またはOPENレビュー指摘に基づき修正する（Agent Aを起動する）
argument-hint: <document_type> <project> [document_filename]
---

# /design

## 入力

引数は `$ARGUMENTS`（空白区切り）。左から順に次の名前で読み、以下の手順ではこの名前（`<...>`）で参照する。

- `<document_type>`: `config/document-types/*.yaml`のいずれか。例: `system_architecture`
- `<project>`: `config/projects/*.yaml`のいずれか。例: `example`
- `<document>`（省略可）: 既存の設計書ファイル名（修正モード）。省略時は新規作成モード。

## 実行Agent

`design-agent`（Agent A）を`Agent`ツールで起動する。

## 使用SKILL

- `.claude/skills/doc-quality-common/`
- `.claude/skills/doc-design/`
- `config/document-types/` のうち `document_type: <document_type>` と書かれた yaml（ファイル名はハイフン表記。例: `requirements_spec` → `requirements-spec.yaml`）。テンプレートはその `template:` 欄で決まる
- `config/projects/<project>.yaml`

## 手順

1. `<document>`が指定されていれば修正モード: `scripts/review-management/list_open.py
   --reviews reviews/<project>/<document>.review.csv --document <document>.md --purpose fix`で`status=OPEN`の
   行を抽出し、Agent Aに渡す。
   `git diff`で直前バージョンとの差分も確認できるようにする。
2. `<document>`が指定されていなければ新規作成モード: `config/projects/<project>.yaml`の
   `inputs`に列挙された入力資料一式をAgent Aに渡す。
3. design-agentを起動し、設計書本文を出力させる。
4. 出力された設計書を`docs/<document>.md`として書き込む。
   ASSUMPTION/OPEN_ISSUEの追記があれば`docs/<document>.ledger.csv`にも反映する。
   新規DES-IDがあれば`traceability/<project>.csv`にも反映する。
   新規作成モードでは、`config/projects/<project>.yaml`の`documents:`に
   `<document>.md: <document_type>`の1行を追記する（`/quality-gate`とダッシュボードが
   文書種別を知るため）。同じ行がすでにあれば追記しない。同じファイル名に別の文書種別が
   登録されていれば、上書きせずに停止し、どちらが正しいかを利用者に確認する。
5. `.claude/skills/version-management/SKILL.md`の手順でgitコミットする
   （`docs(design): <document> v{N}`）。
6. 修正モードの場合、対応した`review_id`について
   `scripts/review-management/transition.py --actor agent_a --new-status FIX_APPLIED`
   （または反論時は`DISPUTED`）を実行し、CSVへ反映する。

## 出力

- 更新された`docs/<document>.md`
- 更新された`docs/<document>.ledger.csv`（該当する場合）
- 更新された`traceability/<project>.csv`（該当する場合）
- 更新された`reviews/<project>/<document>.review.csv`のstatus列（修正モードの場合）
- gitコミット1件

## 状態遷移

`INIT → DESIGNING` または `REVIEWING → FIXING`

## エラー時処理

- 入力資料（要求仕様相当）が皆無・著しく不足している場合、design-agentは
  設計書を作成せず停止する。その旨をそのまま利用者に報告する
  （推測で埋めて先に進めることはしない）。
- `scripts/review-management/transition.py`が`TRANSITION REJECTED`を返した場合
  （例: 誤って`CLOSED`を指定してしまった場合）、コマンドを中断しエラー内容を
  そのまま報告する。
