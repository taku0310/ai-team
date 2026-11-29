"""Git helpers for dashboard tests. Uses repo-local config only."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


def _git(path: Path, *args: str, env: dict | None = None) -> str:
    full_env = dict(os.environ)
    full_env["GIT_CONFIG_GLOBAL"] = os.devnull
    full_env["GIT_CONFIG_SYSTEM"] = os.devnull
    if env:
        full_env.update(env)
    r = subprocess.run(["git", *args], cwd=str(path), env=full_env, capture_output=True, text=True, check=True)
    return r.stdout.strip()


def init_repo(path: Path) -> None:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "config", "user.name", "Test")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "commit.gpgsign", "false")


def commit(path: Path, files: dict[str, str], message: str, date: str) -> str:
    path = Path(path)
    for rel, content in files.items():
        f = path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
        _git(path, "add", rel)
    _git(path, "commit", "-q", "-m", message,
         env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    return _git(path, "rev-parse", "HEAD")
