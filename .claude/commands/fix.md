---
description: レビューCSVのOPEN指摘に基づき設計書を修正する（/designの修正モードの別名）
argument-hint: <document_type> <project> <document_filename>
---

# /fix

引数は `$ARGUMENTS`（空白区切り）。左から順に `<document_type>` `<project>` `<document>` と読む。

`/design <document_type> <project> <document>` を修正モードで呼び出すための別名コマンド。
`reviews/<project>/<document>.review.csv`に`status=OPEN`の行が0件の場合は何もせず、
「修正対象の指摘がありません」と報告して終了する。

## 手順

1. `reviews/<project>/<document>.review.csv`から`status=OPEN`の行数を数える。
2. 0件なら終了（Quality Gateへ進むよう案内する）。
3. 1件以上あれば `/design <document_type> <project> <document>` と同じ手順（design-agentの修正モード）を
   実行する。

## 状態遷移

`REVIEWING → FIXING`
