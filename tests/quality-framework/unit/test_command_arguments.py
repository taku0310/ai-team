"""Slash commands must not depend on how the harness numbers positional arguments.

Claude Code expands `$0`, `$1`, ... in a command body, and it counts from 0:
`/run-cycle requirements_spec example` put `example` into `$1` and left `$2`
unexpanded (seen 2026-12-06). So a command reads its arguments once from
`$ARGUMENTS` and names them in the body (`<document_type>`, `<project>`, ...).
"""
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
COMMANDS = REPO_ROOT / ".claude" / "commands"
POSITIONAL = re.compile(r"\$\d")


def _commands_with_arguments():
    for path in sorted(COMMANDS.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if "argument-hint:" in text:
            yield path, text


def test_commands_do_not_use_positional_placeholders():
    offenders = [
        f"{path.name}:{n}: {line.strip()}"
        for path, text in _commands_with_arguments()
        for n, line in enumerate(text.splitlines(), 1)
        if POSITIONAL.search(line)
    ]
    assert offenders == [], "positional $N placeholders left:\n" + "\n".join(offenders)


def test_commands_with_arguments_read_them_from_ARGUMENTS():
    missing = [path.name for path, text in _commands_with_arguments() if "$ARGUMENTS" not in text]
    assert missing == [], f"commands that take arguments but never read $ARGUMENTS: {missing}"
