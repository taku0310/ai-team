---
name: review-management
description: レビューCSVへのID採番・重複統合・Status遷移・Quality Gate判定を行う。LLMを使わない決定的処理であり、scripts/review-management/配下のPythonスクリプトを実行する手順を定める。Agent A/B自身が直接CSVを書き換えることを避けたいときに使う。
---

# review-management

レビューCSV（`reviews/<project>/<document>.review.csv`）を構造化データとして正しく
保つための、**LLMを使わない決定的な処理**。実体は`scripts/review-management/`
配下のPythonスクリプトであり、このSKILLはそれらをどの順序で・どの入力で
呼び出すかの手順書である。

## 決定的な範囲と非決定的な範囲の分離

重複判定を単一の「決定的な処理」と称すると、実際には意味理解を要する
非決定的な判断を隠蔽してしまう。判定を2段階に分け、明示的に分離する。

1. **決定的マッチング（このSKILL・非LLM）**: 新しい指摘と既存CSVの
   `OPEN`/`FIX_APPLIED`/`DISPUTED`行を、`section`（完全一致）＋`category`
   （完全一致）＋`issue`文字列の正規化後完全一致（空白・句読点の揺れを
   除去した上での文字列一致のみ、意味理解は行わない）で突合する。
   `scripts/review-management/dedupe.py --mode exact`が実行する。
   この段階は常に同じ入力から同じ結果を返す。
2. **非決定的候補提示（Agent Bが実行、review-management外）**: 決定的
   マッチングで一致しなかった新規指摘に対し、Agent Bが記載した
   `related_review_id`はそのままCSVに転記するのみで、自動統合は行わない。
3. **人間承認による統合（`scripts/review-management/merge.py`）**: Agent Bが
   提案した`related_review_id`を人間が妥当と判断した場合のみ、
   `merge.py --keep <残すID> --duplicate-of <重複ID> --actor human:<識別子>`
   を実行して統合する。`actor`が`human:`で始まらない呼び出しは拒否される
   （Agent A・Agent Bのいずれも統合を実行できない）。統合された重複行は
   削除せず`status=CLOSED`とし、`fix_summary`に統合先と承認者を記録する
   （監査証跡を残すため、行の削除は行わない）。

## 手順

1. Agent Bの出力（構造化された指摘）を受け取る。
2. `scripts/review-management/dedupe.py --mode exact` を実行し、
   決定的マッチングで既存行と一致するものを特定する。
   - 一致した場合: 既存`review_id`の`status`を更新する
     （再発なら`OPEN`に戻す、初出の一致なら何もしない）。
   - 一致しない場合: `scripts/review-management/assign_ids.py`で
     新規`review_id`を採番する。`--traceability traceability/<project>.csv`を付け、
     指摘が指す REQ/DES を`rev_id`の行として対応表に入れる。
3. `scripts/review-management/validate_csv.py`を実行し、以下を検証する。
   - `failure_scenario`が全行で空でないか
   - CSVフィールドにカンマ（`,`）が含まれていないか
   - `status`の値が許可された列挙値のみか
   - `review_id`が重複していないか
4. Status遷移の正当性を`scripts/review-management/transition.py`で検証する。
   **`Agent A`由来の変更が`CLOSED`を含んでいたら拒否する**（Agent Aは
   `OPEN → FIX_APPLIED`または`OPEN → DISPUTED`しか行えない）。
   `FIX_APPLIED → CLOSED`および`DISPUTED → CLOSED`は`re_reviewed_by`が
   `agent_b`または人間の識別子である場合のみ許可する。
5. `scripts/quality-gate/evaluate.py`を実行し、Quality Gateの判定結果
   （`close-criteria-default.yaml`、必要に応じて`config/projects/<project>.yaml`
   の`severity_overrides`で上書き）を得る。
6. `version-management`SKILLの手順でコミットする
   （`docs(review): <document> review v{N}`）。

補助スクリプト（`scripts/review-management/`）:

- `list_open.py --purpose fix|re-review`: 修正（`/design`修正モード）・再レビュー（`/re-review`）に
  渡す行を取り出す。再レビュー用は`fix_summary`を出さない。
- `validate_ledger.py`: `docs/<document>.ledger.csv`の形式（`LED-`の番号、type、status）を検証する。
- `validate_csv.py --document-type <type>`: `category`がレビュー観点の`id`かも検証する。

## 禁止事項

- このSKILL（およびそれが呼ぶスクリプト）が、意味的な重複判定を
  「完全に決定的」であるかのように出力しないこと。決定的マッチングで
  一致しなかったものは、必ず「未統合」のまま残す。
- Agent A由来の`CLOSED`遷移をいかなる場合も受理しないこと。
