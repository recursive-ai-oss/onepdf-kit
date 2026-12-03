"""`pdfa_convert`: convert one file to PDF/A, judged by veraPDF and qpdf (docs/suite-convert.md).

Request: `input` is the file; `args`: `via` (`stream` default, `document`, `path`, `document_path`), `options` (`part`,
`conformance`, `substitute_fonts`, `unknown_fonts`, `remove_forbidden`, `document_id`, `language`, `password`, `provider`).
The answer carries one step report (`changes`, `warnings`, `profile`, or `refused` with `violations`, `bytes_written`), the
refused call and the converted file.
"""

from __future__ import annotations

from .. import readback
from ..cases import read_ref
from . import pdfa_judge


def request(case):
    return readback.script_request(case)


def execute(case, adapter, payload, args):
    return readback.execute(case, adapter, payload, args)


def judge(case, resp):
    op = case.operation
    return pdfa_judge.judge(case, resp, read_ref(case.base, op["input"]) if "input" in op else None)
