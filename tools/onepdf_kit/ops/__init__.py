"""Operations: for each, how a case becomes a request and how an answer is judged.

A handler module has `request(case) -> (payload, args)` and `judge(case, response) -> problem text or None`,
and may have `check(case)` (validate a case without building a large request). Only the kit compares; an
adapter never sees an expectation.
"""

from __future__ import annotations


def handlers() -> dict:
    # One operation per line, sorted, so suites added side by side merge cleanly.
    from . import dump, pages, write

    return {
        "dump": dump,
        "pageops": pages,
        "save": write,
    }
