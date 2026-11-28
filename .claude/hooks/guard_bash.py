#!/usr/bin/env python3
"""PreToolUse(Bash) hook: blocks a few clearly dangerous commands.

Blocked:
  1. recursive+forced rm whose target is /, ~, $HOME, ., or *
  2. forced git push (--force / -f / +ref) to main or master
     (--force-with-lease is not treated as forced)
  3. any command that names a secret file (.env, *.pem, id_rsa, ...)
"""
from __future__ import annotations

import re
import shlex

from hooklib import block, is_secret_path, read_input

DANGEROUS_RM_TARGETS = {"/", "/*", "~", "~/", "~/*", "$HOME", "$HOME/", "${HOME}", ".", "./", "*", "./*"}
PROTECTED_BRANCHES = {"main", "master"}
SEPARATORS = re.compile(r"&&|\|\||;|\||\n")


def _split_words(part: str) -> list[str]:
    try:
        return shlex.split(part)
    except ValueError:
        return part.split()


def _strip_prefix(words: list[str]) -> list[str]:
    while words and (words[0] in {"sudo", "command", "env", "nohup", "time"} or "=" in words[0]):
        words = words[1:]
    return words


def _check_rm(args: list[str]) -> str | None:
    flags = [a for a in args if a.startswith("-")]
    targets = [a for a in args if not a.startswith("-")]
    short = "".join(f[1:] for f in flags if not f.startswith("--"))
    recursive = "r" in short.lower() or "--recursive" in flags
    force = "f" in short or "--force" in flags
    if recursive and force and any(t in DANGEROUS_RM_TARGETS for t in targets):
        return "広い範囲を消す rm -rf はブロックしました（対象: / ~ $HOME . * など）。消す対象を具体的なパスに絞ってください。"
    return None


def _check_git_push(args: list[str]) -> str | None:
    if not args or args[0] != "push":
        return None
    rest = args[1:]
    forced = any(a in {"--force", "-f"} or (a.startswith("-") and not a.startswith("--") and "f" in a) for a in rest)
    refs = [a for a in rest if not a.startswith("-")]
    for ref in refs:
        plus = ref.startswith("+")
        dest = ref.lstrip("+").split(":")[-1]
        dest = dest.removeprefix("refs/heads/")
        if dest in PROTECTED_BRANCHES and (forced or plus):
            return f"{dest} への強制プッシュはブロックしました。履歴を書き換える必要があるなら、ユーザーに直接実行してもらってください。"
    return None


def check_command(command: str) -> str | None:
    for part in SEPARATORS.split(command):
        words = _strip_prefix(_split_words(part.strip()))
        if not words:
            continue
        cmd, args = words[0], words[1:]
        reason = None
        if cmd == "rm":
            reason = _check_rm(args)
        elif cmd == "git":
            reason = _check_git_push(args)
        if reason:
            return reason
        for w in words:
            candidate = w.split("=", 1)[-1].lstrip("@")
            if is_secret_path(candidate):
                return f"秘密情報ファイル（{candidate}）を扱うコマンドはブロックしました。中身が必要ならユーザーに確認してください。"
    return None


def main() -> None:
    data = read_input()
    if not data:
        return
    command = (data.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return
    reason = check_command(command)
    if reason:
        block(reason)


if __name__ == "__main__":
    main()
