"""Operations: for each, how a case becomes a request and how an answer is judged.

A handler module has `request(case) -> (payload, args)` and `judge(case, response) -> problem text or None`,
and may have `check(case)` (validate a case without building a large request). Only the kit compares; an
adapter never sees an expectation.
"""

from __future__ import annotations


def handlers() -> dict:
    # One operation per line, sorted, so suites added side by side merge cleanly.
    from . import access
    from . import create
    from . import dump
    from . import extract
    from . import fonts
    from . import inspect
    from . import interpret
    from . import model
    from . import open_read
    from . import open_summary
    from . import pages
    from . import resolve
    from . import source_changed
    from . import text_string
    from . import try_open
    from . import write

    return {
        "access": access,
        "compose": create,
        "dump": dump,
        "extract": extract,
        "fontwork": fonts,
        "inspect": inspect,
        "interpret": interpret,
        "model": model,
        "open_read": open_read,
        "open_summary": open_summary,
        "pageops": pages,
        "resolve": resolve,
        "save": write,
        "source_changed": source_changed,
        "text_string": text_string,
        "try_open": try_open,
    }
