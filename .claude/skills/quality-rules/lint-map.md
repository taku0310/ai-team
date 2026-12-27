# 機械で確かめるルールと lint の対応

`rules.yaml` の `check: machine` のルールを、どの道具で確かめるかの候補。設定名は道具の版で変わるので、**導入するときに各ツールの文書で確かめる**。登録先は `scripts/check.py` の `QUICK`（速いもの）か `FULL`（重いもの）。上限の数字は `config/projects/<project>.yaml` の `quality.thresholds` から写す。

| ルール | ESLint（TS/JS） | ruff（Python） | SwiftLint（Swift） | clang-tidy（C/C++） |
|---|---|---|---|---|
| QR-REL-03 空の catch を書かない | `no-empty` | `S110`、`BLE001` | （該当なし。`fallback: ai` でレビュー係が見る） | `bugprone-empty-catch` |
| QR-SEC-03 SQL はプレースホルダ | （道具による。なければ `fallback: ai` でレビュー係が見る） | `S608` | （該当なし） | （該当なし） |
| QR-MNT-01 関数の長さと複雑さ | `max-lines-per-function`、`complexity` | `PLR0915`、`C901` | `function_body_length`、`cyclomatic_complexity` | `readability-function-size`、`readability-function-cognitive-complexity` |
| QR-MNT-10 意味のわからない数字 | `no-magic-numbers` | `PLR2004` | （該当なし） | `readability-magic-numbers` |
| QR-USE-02 a11y | `eslint-plugin-jsx-a11y`、axe などの検査 | （該当なし） | （Xcode の Accessibility Inspector。人が確かめる） | （該当なし） |

言語によらない道具：

| ルール | 道具の候補 |
|---|---|
| QR-SEC-02 秘密の値を書かない | gitleaks、GitHub の secret scanning |
| QR-SEC-05 依存の脆弱性 | npm audit、pip-audit、Dependabot |
| QR-MNT-02 層の向き | `scripts/quality/check_layers.py`（ベースの検査。`quality.layers` を書くと動く） |
| QR-FUN-01 要求ごとのテスト | `scripts/traceability/check_coverage.py`（文書レビュー基盤を使うとき） |

C/C++ では、CERT C と MISRA C のルールを確かめる検査（clang-tidy の `cert-*` など）も候補になる。ソフト PLC では、PLCopen のコーディング指針を参照し、使う開発環境の静的解析に写す。
