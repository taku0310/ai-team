---
description: DESIGN→REVIEW→REVIEW MANAGEMENT→QUALITY GATE→FIX→RE-REVIEW→QUALITY GATEを、BLOCKEDまたはCOMPLETEDに達するまで自動的に繰り返す
argument-hint: <document_type> <project> [document_filename]
---

# /run-cycle

## 入力

引数は `$ARGUMENTS`（空白区切り）。左から順に次の名前で読み、以下の手順ではこの名前（`<...>`）で参照する。

- `<document_type>`
- `<project>`
- `<document>`（省略可）: 既存の設計書ファイル名。省略時は新規作成から開始する。

## 手順（状態遷移をそのまま辿る）

```text
INIT
  ↓ 入力資料の検証
DESIGNING            … /design <document_type> <project> [<document>]
  ↓
REVIEWING            … /review <document_type> <project> <document>
  ↓
Review Management    … /review 内部で dedupe → assign_ids → validate_csv
  ↓
Quality Gate         … /quality-gate <project> <document>
  ├─ Critical/High が OPEN → FIXING → /fix <document_type> <project> <document> → RE_REVIEWING → /re-review <document_type> <project> <document> → Quality Gateへ戻る
  ├─ 人間承認待ち → BLOCKED（停止。人間の判断を待つ）
  └─ 条件充足 → COMPLETED（停止）
```

1. `iteration = 1` とする。
2. `DESIGNING`: `/design <document_type> <project> [<document>]` を実行する。
3. `REVIEWING`: `/review <document_type> <project> <document>` を実行する。
4. `Quality Gate`: `/quality-gate <project> <document>` を実行する。
   - `COMPLETED` → 終了。最終報告を出力する。
   - `BLOCKED`（`requires_human=yes`が残っている、または`loop_guard.py`が
     停止を要求） → 終了。BLOCKED理由を提示し、人間の判断を仰ぐ。
     **この状態からは自動的に先へ進まない。**
   - それ以外（Critical/High OPENが残っている） → 5へ。
5. `iteration += 1`。`scripts/quality-gate/loop_guard.py --log
   reviews/<project>/<document>.iteration-log.csv --current-iteration <iteration>
   --project <project>` を実行する（閾値は`--project`経由で
   `config/projects/<project>.yaml`から解決され、そこに無ければ
   `close-criteria-default.yaml`の既定値が使われる。ハードコードされた
   値には依存しない）。抵触すれば`BLOCKED`として終了する。
6. `FIXING`: `/fix <document_type> <project> <document>` を実行する。
7. `RE_REVIEWING`: `/re-review <document_type> <project> <document>` を実行する。
8. `Quality Gate`: `/quality-gate <project> <document>` を再実行し、4と同じ判定を行う。
   `COMPLETED`/`BLOCKED`でなければ5へ戻る。

## 無限ループ対策との連携

- 各イテレーションで`FIX_APPLIED → OPEN`の再オープンが発生したら
  `reviews/<project>/<document>.iteration-log.csv`に`REOPENED`イベントを追記する
  （`/re-review`が実施する）。
- 新規のCritical/High指摘が発生したら`NEW_CRITICAL_HIGH`イベントを追記する。
- `loop_guard.py`がこれらのログを参照し、`BLOCKED`にすべきか判定する。

## 出力（各イテレーション終了時、および最終）

- 現在のiteration番号
- 直近の`/quality-gate`の判定結果
- `COMPLETED`/`BLOCKED`のいずれで終了したか
- `BLOCKED`の場合、何を人間が判断すべきかの具体的な一覧

## エラー時処理

- いずれかのステップでスクリプトがスキーマ違反（`SCHEMA VIOLATION`）を
  返した場合、サイクル全体を即座に停止し、違反内容をそのまま報告する
  （違反を無視して次のステップへ進まない）。
