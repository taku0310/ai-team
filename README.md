# ai-team

個人開発用のベースリポジトリ。新しいプロジェクト（Web アプリ、iPhone アプリ、ソフト PLC など）を始めるときに、このリポジトリを複製して使う。言語やビルド系には依存せず、Claude Code との開発の進め方と、それを守る仕組みだけが入っている。

## 中身

| もの | 場所 | 役割 |
|---|---|---|
| Superpowers | `.claude/settings.json`（`enabledPlugins`） | 普段の開発の進め方（要件の整理 → 計画 → TDD → レビュー） |
| 文書レビュー基盤 | `.claude/agents` `commands` `skills`、`config/`、`scripts/`、`docs/ai-design-review-*.md` | 設計書を 設計 → レビュー → 修正 → 再レビュー → Quality Gate で仕上げる（`/run-cycle` など） |
| 軽い照合 | `.claude/commands/verify.md`、`agents/verify-agent.md`、`skills/verification/`、`scripts/verification/` | 書いた係とは別のエージェントが文章を出典と照合し、直して、人が確認して完了にする（`/verify`）。最後の直しも差分だけ照合し直し、言い切りの語は文書をまたいで確かめる。記録は `docs/verification/` |
| 計画書のチェック漏れ | `scripts/status/check_plan_prs.py` | マージ済みの PR なのにチェックが付いていない計画書の Step を挙げる（`gh` を使う。手で動かす） |
| 品質のルール | `.claude/skills/quality-rules/`、`scripts/quality/`、`.claude/agents/quality-review-agent.md`、`/quality-review` | 品質特性ごとのコーディング・テスト仕様書・レビューのルール（`rules.yaml`）。機械で確かめるものは検査と lint（`lint-map.md`）、層の向きは `check_layers.py`、判断の要るものはレビュー係（`/quality-review`） |
| hook | `.claude/hooks/`、`.claude/settings.json` | 危ない操作を止める、文書を検査する、作業終了時にチェックを走らせる |
| チェックの入り口 | `scripts/check.py` | Stop hook と CI が共通で呼ぶ。複製先で自分のコマンドを足す |
| CI | `.github/workflows/ci.yml` | feature ブランチへの push では形式チェックと `check.py --quick`。PR と `main` への push では、それに `FULL` を加えた全部（ジョブ名 `check`。ブランチ保護で必須にする） |
| 進捗ダッシュボード | `scripts/dashboard/`、`docs/status/status.yaml`、`/dashboard` | 計画書のチェックと台帳から、目的・成果・課題・リスクを1枚の HTML にまとめる |

## 複製のしかた

GitHub では自分のリポジトリを同じアカウントに fork できないので、**Template repository** として使う。

1. このリポジトリの GitHub の **Settings → General** で **Template repository** にチェックを入れる（最初の1回だけ）。
2. リポジトリのトップで **Use this template → Create a new repository** を押して、新しいリポジトリを作る。
3. 新しいリポジトリを clone して、下の「複製後にやること」を進める。

## 複製後にやること

何を作るかがまだ決まっていなければ、先に Superpowers の brainstorming で決めてよい。言語やテストのしかたは、決まってからでないと書けないためである。次の 1 → 2 → 3 の順に進める。

### 1. すぐやる（何を作るかに関係ない）

- [ ] ベース専用のものを消す: `.github/workflows/ci.yml` の「ベース専用」ステップ、`scripts/ci/check_no_project_names.py`、`tests/hooks/test_project_names.py`、目印ファイル `.ai-base`（消し忘れても、origin が違うので免除にはならない）
- [ ] `docs/superpowers/` の中身（このベース自身の設計書と計画）を消す
- [ ] GitHub に push したら、`bash scripts/setup/protect_main.sh` で `main` を保護する（PR 必須、CI の `check` 合格必須、force push 禁止。管理者にも適用）

### 2. brainstorming で何を作るかを決める

`scripts/check.py` の `QUICK` が空のあいだは、`check.py --quick` が「QUICK が空です」で失敗する。そのため、次のことが起きる。

- Claude の返答が終わるたびに、Stop hook が1回止める（続けて止めることはない）。
- push すると CI も失敗する。`main` を保護したあとは、PR をマージできない。

brainstorming を始めるときは、Claude に「`QUICK` が空で Stop hook が止めるのは承知のうえ。言語が決まるまで登録しない」と最初に伝える。中身のないダミーのコマンドを `QUICK` に入れて通すことはしない（チェックが通るように見えるだけになる）。

### 3. 決まったら、その場で書く（ここで Stop hook が静かになる）

この段が済むまで、hook（`guard_plan.py`）が計画書（`docs/superpowers/plans/`）の書き込みを止める。足りないものは `python3 scripts/setup/setup_status.py` で確かめられる。

