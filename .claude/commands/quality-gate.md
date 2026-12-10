---
description: Quality Gate（CLOSE条件）を機械的に判定し、COMPLETED/BLOCKEDを決定する
argument-hint: <project> <document_filename>
---

# /quality-gate

## 入力

引数は `$ARGUMENTS`（空白区切り）。左から順に次の名前で読み、以下の手順ではこの名前（`<...>`）で参照する。

- `<project>`
- `<document>`: 対象設計書ファイル名

## 実行主体

LLMを使わない決定的処理（`scripts/quality-gate/`）。ただし条件6
（ledger転記確認）はAgent Bの結果に依存する。

## 手順

1. `traceability-auditor`エージェントを起動し、
   `scripts/traceability/check_coverage.py --project <project>`の結果と意味理解ベースの
   追加監査結果を得る。手順3で文書種別が分かれば`--document-type <文書種別>`も付けさせる
   （その種別の`skip_close_conditions`にある条件は判定されない。例: 要求仕様書の REQ→DES の網羅）。
2. 直近の`/review`または`/re-review`の実行で、Agent Bが
   ledger転記確認（`doc-review/SKILL.md`の初回レビュー手順7、再レビュー手順6）を
   完了し、未転記が0件だったかを確認する。そうであれば`--ledger-verified-by agent_b`を付与する。
3. `config/projects/<project>.yaml`の`documents:`から、`<document>.md`の文書種別を引く。
   見つからなければ`--document-type`を付けずに実行し、そのことを出力に書く
   （文書種別ごとに外す条件があっても外れない）。
4. `scripts/quality-gate/evaluate.py --reviews reviews/<project>/<document>.review.csv
   --traceability traceability/<project>.csv --document <document>.md
   [--document-type <文書種別>] [--ledger-verified-by agent_b]` を実行する。
   文書種別の`skip_close_conditions`に書かれた条件（例: 要求仕様書の
   REQ→DES の網羅）は判定されず、出力に`not evaluated`と出る。
5. `config/projects/<project>.yaml`の`max_iterations`等を用いて
   `scripts/quality-gate/loop_guard.py`も実行する。
6. 両スクリプトが0（成功）を返せば`COMPLETED`、いずれかが1（失敗）を返せば
   `BLOCKED`または継続（`FIXING`へ差し戻し）と判定する。
   - `evaluate.py`の失敗理由に`requires_human`関連が含まれる場合、または
     レビューCSVに`requires_human=yes`で`CLOSED`/`ACCEPTED_RISK`でない行が残っている場合は`BLOCKED`
     （人間の判断待ち。`/run-cycle`の手順4と同じ基準で、`status=OPEN`のままでも該当する）。
   - それ以外のCritical/High OPENが理由の場合は`REVIEWING`結果を
     `FIXING`へ差し戻す（`/fix`を再度呼び出すよう案内する）。
   - `loop_guard.py`が失敗を返した場合は理由に関わらず`BLOCKED`。

## 出力

- `evaluate.py`・`loop_guard.py`の実行結果（そのまま提示する。
  「たぶん大丈夫」のような曖昧な言い換えをしない）
- 判定: `COMPLETED` / `BLOCKED` / `継続（FIXINGへ差し戻し）`のいずれか
- `BLOCKED`の場合、どの項目が人間の判断を待っているかの一覧

## 状態遷移

`RE_REVIEWING → QUALITY_GATE → (COMPLETED | BLOCKED | FIXING)`
