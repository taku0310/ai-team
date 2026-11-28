# ai-team

個人開発用のベースリポジトリ。新しいプロジェクト（Web アプリ、iPhone アプリ、ソフト PLC など）を始めるときに、このリポジトリを複製して使う。言語やビルド系には依存せず、Claude Code との開発の進め方と、それを守る仕組みだけが入っている。

## 中身

| もの | 場所 | 役割 |
|---|---|---|
| Superpowers | `.claude/settings.json`（`enabledPlugins`） | 普段の開発の進め方（要件の整理 → 計画 → TDD → レビュー） |
| 文書レビュー基盤 | `.claude/agents` `commands` `skills`、`config/`、`scripts/`、`docs/ai-design-review-*.md` | 設計書を 設計 → レビュー → 修正 → 再レビュー → Quality Gate で仕上げる（`/run-cycle` など） |
| hook | `.claude/hooks/`、`.claude/settings.json` | 危ない操作を止める、文書を検査する、作業終了時にチェックを走らせる |
| チェックの入り口 | `scripts/check.py` | Stop hook と CI が共通で呼ぶ。複製先で自分のコマンドを足す |
| CI | `.github/workflows/ci.yml` | 設定ファイル・レビュー CSV の形式チェックと `scripts/check.py` |

## 複製のしかた

GitHub では自分のリポジトリを同じアカウントに fork できないので、**Template repository** として使う。

1. このリポジトリの GitHub の **Settings → General** で **Template repository** にチェックを入れる（最初の1回だけ）。
2. リポジトリのトップで **Use this template → Create a new repository** を押して、新しいリポジトリを作る。
3. 新しいリポジトリを clone して、下の「複製後にやること」を進める。

## 複製後にやること

- [ ] `CLAUDE.md` の「複製先で埋める」欄（プロジェクト概要、言語・ビルド・テスト、固有の制約）を書く
- [ ] `scripts/check.py` の `QUICK`（速いもの: lint、単体テスト）と `FULL`（重いもの: フルビルド、結合テスト）に自分のコマンドを足す
- [ ] 文書レビュー基盤を使うなら、`config/projects/example.yaml` をコピーして `config/projects/<project>.yaml` を作る
- [ ] ベース専用のチェックを消す: `.github/workflows/ci.yml` の「ベース専用」ステップ、`scripts/ci/check_no_project_names.py`、`tests/hooks/test_project_names.py`
- [ ] `docs/superpowers/` の中身（このベース自身の設計書と計画）を消す
- [ ] 言語ごとの `.gitignore` を追記する
- [ ] この README を、そのプロジェクトの README に書き換える

## hook

| hook | いつ | 何をするか |
|---|---|---|
| `guard_bash.py` | Bash を実行する前 | `rm -rf /`・`~`・`.`・`..`・`*` などの広い削除、`main`/`master` への強制プッシュ（`main` 上での引数なしの `git push -f` も含む）、秘密情報ファイルの中身を読む・送るコマンド（`cat .env`、`source .env`、`< .env`、`scp server.key` など）を止める。`cp .env.example .env` のように名前に触れるだけなら通す |
| `guard_files.py` | ファイルを読む・書く・Grep する前 | `.env`、`*.pem`、`*.key`、`id_rsa*` などの読み書きを止める（`.env.example` などは許可） |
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

テストは Python 3 の標準ライブラリだけで動く（pytest などは不要）。個別に回すときは `python3 tests/run_tests.py tests/hooks` のように、テストのディレクトリを渡す。

## Windows で使う場合

hook は `python3` コマンドで起動する。Windows では `python3` が使えるようにしておく（Python 公式インストーラーの `py` だけでは動かない）。
