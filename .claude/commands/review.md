---
description: 設計書を独立した立場でレビューする（Agent Bを新規セッションとして起動する）
argument-hint: <document_type> <project> <document_filename>
---

# /review

## 入力

引数は `$ARGUMENTS`（空白区切り）。左から順に次の名前で読み、以下の手順ではこの名前（`<...>`）で参照する。

- `<document_type>`
- `<project>`
- `<document>`: 対象設計書ファイル名（`docs/<document>.md`）

## 実行Agent

`review-agent`（Agent B）を`Agent`ツールで**独立したエージェント呼び出し**として
起動する。Agent Aとの対話履歴・設計意図の説明は一切渡さない。

## 使用SKILL

- `.claude/skills/doc-quality-common/`
- `.claude/skills/doc-review/`
- `config/document-types/` のうち `document_type: <document_type>` と書かれた yaml（ファイル名はハイフン表記。例: `requirements_spec` → `requirements-spec.yaml`）
- その yaml の `lens:` 欄が指す `.claude/skills/doc-review/lenses/` のファイル
- `config/projects/<project>.yaml`

## 手順

1. 対象設計書の現在のgitコミットSHAを`git log -1 --format=%h -- docs/<document>.md`（そのファイルを最後に変えたコミット）
   相当で取得する（`version_detected`として使う）。
2. review-agentへ、設計書本文・入力資料・`docs/<document>.ledger.csv`・
   `traceability/<project>.csv`・共通レビュー観点・文書種別固有レビュー観点を渡す。
   **Agent Aのfix_summaryや対話履歴は渡さない。**
3. review-agentの出力（構造化された指摘）を一時ファイル（draft CSV）に書き出す。
   `document`列は拡張子まで含めた`<document>.md`にする（`/quality-gate`と`list_open.py`はこの値で行を選ぶ）。
4. `scripts/review-management/dedupe.py`を実行し、既存指摘との決定的な重複を
   除去する（一致すればCLOSEDからの再オープン、未一致は次の採番へ）。
5. `scripts/review-management/assign_ids.py --traceability traceability/<project>.csv`を実行し、
   未一致の指摘に`review_id`を採番して`reviews/<project>/<document>.review.csv`へ追記する。
   同時に、指摘の`related_req_id`・`related_des_id`が`traceability/<project>.csv`の
   `rev_id`の行として入る（1行1組。すでにある行は足さない）。
6. `scripts/review-management/validate_csv.py reviews/<project>/<document>.review.csv --document-type <document_type>`
   を実行し、スキーマ違反（カンマ混入・failure_scenario空欄・severity不正値・
   レビュー観点のidでないcategory等）がないか検証する。
   `docs/<document>.ledger.csv`があれば`scripts/review-management/validate_ledger.py`でも検証する。
7. `.claude/skills/version-management/SKILL.md`の手順でコミットする
   （`docs(review): <document> review v{N}`）。

## 出力

- 更新された`reviews/<project>/<document>.review.csv`
- 新規追加された`review_id`一覧とSeverity内訳
- ledger転記確認の結果（未転記の`ledger_id`一覧。0件なら「すべて転記済み」）。
  `/quality-gate`の`--ledger-verified-by agent_b`は、これが「すべて転記済み」のときだけ付ける
- レビュー観点のうち「確認したが問題なし」の一覧
- `requires_human=yes`と判定された項目の一覧

## 状態遷移

`DESIGNING → REVIEWING`

## エラー時処理

- `validate_csv.py`が違反を検出した場合、CSVへの反映を中断し、
  review-agentの出力をやり直させる（違反したままコミットしない）。
