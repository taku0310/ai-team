# 文書レビュー基盤 運用ルール

このファイルは、技術文書（設計書・仕様書等）を作成・レビュー・修正するための
品質管理基盤（`/design` `/review` `/fix` `/re-review` `/quality-gate` `/run-cycle`）の
運用ルールを定める。基盤を使うときは、エージェントもスクリプトもこのルールに従う。

設計の正本は [ai-design-review-framework.md](ai-design-review-framework.md)
であり、本ファイルおよび `.claude/` 配下はその内容を実行可能な形に落とし込んだもの
である。両者に矛盾がある場合は設計書側を正とし、実装側の記述を修正する。

## 目的

「設計書を作るAI」ではなく、**設計 → レビュー → 修正 → 再レビュー →
Quality Gate → 完了判定** という品質管理プロセスを、複数プロジェクト・
複数文書種別で再利用できる共通基盤として提供する。

達成したい7つの目的（達成度は`docs/ai-design-review-framework.md` §11.2の
定量指標で継続的に測定する）:

1. 設計書の品質を高める
2. 設計漏れを減らす
3. 誤った前提・推測による設計を減らす
4. レビューによる手戻りを最小化する
5. レビュー結果と修正内容を追跡可能にする
6. AIによる設計・レビューの再現性を高める
7. 設計書の種類が変わっても同じ仕組みを利用できるようにする

## ディレクトリ構成

```text
.claude/          AIがどう動作するか（手順・ルール）を置く。データは置かない。
  agents/          Agent A・Agent B・Traceability Auditorの定義
  skills/          文書種別・プロジェクトに依存しない共通手順
  commands/        人間が実行する /design /review /fix /re-review /quality-gate /run-cycle
  settings/        予約領域（現時点では空。用途が定まった時点で追加する）

config/           プロジェクトや文書そのものの「差分」データを置く。手順は置かない。
  document-types/  文書種別ごとの必須セクション・追加レビュー観点
  projects/        プロジェクト固有の用語集・制約・閾値

docs/             完成した設計書本体（*.md）と、その台帳（*.ledger.csv）
reviews/          レビューCSV（<document>.review.csv）
traceability/<project>.csv  プロジェクト単位で1枚。REQ/DES/REV/TESTの対応関係
scripts/          Review Management・Quality Gate・Traceability監査の決定的処理（Python、LLM不使用）
tests/quality-framework/  本基盤自体のテストシナリオ・単体テスト
```

**`.claude/`と`config/`の境界を厳密に維持すること。** `.claude/`配下のSKILL・
Agent定義に、特定プロジェクトの制約や特定文書種別の必須セクションをハード
コードしてはならない。それらは必ず`config/`側の設定ファイルに置く。

## Agent構成

| Agent | 定義ファイル | 責務 |
|---|---|---|
| Agent A（設計エージェント） | `.claude/agents/design-agent.md` | 設計書の作成・修正。CLOSEDにする権限を持たない |
| Agent B（レビューエージェント） | `.claude/agents/review-agent.md` | 独立した立場での指摘。Agent Aの意図説明は入力に含まれない |
| Traceability Auditor | `.claude/agents/traceability-auditor.md` | REQ/DES/REV/TEST整合性の監査。決定的処理を優先する |

Agent AとAgent Bは**必ず独立したエージェント呼び出しとして起動する**
（同一の対話コンテキストで両者を演じさせない）。

## SKILL構成

`.claude/skills/`配下は完全共通層であり、文書種別・プロジェクトを理由に
書き換えてはならない。

```text
doc-quality-common/   情報分類・ID体系・Severity基準・共通レビュー観点（全Agent共通）
doc-design/            Agent Aの汎用手順＋文書種別テンプレート
doc-review/            Agent Bの汎用手順＋文書種別レビュー観点（lenses）
review-management/     CSVへの統合・ID採番・Status遷移・Quality Gate判定（決定的、非LLM）
version-management/    git連携によるVersionスナップショット・差分提示
```

新しい文書種別を追加する際は、`config/document-types/`への設定ファイル追加と
`doc-design/templates/`・`doc-review/lenses/`への該当ファイル追加のみで対応する。
**Common SKILL本体（`SKILL.md`）は変更しない。**

## Status遷移

