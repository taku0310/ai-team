#!/usr/bin/env python3
"""PreToolUse(Bash) hook: blocks a few clearly dangerous commands.

Blocked:
  1. recursive+forced rm whose target is /, ~, $HOME, ., or *
  2. forced git push (--force / -f / +ref) to main or master, including a bare
     `git push -f` while main/master is checked out (--force-with-lease is not forced)
  3. reading or sending a secret file (.env, *.pem, id_rsa, ...): cat/head/source/grep
     on it, `< .env`, scp/rsync/nc, curl/wget uploads. Merely naming one
     (`cp .env.example .env`, `--env-file .env`, `ls *.pem`) is allowed.

This is a guard rail against accidents, not a sandbox: `bash -c`, `$(...)`, `eval`
and similar indirections are not inspected.
"""
from __future__ import annotations

import os
import shlex
import subprocess

from hooklib import block, is_secret_path, read_input

DANGEROUS_RM_TARGETS = {"/", "/*", "~", "~/", "~/*", "$HOME", "$HOME/", "${HOME}", ".", "./", "*", "./*",
    "..", "../", "${HOME}/", "${HOME}/*", "$HOME/*",
}
PROTECTED_BRANCHES = {"main", "master"}
SEPARATORS = {";", "&&", "||", "|", "&", "|&", "\n", "(", ")"}
PREFIXES = {"sudo", "command", "env", "nohup", "time", "exec"}
READ_VERBS = {"cat", "less", "more", "head", "tail", "bat", "nl", "tac", "source", ".", "base64", "xxd", "od", "strings"}
GREP_VERBS = {"grep", "egrep", "fgrep", "rg", "ag"}
SEND_VERBS = {"scp", "rsync", "nc", "ncat"}
UPLOAD_VERBS = {"curl", "wget"}


def _tokens(command: str) -> list[str]:
    lex = shlex.shlex(command, posix=True, punctuation_chars=True)
    lex.whitespace = " \t\r"  # keep newlines as command separators
    # Every other printable char (e.g. $ @ : , % +) is part of a word, as in a real shell.
    lex.wordchars += "".join(chr(c) for c in range(33, 127) if chr(c) not in ";&|()<>'\"\\#") + "#"
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError:  # unbalanced quotes: fall back to a rough split
        return command.replace("\n", " \n ").split(" ")


