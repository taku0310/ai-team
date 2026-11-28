"""Minimal, dependency-free stand-in for the bits of pytest this test
suite needs (an exception-expectation context manager). This repository
intentionally avoids adding pytest as a dependency just to run a handful
of deterministic-script tests; see run_tests.py for the runner itself.
"""
from __future__ import annotations

from contextlib import contextmanager


class _Raised:
    def __init__(self):
        self.value: BaseException | None = None


@contextmanager
def raises(expected_exception):
    box = _Raised()
    try:
        yield box
    except expected_exception as e:
        box.value = e
        return
    else:
        raise AssertionError(f"expected {expected_exception} to be raised, but nothing was")
