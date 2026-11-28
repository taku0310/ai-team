# 情報分類（FACT / REQUIREMENT / ASSUMPTION / DECISION / OPEN_ISSUE / REFERENCE）

設計書に記述するすべての情報は、以下6分類のいずれかに位置づけられなければ
ならない。分類できない情報（根拠不明の断定）を書いてはならない。

## 分類の定義

| 分類 | 定義 | 本文での扱い | サイドファイルでの扱い |
|---|---|---|---|
| **FACT** | 入力資料に明記された事実 | 自然な文章。出典（どの入力資料か）を示す | 記録不要 |
| **REQUIREMENT** | 要求仕様書に記載された要求 | 自然な文章。`REQ-ID`を付す | `traceability/<project>.csv`にREQ-ID行を持つ |
| **ASSUMPTION** | 入力資料に根拠がなく、設計を進めるために置いた仮定 | 目立つ形（「前提」「仮定」節等）で明記 | `docs/<document>.ledger.csv`に**必ず**記録 |
| **DECISION** | 複数の選択肢から選んだ設計判断 | 選ばなかった案とその理由を併記。`DES-ID`を付す | `traceability/<project>.csv`にDES-ID行を持つ |
| **OPEN_ISSUE** | 現時点で確定できない事項 | 「未確定事項」節に集約。次に何を確認すれば確定するかを記す | `docs/<document>.ledger.csv`に**必ず**記録 |
| **REFERENCE** | 外部資料・既存ADR等に基づく情報 | 自然な文章。出典を示す | 記録不要 |

## 判定フローチャート（Agent Aが記述前に自問する順序）

```text
この記述の根拠は入力資料に明記されているか？
  YES → 要求仕様書由来か？
          YES → REQUIREMENT（REQ-IDを付す）
          NO  → 外部資料・ADR由来か？
                  YES → REFERENCE
                  NO  → FACT
  NO  → 複数の選択肢から選んだ判断か？
          YES → DECISION（DES-IDを付す、比較検討を残す）
          NO  → 確定できる見込みがあるか？
                  NO（今は確定不能）  → OPEN_ISSUE（ledger.csvへ記録）
                  YES（仮に置く必要） → ASSUMPTION（ledger.csvへ記録）
```

**この判定を経ずに「それらしい」記述を書くことを禁止する。** 入力資料に
根拠がなく、DECISIONとしての比較検討もできない情報は、必ずASSUMPTIONか
OPEN_ISSUEのいずれかとして扱う。

## ledger.csv フォーマット

`docs/<document>.ledger.csv`（ASSUMPTION・OPEN_ISSUEのみを記録する台帳）:

```csv
ledger_id,document,section,type,statement,source_or_reason,status
LED-001,<document>,§2.1,ASSUMPTION,<仮定の内容>,<なぜこの仮定を置いたか>,OPEN
LED-002,<document>,§5,OPEN_ISSUE,<未確定事項の内容>,<何が確定すれば解消するか>,OPEN
```

- `type`は`ASSUMPTION`または`OPEN_ISSUE`のいずれか。
- `status`は`OPEN`（未解消）または`RESOLVED`（後続版でFACT/DECISIONに格上げされた）。
- カンマを含む文言は読点「、」・セミコロン「;」に置き換える。

Agent Bは、このledger.csvの`OPEN`エントリすべてが設計書本文の該当節
（「未確定事項」「前提」等）に転記されているかを毎回のレビューで確認する
（`doc-review/SKILL.md`の必須レビュー項目）。
