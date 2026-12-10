---
description: FIX_APPLIED/DISPUTEDの行をAgent Bが再レビューし、CLOSED/OPEN/DISPUTE_ACCEPTED/DISPUTE_REJECTEDを判定する
argument-hint: <document_type> <project> <document_filename>
---

# /re-review

## 入力

引数は `$ARGUMENTS`（空白区切り）。左から順に次の名前で読み、以下の手順ではこの名前（`<...>`）で参照する。

- `<document_type>`
- `<project>`
- `<document>`: 対象設計書ファイル名

## 実行Agent

`review-agent`（Agent B）を独立したエージェント呼び出しとして起動する。

## 手順

1. `scripts/review-management/list_open.py --reviews reviews/<project>/<document>.review.csv
   --document <document>.md --purpose re-review`で、`status`が`FIX_APPLIED`または`DISPUTED`の行を
   抽出する（`fix_summary`は出力されない）。0件なら終了。
2. 各行について、`review_id`・`section`・`issue`・`failure_scenario`と、
   該当セクションの新旧差分（`git diff <version_detected>..HEAD -- docs/<document>.md`）
   のみをreview-agentへ渡す。**`fix_summary`は渡さない。**
3. review-agentに`re_review_verdict`
   （`CONFIRMED_FIXED`/`STILL_PRESENT`/`PARTIALLY_FIXED`/`NEW_ISSUE_INTRODUCED`/
   `DISPUTE_ACCEPTED`/`DISPUTE_REJECTED`）を判定させる。「対応されている」
   とだけ書く判定は無効として突き返す（設計書の具体的な記述の引用を要求する）。
4. 判定結果を`scripts/review-management/transition.py`に渡し、Status遷移を
   適用する:
   - `CONFIRMED_FIXED` または `DISPUTE_ACCEPTED` → `--actor agent_b --new-status CLOSED`
   - `STILL_PRESENT` / `PARTIALLY_FIXED` / `DISPUTE_REJECTED` → `--actor agent_b --new-status OPEN`
     （このとき`scripts/quality-gate/loop_guard.py`用のログに`REOPENED`イベントを
     `reviews/<project>/<document>.iteration-log.csv`へ追記する）
   - `NEW_ISSUE_INTRODUCED`が付随する場合、通常の新規指摘として`/review`と
     同じ経路（dedupe → assign_ids）で追加し、severityがCritical/Highなら
     `reviews/<project>/<document>.iteration-log.csv`へ`NEW_CRITICAL_HIGH`イベントを追記する。
5. `scripts/review-management/validate_csv.py reviews/<project>/<document>.review.csv --document-type <document_type>`
   を実行する（新規指摘の`category`もレビュー観点の`id`か確かめる）。`docs/<document>.ledger.csv`が
   あれば`scripts/review-management/validate_ledger.py`でも検証する。
6. コミットする（`docs(review): <document> review v{N}`）。

## 出力

- 更新された`reviews/<project>/<document>.review.csv`
- 更新された`reviews/<project>/<document>.iteration-log.csv`（該当する場合）
- 判定結果のサマリー（CLOSED件数・再オープン件数・新規指摘件数）

## 状態遷移

`FIXING → RE_REVIEWING`
