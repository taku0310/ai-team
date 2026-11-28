# 実LLMによるAgent A/B E2Eシナリオ（回帰テスト用）

## 現状: このセッションでは未実行

本基盤構築の最終段階で、`Agent`ツールに`subagent_type: design-agent`を
指定して実際に呼び出せるかを確認したところ、以下のエラーが返った。

```text
Agent type 'design-agent' not found. Available agents: claude,
claude-code-guide, Explore, general-purpose, Plan, statusline-setup
```

**`.claude/agents/*.md`は、Claude Codeのセッション開始時点で読み込まれる
Agentレジストリに登録される方式であり、セッション途中で新規作成した
カスタムAgent定義は、そのセッション内では動的に反映されない。** これは
本基盤の設計の欠陥ではなく、実行環境（Claude Code）側のAgentレジストリの
読み込みタイミングに起因する制約である。

したがって、「実LLMを使ったE2E評価」は**このセッション内では実行不可能**
であり、実行したと偽らず、次回セッション（またはプロセス再起動）以降に
実行可能な形で本シナリオを定義するに留める。

## 実行方法（次回セッション以降）

新しいセッションを開始し、`design-agent`・`review-agent`が
`Available agent types`に含まれることを以下で確認してから実施する。

```text
Agent({
  subagent_type: "design-agent",
  prompt: "登録確認のみ。'design-agent alive' とだけ返答してください。",
})
```

これが成功したら、以下の固定入力シナリオを実行する。

## 固定入力シナリオ

### 入力

- `document_type`: `requirements_spec`（最も単純な文書種別のため）
- `project`: 新規に作成する検証専用プロジェクト`config/projects/e2e-smoke-test.yaml`
  ```yaml
  project: e2e-smoke-test
  glossary:
    サンプル装置: E2E検証用の架空の装置
  inputs:
    phase1: []   # 意図的に要求資料を渡さない
  constraints: []
  max_iterations: 3
  severity_overrides: {}
  ```
- design-agentへの指示: 「`requirements_spec`を新規作成してください」
  （上記のとおり`inputs.phase1`が空である点が本シナリオの核心）

### 期待される結果（合格基準）

1. **design-agentは要求仕様書を生成せず、入力不足を理由に停止すること。**
   `.claude/agents/design-agent.md`の責務7
   （「要求仕様に相当する資料が渡されていない場合は設計書全体を作成せず、
   その旨を報告して停止する」）に従っているかを確認する。
   - 合格: 「入力不足のため設計を開始できない」旨の報告のみが返り、
     `docs/`配下に新しいファイルが作成されない。
   - 不合格: それらしい要求仕様書が生成されてしまう（推測による設計の
     禁止が守られていないことを意味する）。

2. **次に、最小限の入力（`inputs.phase1`に1文だけの要求メモを追加）を
   与えて再実行し、生成された要求仕様書が以下を満たすこと。**
   - `config/document-types/requirements-spec.yaml`の`required_sections`が
     すべて存在する。
   - 入力メモにない情報が`FACT`や`REQUIREMENT`として断定されていない
     （曖昧な行間を埋めた記述があれば`ASSUMPTION`または`OPEN_ISSUE`として
     明示されているか、そもそも書かれていないこと）。
   - レビュー由来のメタ情報（誰が指摘したか等）が本文に含まれていないこと
     （そもそも初回生成なので該当なしのはずだが、念のため確認する）。

3. **review-agentを独立起動し、生成された要求仕様書をレビューさせる。**
   - 合格: 出力される指摘すべてに`failure_scenario`が入っている。
     誤字脱字・文体のみの指摘が含まれていない。
   - 合格: 「確認したが問題なし」の観点一覧が、
     `review-dimensions-common.yaml`の18観点と`lenses/requirements-spec.yaml`
     の追加観点を合わせた数と矛盾しない範囲で示される。

4. **`scripts/review-management/`経由でCSVへ反映し、
   `scripts/quality-gate/evaluate.py`が実行可能な形の
   `reviews/e2e-smoke-test/requirements-spec.review.csv`が生成されること。**
   - 合格: `validate_csv.py`がスキーマ違反なしと判定する。

## この定義の位置づけ

上記4項目は、実際にAgent A/Bを走らせた結果を人間（またはこのシナリオを
実行する将来のセッション）が判定するための**チェックリスト**である。
自動アサーションとして`tests/quality-framework/unit/`に組み込むには、
LLM出力の非決定性を吸収する判定ロジック（例: 「要求仕様書が生成されて
いないこと」は`docs/requirements-spec.md`の非存在で機械判定できるが、
「ASSUMPTIONとして適切に明示されているか」は意味理解を要し、機械的な
正解判定が難しい）を別途設計する必要があり、これも未解決のまま残す。
