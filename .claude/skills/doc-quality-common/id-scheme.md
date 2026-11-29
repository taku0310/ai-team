# ID体系

```text
REQ-xxx   要求仕様書内の要求ID
DES-xxx   設計書内の設計判断・コンポーネントID
REV-xxx   レビュー指摘ID
TEST-xxx  テスト仕様書内のテストID
LED-xxx   ledger.csv（ASSUMPTION/OPEN_ISSUE台帳）のエントリID
```

`xxx`は3桁ゼロ埋めの連番（`001`, `002`, ...）。プロジェクト内で一意とし、
文書をまたいで通し番号にする（同一プロジェクトの`traceability/<project>.csv`が
1枚であることに対応する）。

## 採番責任の分担

| ID種別 | 採番する主体 | 採番タイミング |
|---|---|---|
| `REQ-xxx` | Agent A（要求仕様書を作成する場面） | 要求仕様書に新しい要求を記述するとき |
| `DES-xxx` | Agent A | 設計書に新しいDECISIONを記述するとき。**採番したら同時に`traceability/<project>.csv`へ追記すること（義務。§design-agent.md参照）** |
| `REV-xxx` | Review Management（`scripts/review-management/assign_ids.py`、決定的処理） | Agent Bが指摘を提出した後、`/review`コマンドが`assign_ids.py`を呼んで一括採番する。Agent B自身はIDを採番せず、スクリプトも呼ばない |
| `TEST-xxx` | Agent A（テスト仕様書を作成する場面） | テスト仕様書に新しいテストケースを記述するとき |
| `LED-xxx` | Agent A | ASSUMPTION/OPEN_ISSUEを記述するとき、同時にledger.csvへ追記する |

**一度採番したIDは再利用しない。** 指摘が再発した場合も新しいREV-IDは
発行せず、既存IDを再オープンする（`review-management/SKILL.md`参照）。

## トレーサビリティの表現形式

`traceability/<project>.csv`（プロジェクト単位で1ファイル、正規化された1行1組の対応）:

```csv
req_id,des_id,rev_id,test_id
REQ-001,DES-003,,
REQ-001,DES-003,REV-012,
REQ-001,,,TEST-007
```

- 1行に複数の関係を詰め込まない（多対多関係は複数行で表現する）。
- 対応漏れの検出は、IDごとにグループ化（groupby）した上で判定する。
  「あるREQ-idの全行でdes_idが空」なら未設計、「あるDES-idの全行でreq_idが空」
  なら要求根拠のない設計、として`scripts/traceability/check_coverage.py`が
  機械的に検出する。
