# Severity判定基準

5段階のみを使用する。この語彙以外（Major, Minor, Suggestion, Blocker等）は
使わない。

| Severity | 定義 | 具体例 |
|---|---|---|
| **Critical** | この設計のままでは意図したシステムが成立しない、または安全上・データ破損上の重大な問題がある | 実I/Oと仮想I/Oの点対応が未定義で入力選択機構そのものが動作不能 |
| **High** | 実装・運用に重大な問題を引き起こす可能性が高く、実装着手前に必ず解消すべき | フェイルセーフ値が未定義で異常時の挙動が予測不能 |
| **Medium** | 修正することが望ましいが、実装中に解消してもよい | 閾値の設定根拠が示されていない |
| **Low** | 品質向上のための軽微な問題 | 用語の揺れ |
| **Info** | 改善提案・参考情報 | 将来の拡張余地についてのコメント |

## Quality Gateとの関係

- `Critical`・`High`は`OPEN`のまま`COMPLETED`にできない（`review-management/close-criteria-default.yaml`）。
- `Medium`は`CLOSED`または`ACCEPTED_RISK`（人間承認込み）であれば`COMPLETED`を妨げない。
- `Low`・`Info`は`OPEN`のままでも`COMPLETED`を妨げない。

## 指摘の品質基準（Severityを問わず共通）

1. **1指摘1問題**とする。複数の問題を1つの指摘に混在させない。
2. **`failure_scenario`（具体的な失敗シナリオ）を必須とする。** 「どんな
   入力・状態のときに何が破綻するか」を示せない指摘は、Severityを`Low`
   以下に格下げするか、出力しない。
3. 誤字脱字・文体・語順のみの指摘は行わない（Quality Gateの対象にしない）。