- [ ] `CLAUDE.md` の「複製先で埋める」欄（プロジェクト概要、言語・ビルド・テスト、固有の制約）を書く
- [ ] `scripts/check.py` の `QUICK`（速いもの: lint、単体テスト）と `FULL`（重いもの: フルビルド、結合テスト）に自分のコマンドを足す。空のままだと `check.py` が失敗し、Stop hook と CI も止まる（`BASE` はベース自身のテストなので、そのまま残す）
- [ ] `.claude/skills/quality-rules/lint-map.md` を見て、その言語の lint と設定を `scripts/check.py` の `QUICK` に登録する（上限の数字は `config/projects/<project>.yaml` の `quality.thresholds` に書く）
- [ ] 層の分け方を決めたら、`config/projects/<project>.yaml` に `quality.layers` を書く（`scripts/quality/check_layers.py` が層の向きを検査する。書き方は `config/projects/example.yaml`）
- [ ] 文書レビュー基盤を使うなら、`config/projects/example.yaml` をコピーして `config/projects/<project>.yaml` を作る
- [ ] `docs/status/status.yaml` に、そのプロジェクトの目的とリスクを書く
- [ ] 言語ごとの `.gitignore` を追記する
- [ ] この README を、そのプロジェクトの README に書き換える

ここまで済んだら、writing-plans（計画）と TDD での実装に進む。

## 進捗ダッシュボード

上司など、開発の中身を見ない人に進み具合を伝えるための1枚の HTML。計画書の Step のチェック（`- [x]`）と、台帳に書いた目的・リスクから作る。

| 項目 | 内容 |
|---|---|
| 生成 | `/dashboard`、または `python3 scripts/dashboard/build.py`（出力は `build/dashboard.html`。警告があっても終了コードは 0） |
| 台帳 | `docs/status/status.yaml`（目的とリスクを書く。編集後は `check_docs.py` が形式を検査する） |
| 数字の元 | 計画書の Step のチェック。Step を終えたらその場でチェックを付ける |
| 公開 | ユーザーが求めたときだけ、Claude が Artifact で公開する（毎回確認）。リンクを開けない相手には HTML ファイルを直接渡す |

作業中にリスクに気づいたら、Claude が台帳への追記を提案する。追記するかどうかは自分で決める。

## hook

| hook | いつ | 何をするか |
|---|---|---|
| `guard_bash.py` | Bash を実行する前 | `rm -rf /`・`~`・`.`・`..`・`*` などの広い削除、`main`/`master` への強制プッシュ（`main` 上での引数なしの `git push -f` も含む）、秘密情報ファイルの中身を読む・送るコマンド（`cat .env`、`source .env`、`< .env`、`scp server.key` など）を止める。`cp .env.example .env` のように名前に触れるだけなら通す |
| `guard_files.py` | ファイルを読む・書く・Grep する前 | `.env`、`*.pem`、`*.key`、`id_rsa*` などの読み書きを止める（`.env.example` などは許可） |
| `guard_plan.py` | 計画書を書く前（Write と Bash） | 複製先で、CLAUDE.md の空欄・`check.py` の `QUICK`/`FULL`・台帳の `project`・README の冒頭のどれかが残っていれば、計画書（`docs/superpowers/plans/` の `.md`）の書き込みを止める。Bash では `>`・`tee`・`cp`・`mv` での書き込みと、`>>`・`touch` での新規作成を止める（読む・既存の計画書に足す・Edit は止めない）。ベースのリポジトリでは何もしない |
| `check_docs.py` | ファイルを書いた後 | `reviews/` のレビュー CSV と `config/` の YAML を検査し、違反を Claude に返して直させる |
| `stop_check.py` | Claude が作業を終えるとき | `scripts/check.py --quick` を実行し、失敗なら Claude に直させる。60 秒を超えたら警告だけ出して止めない |

hook は事故を防ぐための柵で、完全な防御ではない（`bash -c` や `$(...)` の中までは見ない）。止めたくない操作が止められたときは、ユーザー自身がターミナルで実行する。hook を変えるときは `tests/hooks/` のテストも直す。

`permissions.deny` で `.env.*` の Read も禁止しているため、`.env.example` も Claude の Read ツールでは読めない（hook 側は許可している）。サンプルを読ませたいときは内容をチャットに貼る。

## テスト

```bash
python3 scripts/check.py --quick
```

```bash
python3 scripts/check.py
```

`--quick` は `BASE`（ベース自身のテスト）と `QUICK` を、引数なしはそれに `FULL` を加えて実行する。複製先で `QUICK`（引数なしのときは `FULL` も）が空なら失敗する。ベースのリポジトリだけは、`.ai-base` に書いた `owner/name` と origin が一致するので免除される。

テストは Python 3 の標準ライブラリだけで動く（pytest などは不要）。個別に回すときは `python3 tests/run_tests.py tests/hooks` のように、テストのディレクトリを渡す。

## Windows で使う場合

hook は `python3` コマンドで起動する。Windows では `python3` が使えるようにしておく（Python 公式インストーラーの `py` だけでは動かない）。
