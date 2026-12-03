"""Operations: for each, how a case becomes a request and how an answer is judged.

A handler module has `request(case) -> (payload, args)` and `judge(case, response) -> problem text or None`,
and may have `check(case)` (validate a case without building a large request). Only the kit compares; an
adapter never sees an expectation.
"""

from __future__ import annotations


def handlers() -> dict:
    # One operation per line, sorted, so suites added side by side merge cleanly.
    from . import access
    from . import annot_edit
    from . import convert
    from . import create
    from . import dump
    from . import extract
    from . import fonts
    from . import form_edit
    from . import hyphenate
    from . import inspect
    from . import interpret
    from . import layout
    from . import layout_doc
    from . import layout_media
    from . import layout_paragraph
    from . import model
    from . import open_read
    from . import open_summary
    from . import pages
    from . import pdfa
    from . import pdfua
    from . import resolve
    from . import sig_read
    from . import sig_write
    from . import source_changed
    from . import structure
    from . import survive
    from . import tagging
    from . import text_string
    from . import try_open
    from . import write

    return {
        "access": access,
        "annot_edit": annot_edit,
        "compose": create,
        "dump": dump,
        "extract": extract,
        "fontwork": fonts,
        "form_edit": form_edit,
        "hyphenate": hyphenate,
        "inspect": inspect,
        "interpret": interpret,
        "layout": layout,
        "layout_doc": layout_doc,
        "layout_media": layout_media,
        "layout_paragraph": layout_paragraph,
        "model": model,
        "open_read": open_read,
        "open_summary": open_summary,
        "pageops": pages,
        "pdfa_convert": convert,
        "pdfa_work": pdfa,
        "resolve": resolve,
        "save": write,
        "sig_read": sig_read,
        "sig_write": sig_write,
        "source_changed": source_changed,
        "struct_work": structure,
        "survive": survive,
        "tag_work": tagging,
        "text_string": text_string,
        "try_open": try_open,
        "ua_work": pdfua,
    }
