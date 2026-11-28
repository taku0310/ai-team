# 品質管理基盤自体のテストシナリオ

12件のシナリオそれぞれについて、**機械的に実行・検証済みのもの**（決定的な
スクリプトの単体テスト、`tests/quality-framework/unit/`）と、
**Agent A/Bの実際のLLM呼び出しを要するため、本書ではシナリオ記述のみで
実行はしていないもの**を明確に区別する。後者を「実行済み」と偽って
報告しないこと。

実行済みの単体テストは `python3 tests/quality-framework/unit/run_tests.py`
で再実行できる（2026年時点でこのリポジトリにはpytestが導入されていないため、
標準ライブラリのみで動く独自ランナーを使用している。詳細は
`tests/quality-framework/unit/run_tests.py`のdocstring参照）。

## Test 1: 新規設計書作成

**種別: 未実行（Agent A実運用が必要）**

`/design system_architecture example` を新規作成モードで
実行し、`config/document-types/system-architecture.yaml`の必須セクションを
満たす設計書が生成されること、入力資料にない情報が断定的に書かれないこと
（ASSUMPTION/OPEN_ISSUEとして明示されること）を確認する。

## Test 2: レビューでCritical検出

**種別: 機械的に検証済み**

`tests/quality-framework/unit/test_quality_gate.py::test_open_critical_fails_gate`
で、`severity=Critical`かつ`status=OPEN`の行が1件でもあればQuality Gateが
FAILを返すことを確認済み。

## Test 3: Agent Aが修正

**種別: 部分的に検証済み（Status遷移部分は機械的に検証、修正内容の妥当性はAgent A実運用が必要）**

`tests/quality-framework/unit/test_transition_rules.py`
（`test_agent_a_can_mark_fix_applied`）で、Agent Aが`OPEN → FIX_APPLIED`を
実行できることを確認済み。実際の設計書修正の質（指摘に的確に対応したか）は
Agent Aの実運用でのみ検証できる。

## Test 4: Agent Bが再レビューしてCLOSED

**種別: 部分的に検証済み**

`test_transition_rules.py::test_agent_b_can_close_after_fix_applied`および
`tests/quality-framework/unit/test_ids_and_dedupe.py`関連ロジックで、
`FIX_APPLIED → CLOSED`の遷移が`agent_b`アクターに許可されることを確認済み
（`scripts/review-management/transition.py`のend-to-endスモークテストも
実施し、実際に`REV-001`が`OPEN → FIX_APPLIED → CLOSED`と正しく遷移し、
途中でQuality Gateが正しくFAIL→PASSに変わることを確認した。下記「実行ログ」参照）。
Agent Bの判定の質（本当に指摘が解消されたかの意味的な判断）はAgent Bの
実運用でのみ検証できる。

## Test 5: Agent BがSTILL_PRESENT判定

**種別: 未実行（Agent B実運用が必要）**

Status遷移のメカニズム自体（`FIX_APPLIED → OPEN`への差し戻し）は
`qframework.REVIEWER_OR_HUMAN_ONLY_TRANSITIONS`に定義されており
`transition.py`が受理することはコードレビューで確認できるが、
Agent Bが実際に「対応が不十分」と判定する場面は未実行。

## Test 6: 同一Issue再発

**種別: 機械的に検証済み**

`test_ids_and_dedupe.py::test_dedupe_reopens_closed_row_on_recurrence`で、
一度`CLOSED`になった指摘と同じ`(section, category, issue正規化文字列)`を
持つ新規指摘が現れた場合、新しい`review_id`を発行せず、**元の`review_id`を
`OPEN`へ再オープンする**ことを確認済み。

また`test_loop_guard.py::test_recurrence_threshold_triggers`で、
同一`review_id`が閾値回数以上再オープンされた場合に無限ループガードが
`BLOCKED`を要求することも確認済み。

## Test 7: Human Gate発生

**種別: 部分的に検証済み**

`test_quality_gate.py::test_blocked_human_fails_gate`で、
`requires_human=yes`かつ`status=BLOCKED_HUMAN`の行があるとQuality Gateが
FAILを返すことを確認済み。また`test_transition_rules.py`で
`severity=Critical`の`ACCEPTED_RISK`遷移が`human:`プレフィックスを持つ
アクターでなければ拒否されることも確認済み。実際にAgent Bが
`requires_human=yes`を正しく判定する場面（トレードオフの検出等）は未実行。

## Test 8: max_iterations到達

**種別: 機械的に検証済み**

