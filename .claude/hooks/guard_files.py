#!/usr/bin/env python3
"""PreToolUse(Read|Edit|Write|Grep) hook: blocks reading or writing secret files (.env, *.pem, id_rsa, ...)."""
from __future__ import annotations

from hooklib import block, is_secret_path, read_input


def main() -> None:
    data = read_input()
    if not data:
        return
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return
    for key in ("file_path", "path"):  # Read/Edit/Write use file_path, Grep uses path
        path = tool_input.get(key)
        if isinstance(path, str) and is_secret_path(path):
            block(f"秘密情報ファイル（{path}）の読み書きはブロックしました。必要ならユーザーに直接扱ってもらってください。")


if __name__ == "__main__":
    main()
