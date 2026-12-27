---
description: コードの差分を、品質のルールのうち AI が判断するもの（check: ai）と照らしてレビューする（quality-review-agent を起動する）
argument-hint: [<比べる先>] [<project>]
---

# /quality-review

## 入力

引数は `$ARGUMENTS`（空白区切り）。左から順に次の名前で読む。どちらも省略できる。

- `<比べる先>`：差分の基準にするブランチかコミット。省略時は `origin/main`
- `<project>`：`config/projects/<project>.yaml` の名前。省略時、`config/projects/` に `example.yaml` 以外のファイルが1つだけあればそれ、なければ品質の値なしで進める

## 実行する係

`quality-review-agent` を `Agent` ツールで起動する。このコードを書いた係の説明や、会話の経緯は渡さない。

## 手順

1. `git fetch` してから、`git diff <比べる先>...HEAD` と `git diff --stat <比べる先>...HEAD` を取る。差分が空なら「差分なし」と伝えて終える。
2. `.claude/skills/quality-rules/rules.yaml` から、`area` が `code` か `review` のルールのうち、次のものを選ぶ。
   - `check: ai` のもの
   - `check: machine` で `fallback: ai` のもののうち、差分の言語でそのルールを確かめる lint（`.claude/skills/quality-rules/lint-map.md`）が `scripts/check.py` の `QUICK` に登録されていないもの
3. `<project>` があれば、その yaml の `quality:` を読む。
4. 係に、差分、変わったファイルの一覧、選んだルール、`quality:` を渡す。
5. 係の出力をそのまま見せる。重さごとの数を最初に書く。
6. 「重大」があれば、直すまでマージしないことを伝える。

## 直すのは誰か

指摘を直すのは書いた側（呼び出した会話）で、係ではない。直すときは `superpowers:receiving-code-review` の手順で、指摘が正しいかを確かめてから直す。

## 見ないもの

`check: machine` のルールは `scripts/check.py`（lint と検査）が確かめる。このコマンドでは見ない（手順2の `fallback: ai` のものを除く）。