`test_loop_guard.py::test_max_iterations_reached_blocks`で、
`current_iteration >= max_iterations`のときループガードが`BLOCKED`理由を
返すことを確認済み。

## Test 9: Critical/Highが0件になったQuality Gate

**種別: 機械的に検証済み**

`test_quality_gate.py::test_gate_passes_when_everything_closed_and_covered`
で確認済み。加えて上記「実行ログ」（Test 4欄参照）のend-to-endスモーク
テストで、実際にCriticalが1件CLOSEDになった時点でQuality Gateの判定が
FAIL→PASSに変わることを実際のCLIコマンド実行で確認済み。

## Test 10: REQ → DES → TESTのトレーサビリティ欠落

**種別: 機械的に検証済み**

`test_quality_gate.py::test_traceability_gap_fails_gate`および
`test_traceability_check.py::test_uncovered_req_detected`で、
`traceability/<project>.csv`上である`req_id`の全行で`des_id`が空の場合に
検出されることを確認済み。また
`test_quality_gate.py::test_traceability_covered_across_multiple_rows`で、
1つのREQ-IDが複数行に分散していても、いずれかの行に`des_id`があれば
正しく「カバー済み」と判定される（id-scheme.md記載のgroupby方式が
正しく実装されている）ことも確認済み。

## Test 11: CSVにカンマが混入しそうなケース

**種別: 機械的に検証済み**

`test_csv_hygiene.py::test_embedded_comma_is_rejected_on_read`で、
`issue`フィールドに`exchange(out, in)`のような読点でないコンマを含む
行を手作業で仕込んだCSVを読み込ませ、`SchemaViolation`が送出される
（フィールド数が想定と食い違うことで検出される）ことを確認済み。
`test_write_csv_strict_refuses_comma_in_field`で、書き込み側でも
カンマを含むフィールドを拒否することを確認済み。

## Test 12: 新しいdocument typeを追加

**種別: 機械的に検証済み（構造面）／未実行（実際のAgent A/B実運用での検証は未実施）**

`test_config_files_parse.py::test_every_document_type_has_a_template_and_lens`
で、`config/document-types/`に定義された全10文書種別
（system-architecture, requirements-spec, basic-design, detailed-design,
interface-spec, api-spec, data-spec, communication-spec, test-spec,
operation-design）それぞれに対応するテンプレートとレビュー観点ファイルが
存在することを確認済み。これらはすべて`config/`または
`.claude/skills/{doc-design,doc-review}/{templates,lenses}/`への追加のみで
実現されており、`.claude/skills/doc-quality-common/`・
`.claude/skills/doc-design/SKILL.md`・`.claude/skills/doc-review/SKILL.md`・
`.claude/skills/review-management/`のいずれも文書種別ごとの分岐を含まない
（`grep`で確認可能。目視でも文書種別名のハードコードがないことを確認済み）。

**未実施なのは**、実際にAgent A/Bへこれらの新しい文書種別を指定して
稼働させ、Common SKILLを一切変更せずに正しく動作することの実運用検証である。

---

## 実行ログ（Test 4 / Test 9関連の end-to-end スモークテスト）

以下は隔離された一時ディレクトリで実施した、決定的スクリプトのみによる
end-to-endパイプラインの実行結果である（実際のコマンド実行ログ、要約）。

```text
1. dedupe.py       : 新規指摘 1件、既存との重複なし -> unmatched.csv へ
2. assign_ids.py   : REV-001 を採番し、status=OPEN で追記
3. validate_csv.py : OK（スキーマ準拠）
4. transition.py --actor agent_a --new-status CLOSED
     -> TRANSITION REJECTED（意図通り拒否。Agent Aは自分の修正をCLOSEできない）
5. transition.py --actor agent_a --new-status FIX_APPLIED
     -> 成功
6. evaluate.py     : FAIL（FIX_APPLIED/DISPUTEDの未再レビュー行が残っている）
7. transition.py --actor agent_b --new-status CLOSED --re-review-verdict CONFIRMED_FIXED
     -> 成功
8. evaluate.py     : PASS（Quality Gate通過、COMPLETED）
```

この一連の流れにより、以下がコード上の主張ではなく**実行結果として**確認できた。

- Agent Aは`CLOSED`へ直接遷移できない（拒否される）
- `FIX_APPLIED`のまま放置された行はQuality Gateを通過させない
- Agent B（`agent_b`アクター）による`CLOSED`遷移を経て初めてQuality Gateが
  通過する
