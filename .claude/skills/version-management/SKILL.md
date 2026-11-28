---
name: version-management
description: 設計書とレビューCSVのVersion管理をgitのコミット/SHAで行う手順。独自のバージョン番号管理は行わない。design-agent・review-agentが作業を確定させる際に使う。
---

# version-management

新たなバージョン管理の仕組みを作らず、**既存のgitリポジトリをそのまま
Version管理の実体として使う**。

## コミットメッセージ規約

| 対象 | 規約 |
|---|---|
| 設計書の更新 | `docs(design): <document> v{N}` |
| レビューCSVの更新 | `docs(review): <document> review v{N}` |
| ledger.csv / traceability/<project>.csv の更新 | 対応する設計書の更新コミットに含める（別コミットに分けない） |

`v{N}`は人間が読むための通し番号の注記であり、真の実体（差分・巻き戻し・
突合）はgitのコミット履歴に委ねる。

## 手順

1. Agent Aが設計書を更新したら、`git diff`で変更範囲を確認する。
   指摘されていない箇所が変わっていないことを確認する
   （`doc-design/SKILL.md`の修正モード手順3〜5を参照）。
2. `git add docs/<document>.md docs/<document>.ledger.csv traceability/<project>.csv`
   （変更があったファイルのみ）。
3. `git commit -m "docs(design): <document> v{N}"`。
4. コミットSHAを`reviews/<project>/<document>.review.csv`の該当行の
   `version_fixed`列に記録する（Review Managementの手順に従う）。
5. Agent Bがレビューを完了したら、`reviews/<project>/<document>.review.csv`を
   `git commit -m "docs(review): <document> review v{N}"`でコミットする。
   コミットSHAを新規行の`version_detected`列に記録する。

## 修正前後の差分確認（既存設計を壊さないための必須手順）

Agent Aは修正に着手する前に、必ず以下を実行して直前のVersionとの差分を
把握する。

```bash
git diff <version_detected_sha>..HEAD -- docs/<document>.md
```

これにより、レビュー検出時点から現在までに他の変更が入っていないかを
確認し、意図しない上書きを防ぐ。
