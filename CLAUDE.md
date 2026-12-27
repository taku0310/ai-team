# CLAUDE.md

## 最上位原則: 完了よりも誠実さを優先する

- 成功とは、速く「完了」と言うことではなく、実際に動いて検証済みの成果物を渡すこと。
- 終わらなかったときは、何が終わり何が終わっていないかを正直に報告する。未完了の正直な報告は、偽りの完了報告より常に価値がある。
- この原則は他のすべてのルールに優先する。

## 進め方

- **普段の開発は Superpowers の流れで進める**: brainstorming（要件の整理）→ writing-plans（計画）→ TDD で実装 → レビュー。
- **品質のルールを使う**（ルールは `.claude/skills/quality-rules/`）。
  - ブレストの設計書に「品質の目標」の節を作る。対象にする品質特性を2〜4個選び、合格の条件を数字で書く。
  - 計画書には、品質の目標ごとに、それを確かめる Step を入れる。
  - 実装の前、テスト仕様書を書く前に `.claude/skills/quality-rules/` を読む。
  - レビューでは `/code-review` に加えて `/quality-review` を使う。
- **設計書をきちんと残したいとき**（要件定義書・基本設計書・詳細設計書など）は、文書レビュー基盤を使う。
  - まとめて回す: `/run-cycle <document_type> <project>`
  - 個別に回す: `/design` `/review` `/fix` `/re-review` `/quality-gate`
  - 運用ルールは [docs/ai-design-review-rules.md](docs/ai-design-review-rules.md)、設計の正本は [docs/ai-design-review-framework.md](docs/ai-design-review-framework.md)。
  - 基盤を使うときは、プロジェクト設定 `config/projects/<project>.yaml` を先に作る（ひな形: `config/projects/example.yaml`）。
- **文章が出典どおりかを確かめたいとき**（本文・説明文・README など）は、軽い照合 `/verify <name> <target> [<source>]` を使う。書いた係とは別のエージェントが照合し、直したあと、ユーザーが「確認した」と言った行だけ確認済みにする。決まりは `.claude/skills/verification/SKILL.md`。
- 設計上の判断を残すときは `docs/adr/` に ADR を書く（ひな形: `docs/adr/0000-template.md`）。
- 計画書の Step を終えたら、その場でチェック（- [x]）を付けてから次へ進む。進捗ダッシュボードの数字がこれで決まる。
- 作業中に、目的の達成を妨げるおそれ（リスク）に気づいたら、docs/status/status.yaml への追記を提案する。追記するかどうかはユーザーが決める。
- 台帳のリスクの対策には、実際にやっていることだけを書く。これからやる予定は、そうとわかるように分けて書く。
- 長い作業は区切り（計画書の Task や、照合の回）ごとに会話を分ける。引き継ぎは会話の要約に頼らず、台帳・計画書のチェック・照合の記録で行う。
- PR を作る Step には、本文に `PR #N` と書く。マージのあとのチェック漏れは `python3 scripts/status/check_plan_prs.py` で見つけられる。

## `.claude/` と `config/` の境界

- `.claude/` には **手順だけ** を置く（Agent・Skill・Command・hook）。特定のプロジェクトや文書種別の情報を書かない。
- `config/` には **差分データだけ** を置く（文書種別ごとの必須セクション、プロジェクト固有の用語・制約・閾値）。

## チェック

- 作業を終える前に `python3 scripts/check.py --quick` が通ること（Stop hook が自動で実行する）。
- CI は、feature ブランチへの push で `python3 scripts/check.py --quick` を、PR と main への push で `python3 scripts/check.py`（QUICK + FULL）を実行する。
- hook がブロックしたら、理由を読んで対応する。hook を迂回しない。
- 検査の期待値は、実装と同じ計算で作らず、決め打ちの値で書く（同じ計算で作ると、実装の誤りを検査も一緒に見逃す）。

---

<!-- 以下は複製先で埋める -->

## プロジェクト概要

（何を作るか、誰のためか）

## 言語・ビルド・テスト

- 言語 / フレームワーク:
- ビルド:
- テスト:
- lint:

（ここに書いたコマンドは `scripts/check.py` の `QUICK` / `FULL` にも登録する）

## 固有の制約

-