```text
OPEN ──(Agent Aが修正)──▶ FIX_APPLIED ──(Agent Bの再レビュー)──▶ CLOSED
  │                              │
  │                              └──(未解消)──▶ OPEN（再オープン）
  │
  ├──(Agent Aが反論)──▶ DISPUTED ──(Agent Bが審査)──▶ CLOSED または OPEN
  │
  ├──(人間が許容)──▶ ACCEPTED_RISK（人間の識別子・理由が必須）
  │
  └──(人間承認待ち)──▶ BLOCKED_HUMAN
```

**最重要ルール: Agent Aは`status`を`CLOSED`にする権限を持たない。**
`FIX_APPLIED → CLOSED`はAgent Bの再レビュー、または人間承認によってのみ
遷移する。この制約は`.claude/agents/design-agent.md`と
`scripts/review-management/`の両方で強制する（プロンプトだけに頼らない）。

## Quality Gate

CLOSE条件は`docs/ai-design-review-framework.md` §7に準拠し、
`.claude/skills/review-management/close-criteria-default.yaml`に実体を持つ。
基本条件:

```text
Critical(status=OPEN)   > 0 → FAIL
High(status=OPEN)       > 0 → FAIL
FIX_APPLIED(未再レビュー) > 0 → FAIL
BLOCKED_HUMAN            > 0 → FAIL
要求カバレッジ < 100%     → FAIL
```

判定は`scripts/quality-gate/evaluate.py`が決定的に行う。

## ID体系

```text
REQ-xxx   要求仕様書内の要求ID
DES-xxx   設計書内の設計判断・コンポーネントID
REV-xxx   レビュー指摘ID
TEST-xxx  テスト仕様書内のテストID
LED-xxx   ledger.csv（ASSUMPTION/OPEN_ISSUE台帳）のエントリID
```

詳細は`.claude/skills/doc-quality-common/id-scheme.md`を参照。

## CSVルール（厳守）

- CSVの文章フィールドに**カンマ（`,`）を含めない**。区切りが必要な場合は
  読点「、」・セミコロン「;」・コロン「:」・中黒「・」を使う。
- **ダブルクォートによるRFC 4180形式のエスケープは使わない。**
- このルールはAgent A・Agent Bのシステムプロンプト双方に明記し、
  `scripts/review-management/validate_csv.py`が違反を機械的に検出する。

## Human Gate

以下は**AIだけで確定させず**、必ず`BLOCKED`状態を経由して人間の承認を得る。

- 安全性に関わる判断
- コスト判断
- 実機検証が必要な事項
- 複数の妥当な案からの最終選択（トレードオフが拮抗する場合）
- 未確定仕様の確定

`severity=Critical`の`status`を`ACCEPTED_RISK`にする遷移は、
**Agent Bにも権限を与えない**（人間の識別子・理由・日付が必須）。

## Git運用

Version管理は独自方式を作らず、gitをそのまま実体として使う。

- 設計書のVersion: `docs(design): <document> v{N}` 形式のコミットメッセージ
- レビューのVersion: `docs(review): <document> review v{N}` 形式のコミットメッセージ
- `version_detected` / `version_fixed`は、コミットの短縮SHAを記録する

## 禁止事項

- Agent Aがコード・Dockerfile・設定ファイル等の実装物を生成すること
  （本基盤が対象とするのはあくまで文書であり、プロダクトの実装は
  別スコープ）
- Agent Aが根拠のない情報をFACTとして断定すること
- Agent Bが誤字脱字・文体のみを指摘すること（`failure_scenario`のない
  指摘は出力しない）
- `.claude/`配下のSKILL・Agent定義にプロジェクト固有・文書種別固有の
  情報をハードコードすること

## `.claude`の変更ルール

- `.claude/skills/*/SKILL.md`（共通手順）を変更する場合は、それが
  「特定の文書種別・特定のプロジェクトのための変更」でないことを確認する。
  該当する場合は`config/`側の設定ファイルを変更する。
- `.claude/agents/*.md`のプロンプトを変更する場合は、
  `docs/ai-design-review-framework.md`との対応関係を崩していないか確認する。
  崩す変更が必要な場合は、まず設計書側を更新してから実装に反映する
  （実装を先に変えて設計書を後追いで合わせない）。
