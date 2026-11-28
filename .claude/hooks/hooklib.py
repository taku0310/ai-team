"""Shared helpers for this repository's Claude Code hooks (stdlib only).

Contract: a hook that blocks writes its reason to stderr and exits 2.
A hook that has nothing to say exits 0. Malformed input never blocks,
so a bug in a hook cannot stop Claude Code from working.
"""
from __future__ import annotations

import fnmatch
import json
import os
import sys
from typing import NoReturn

SECRET_PATTERNS: tuple[str, ...] = (".env", ".env.*", "*.pem", "*.key", "id_rsa*", "id_ed25519*")
ALLOWED_SECRET_LIKE: tuple[str, ...] = (".env.example", ".env.sample", ".env.template", "*.pub")


def read_input() -> dict | None:
    try:
        data = json.loads(sys.stdin.read())
    except (ValueError, OSError):
        return None
    return data if isinstance(data, dict) else None


def block(reason: str) -> NoReturn:
    print(reason, file=sys.stderr)
    raise SystemExit(2)


def is_secret_path(path: str) -> bool:
    name = os.path.basename(path.rstrip("/"))
    if not name:
        return False
    if any(fnmatch.fnmatch(name, p) for p in ALLOWED_SECRET_LIKE):
        return False
    return any(fnmatch.fnmatch(name, p) for p in SECRET_PATTERNS)
