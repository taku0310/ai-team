#!/usr/bin/env python3
"""Dependency-free test runner for a test directory (e.g. tests/quality-framework/unit/, tests/hooks/).

This repository does not have pytest installed and this framework
deliberately avoids adding third-party dependencies just to run its own
test suite. This runner discovers test_*.py files in the given directory,
calls every top-level test_* function, and provides a minimal `tmp_path`
fixture (a fresh temporary directory, as a pathlib.Path) for any test
function that declares a parameter with that name.

Usage:
    python3 tests/run_tests.py <test_dir>
"""
from __future__ import annotations

import importlib.util
import inspect
import sys
import tempfile
import traceback
from pathlib import Path



def load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def run(test_dir: Path) -> int:
    sys.path.insert(0, str(test_dir))
    # conftest.py wires up scripts/ on sys.path the same way pytest would.
    if (test_dir / "conftest.py").exists():
        load_module(test_dir / "conftest.py")

    test_files = sorted(test_dir.glob("test_*.py"))
    total = 0
    failures: list[tuple[str, str]] = []

    for test_file in test_files:
        module = load_module(test_file)
        for name, func in sorted(vars(module).items()):
            if not (name.startswith("test_") and inspect.isfunction(func)):
                continue
            total += 1
            params = inspect.signature(func).parameters
            kwargs = {}
            tmp_ctx = None
            if "tmp_path" in params:
                tmp_ctx = tempfile.TemporaryDirectory()
                kwargs["tmp_path"] = Path(tmp_ctx.name)
            try:
                func(**kwargs)
                print(f"PASS  {test_file.name}::{name}")
            except Exception:
                failures.append((f"{test_file.name}::{name}", traceback.format_exc()))
                print(f"FAIL  {test_file.name}::{name}")
            finally:
                if tmp_ctx is not None:
                    tmp_ctx.cleanup()

    print()
    print(f"{total - len(failures)}/{total} passed")
    if failures:
        print()
        print("FAILURES:")
        for name, tb in failures:
            print(f"--- {name} ---")
            print(tb)
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python3 tests/run_tests.py <test_dir>", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(run(Path(sys.argv[1]).resolve()))
