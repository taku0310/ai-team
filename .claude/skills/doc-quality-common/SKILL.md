---
name: doc-quality-common
description: 設計書作成・レビュー・修正基盤の共通土台。情報分類（FACT/REQUIREMENT/ASSUMPTION/DECISION/OPEN_ISSUE/REFERENCE）、ID体系、Severity基準、共通レビュー観点を定義する。doc-design・doc-review・review-managementはすべてこのSKILLの定義を前提とする。文書種別・プロジェクトに関わらず常に読み込む。
---

# doc-quality-common

このSKILLは、設計書作成・レビュー・修正基盤（`docs/ai-design-review-framework.md`）
の**完全共通層**である。文書種別（system-architecture / requirements-spec /
test-spec 等）やプロジェクトが変わっても、このSKILLの内容は一切変更しない。

## 参照ファイル

- [info-classification.md](info-classification.md) — FACT/REQUIREMENT/ASSUMPTION/DECISION/OPEN_ISSUE/REFERENCEの定義と使い分け
- [id-scheme.md](id-scheme.md) — REQ-/DES-/REV-/TEST-/LED- のID体系
- [severity-rubric.md](severity-rubric.md) — Severity（Critical/High/Medium/Low/Info）の判定基準
- [review-dimensions-common.yaml](review-dimensions-common.yaml) — 共通レビュー観点18項目

## このSKILLが前提とする不変ルール

1. **情報分類の強制**: 設計書に書かれるすべての記述は、
   `info-classification.md`の6分類のいずれかに位置づけ可能でなければならない。
   分類できない記述（根拠不明の断定）を書いてはならない。
2. **ASSUMPTION/OPEN_ISSUEの二重管理**: 本文は自然な文章のまま、
   ASSUMPTION/OPEN_ISSUEのみを`docs/<document>.ledger.csv`にも記録する
   （本文とサイドファイルの両方に存在させ、Agent Bが不整合を検出できるようにする）。
3. **ID体系の一貫性**: `id-scheme.md`の採番規則から外れたIDを発行しない。
   採番はAgent A（DES-ID）・Review Management（REV-ID。`/review`コマンドが`assign_ids.py`を呼ぶ）・
   Traceability Auditorがそれぞれ担当領域を持つ（`id-scheme.md`参照）。
4. **Severityの一貫性**: `severity-rubric.md`の5段階（Critical/High/Medium/Low/Info）
   以外の語彙（Major, Minor, Suggestion等）を使わない。
5. **CSVのカンマ禁止**: すべてのCSV生成物（review.csv, traceability/<project>.csv,
   ledger.csv）で、フィールド内にカンマ（`,`）を含めない。読点「、」・
   セミコロン「;」・コロン「:」・中黒「・」で代替する。ダブルクォートに
   よるエスケープ（RFC 4180）は使わない。

## このSKILLが持たないもの（他へ委譲する）

- 特定の文書種別の必須セクション・テンプレート → `config/document-types/*.yaml`
  および`.claude/skills/doc-design/templates/*.tmpl`
- 特定の文書種別の追加レビュー観点 → `.claude/skills/doc-review/lenses/*.yaml`
- プロジェクト固有の用語・制約・閾値 → `config/projects/*.yaml`
- CSVへの実際の書き込み・ID採番ロジック → `.claude/skills/review-management/`
  および`scripts/review-management/`（決定的処理、非LLM）
