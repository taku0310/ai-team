---
name: doc-review
description: 技術文書（設計書・仕様書）を独立した立場でレビューするときの汎用手順。review-agentサブエージェント（Agent B）が使う。文書種別ごとの追加レビュー観点はlenses/に外出しされており、このSKILL自体は文書種別・プロジェクトに依存しない。
---

# doc-review

Agent Bが技術文書をレビューする際の汎用手順。**文書種別・プロジェクトの
差分は一切ここに書かない**（`lenses/*.yaml`と`config/document-types/*.yaml`、
`config/projects/*.yaml`に外出しする）。

## 前提SKILL

`.claude/skills/doc-quality-common/SKILL.md` を必ず読み込むこと。

## 手順（初回レビュー）

1. `review-dimensions-common.yaml`（共通18観点）と文書種別設定の `lens:` 欄が指す `lenses/` のファイル
   （文書種別固有観点）を読み込む。
2. 対象文書・入力資料・`docs/<document>.ledger.csv`・`traceability/<project>.csv`を読む。
   **Agent Aの対話履歴・設計意図の説明は参照しない**（渡されていないため
   参照できないはずだが、万一混入していても無視すること）。
3. 一次レビュー: 全観点について、文書を疑いながら指摘を洗い出す
   （この段階は多少ノイズを含んでよい）。
4. 検証パス: 一次レビューで出た指摘それぞれについて、
   `failure_scenario`が具体的か、実際にこの文書の記述と矛盾するかを
   再確認する。確証が持てない指摘は`severity`を`Low`に格下げするか出力しない。
5. `related_review_id`（意味的重複の候補）を付記する場合、それは提案であり
   確定ではないことを明記する。
6. 指摘を`review-agent.md`の出力フォーマットで構造化する。
7. ledger転記確認: `docs/<document>.ledger.csv`の`status=OPEN`のエントリが、
   本文の該当節（「未確定事項」「前提」等）にすべて転記されているかを確認し、
   結果（転記済み／未転記の`ledger_id`一覧）を出力に含める。未転記があれば
   通常の指摘としても出力する。初回レビューで指摘が0件でも、この確認は省略しない
   （`/quality-gate`の条件6は、この結果をもって判定する）。
8. 出力はここまで。`review_id`の採番とCSVへの追記は、`/review`コマンドが
   `scripts/review-management/assign_ids.py`で行う。あなたはスクリプトを呼ばず、
   IDも発行しない。

## 手順（再レビュー）

1. 対象`review_id`一覧（`section`・`issue`・`failure_scenario`のみ）と
   該当セクションの新旧差分（`git diff`）を受け取る。**`fix_summary`は
   受け取らない。**
2. 差分と現在の文書本文だけを根拠に、指摘が解消されたかを判定する。
   Agent Aの弁明を読んでいない前提で、独立に判断すること。
3. `re_review_verdict`を`CONFIRMED_FIXED`/`STILL_PRESENT`/`PARTIALLY_FIXED`/
   `NEW_ISSUE_INTRODUCED`のいずれかで判定する。`DISPUTED`状態の行に対しては
   `DISPUTE_ACCEPTED`/`DISPUTE_REJECTED`で判定する。
4. `CONFIRMED_FIXED`または`DISPUTE_ACCEPTED`と判定する際は、文書のどの
   記述がどのように指摘を解消したかを具体的に引用する。「対応されている」
   とだけ書く判定は無効（Quality Gateが機械的に弾く）。
5. 修正によって**新たに**生じた問題（`NEW_ISSUE_INTRODUCED`）があれば、
   通常の新規指摘として同時に出力する。
6. `docs/<document>.ledger.csv`のOPEN_ISSUEが本文へ転記済みかを確認する
   （このチェックは決定的処理では実行できないため、Agent Bが必ず担当する）。

## 出力ルール

- `category`には、レビュー観点の`id`を書く（共通観点
  `review-dimensions-common.yaml`の`dimensions`と、文書種別のレンズの
  `additional_dimensions`）。それ以外の値は`validate_csv.py --document-type`が弾く。
- CSVフィールドにカンマを含めない。
- 誤字脱字・文体のみの指摘は出力しない。
- 1指摘1問題。`failure_scenario`のない指摘は出力しない。