def _drop_heredoc_bodies(tokens: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("<<", "<<-") and i + 1 < len(tokens):
            j = i + 1
            if tokens[j] == "-":
                j += 1
            delim = tokens[j] if j < len(tokens) else ""
            # skip to the end of this line, then over body lines up to the delimiter line
            k = j + 1
            while k < len(tokens) and tokens[k] != "\n":
                out.append(tokens[k])
                k += 1
            while k < len(tokens) and not (tokens[k] == "\n" and k + 1 < len(tokens) and tokens[k + 1] == delim):
                k += 1
            i = k + 2
            continue
        out.append(tok)
        i += 1
    return out


def _split_commands(tokens: list[str]) -> list[list[str]]:
    commands: list[list[str]] = [[]]
    for tok in tokens:
        if tok in SEPARATORS:
            commands.append([])
        elif tok:
            commands[-1].append(tok)
    return [c for c in commands if c]


def _redirect_inputs(words: list[str]) -> tuple[list[str], list[str]]:
    """Split off redirections. Returns (words without redirections, files read via `<`)."""
    kept: list[str] = []
    inputs: list[str] = []
    i = 0
    while i < len(words):
        w = words[i]
        if w and set(w) <= set("<>&") and i + 1 < len(words):
            if w == "<":
                inputs.append(words[i + 1])
            i += 2
            continue
        kept.append(w)
        i += 1
    return kept, inputs


def _strip_prefix(words: list[str]) -> list[str]:
    while words and (words[0] in PREFIXES or ("=" in words[0] and not words[0].startswith("-"))):
        words = words[1:]
    return words


def _check_rm(args: list[str]) -> str | None:
    flags = [a for a in args if a.startswith("-") and a != "--"]
    targets = [a for a in args if not a.startswith("-")]
    short = "".join(f[1:] for f in flags if not f.startswith("--"))
    recursive = "r" in short.lower() or "--recursive" in flags
    force = "f" in short or "--force" in flags
    if recursive and force and any(t in DANGEROUS_RM_TARGETS for t in targets):
        return "広い範囲を消す rm -rf はブロックしました（対象: / ~ $HOME . * など）。消す対象を具体的なパスに絞ってください。"
    return None


def _current_branch(cwd: str | None) -> str | None:
    try:
        r = subprocess.run(
            ["git", "symbolic-ref", "--short", "-q", "HEAD"], cwd=cwd or None, capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _check_git(args: list[str], cwd: str | None) -> str | None:
    # skip git's global options: -C <path>, -c <key=value>, --git-dir=..., etc.
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] in ("-C", "-c") and i + 1 < len(args):
            if args[i] == "-C":
                cwd = os.path.join(cwd or os.getcwd(), args[i + 1])
            i += 2
        else:
            i += 1
    if i >= len(args) or args[i] != "push":
        return None
    rest = args[i + 1 :]
    forced = any(a in {"--force", "-f"} or (a.startswith("-") and not a.startswith("--") and "f" in a) for a in rest)
    positional = [a for a in rest if not a.startswith("-")]
    refspecs = positional[1:]  # positional[0] is the remote
    dests: list[str] = []
    plus = False
    for ref in refspecs:
        plus = plus or ref.startswith("+")
        dests.append(ref.lstrip("+").split(":")[-1].removeprefix("refs/heads/"))
    if not (forced or plus):
        return None
    if not dests or "HEAD" in dests:
        branch = _current_branch(cwd)
        if branch:
            dests.append(branch)
    for dest in dests:
        if dest in PROTECTED_BRANCHES:
            return f"{dest} への強制プッシュはブロックしました。履歴を書き換える必要があるなら、ユーザーに直接実行してもらってください。"
    return None


def _secret_reason(path: str) -> str:
    return f"秘密情報ファイル（{path}）の中身を読む・送るコマンドはブロックしました。中身が必要ならユーザーに確認してください。"


def _check_secrets(cmd: str, args: list[str]) -> str | None:
    positional = [a for a in args if not a.startswith("-")]
    if cmd in READ_VERBS or cmd in SEND_VERBS:
        candidates = [a.split(":", 1)[-1] if cmd in SEND_VERBS else a for a in positional]
    elif cmd in GREP_VERBS:
        has_pattern_flag = any(a in ("-e", "-f") or a.startswith(("--regexp", "--file")) for a in args)
        candidates = positional if has_pattern_flag else positional[1:]
    elif cmd in UPLOAD_VERBS:
        candidates = []
        for k, a in enumerate(args):
            value = a.split("=", 1)[-1] if not a.startswith("-") else ""
            if value.startswith("@"):
                candidates.append(value[1:])
            if a in ("-T", "--upload-file", "--post-file") and k + 1 < len(args):
                candidates.append(args[k + 1])
            if a.startswith("--post-file="):
                candidates.append(a.split("=", 1)[1])
    else:
        return None
    for c in candidates:
        if is_secret_path(c):
            return _secret_reason(c)
    return None


def check_command(command: str, cwd: str | None = None) -> str | None:
    for words in _split_commands(_drop_heredoc_bodies(_tokens(command))):
        words, inputs = _redirect_inputs(words)
        for f in inputs:
            if is_secret_path(f):
                return _secret_reason(f)
        words = _strip_prefix(words)
        if not words:
            continue
        cmd, args = os.path.basename(words[0]), words[1:]
        if cmd == "rm":
            reason = _check_rm(args)
        elif cmd == "git":
            reason = _check_git(args, cwd)
        else:
            reason = _check_secrets(cmd, args)
        if reason:
            return reason
    return None


def main() -> None:
    data = read_input()
    if not data:
        return
    tool_input = data.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else None
    reason = check_command(command, cwd)
    if reason:
        block(reason)


if __name__ == "__main__":
    main()
