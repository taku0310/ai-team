---
name: doc-design
description: 技術文書（設計書・仕様書）を新規作成、またはレビュー指摘に基づき修正するときの汎用手順。design-agentサブエージェント（Agent A）が使う。文書種別ごとの差分はconfig/document-types/とtemplates/に外出しされており、このSKILL自体は文書種別・プロジェクトに依存しない。
---

# doc-design

Agent Aが技術文書を作成・修正する際の汎用手順。**文書種別・プロジェクトの
差分は一切ここに書かない**（`config/document-types/*.yaml`と
`templates/*.md.tmpl`、`config/projects/*.yaml`に外出しする）。

## 前提SKILL

このSKILLを使う前に `.claude/skills/doc-quality-common/SKILL.md` を必ず
読み込むこと（情報分類・ID体系・Severity基準）。

## 手順（新規作成モード）

1. `config/projects/<project>.yaml` を読み、用語集・制約・入力資料一覧を把握する。
2. `config/document-types/` のうち `document_type: <document_type>` と書かれた yaml（ファイル名はハイフン表記。例: `requirements_spec` → `requirements-spec.yaml`） を読み、必須セクション・
   必須ID種別を把握する。
3. その yaml の `template:` 欄が指す `templates/` のファイルを読み、章立ての雛形を確認する
   （雛形は骨格のみであり、内容はプロジェクトごとに変わる）。
4. 入力資料を精読し、`info-classification.md`の判定フローチャートに従って
   各記述をFACT/REQUIREMENT/ASSUMPTION/DECISION/OPEN_ISSUE/REFERENCEに分類する。
5. 必須セクションを満たす形で設計書を執筆する。DECISIONを書くたびに
   `DES-ID`を採番し`traceability/<project>.csv`へ追記する。ASSUMPTION/OPEN_ISSUEを
   書くたびに`LED-ID`を採番し`docs/<document>.ledger.csv`へ追記する。
6. 入力資料の不足に気づいた場合は、`design-agent.md`の該当ルール
   （要求資料が皆無なら停止、一部不足ならOPEN_ISSUE化）に従う。
7. 完成した設計書を`docs/<document>.md`として出力する。**レビュー由来の
   メタ情報（誰が指摘したか等）は一切含めない。**

## 手順（修正モード）

1. `reviews/<project>/<document>.review.csv` から `status=OPEN` の行のみを抽出する
   （`status=FIX_APPLIED`や`DISPUTED`の行はまだ再レビュー待ちであり、
   Agent Aが重ねて着手する対象ではない）。
2. 各`OPEN`行について、`section`・`issue`・`failure_scenario`・
   `recommendation`を読み、該当箇所を特定する。
3. `recommendation`をそのまま採用するか、別の解決策を選ぶかを判断する。
   別解決策を選ぶ場合、なぜ推奨案を採らなかったかを`fix_summary`に記す。
4. 指摘に同意できない場合は`status`を`DISPUTED`にする（`design-agent.md`
   のFalse Positive対応手順に従う）。
5. 修正により既存のDECISIONを覆す場合は、影響範囲を自己点検し、
   他セクションとの矛盾が生じていないか確認する。
6. 修正後、対応した`review_id`ごとに`status`を`FIX_APPLIED`（または
   `DISPUTED`）に更新し、`fix_summary`を記入する。**`CLOSED`にはしない
   （その権限を持たない）。**
7. `version-management`SKILLの手順に従い、gitコミットする
   （コミットメッセージ規約: `docs(design): <document> v{N}`）。

## 出力ルール

- CSVフィールドにカンマを含めない（`doc-quality-common`のルールに従う）。
- 実装コード・設定ファイル・Dockerfileは一切生成しない。
