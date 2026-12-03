"""`pdfa_work`: a script of PDF/A calls on one document (check, prepare, save, report the XMP identification), judged by
veraPDF and qpdf (docs/suite-pdfa.md).

Request: `input` is the document; `args`: `open` (`editing`, `password`), `provider` (`package` gives the document the Fonts
package's faces), `steps`: each `{"do": ...}` with `set_info` (`key`, `value`), `check`/`prepare` (`options`), `name`
(`options`), `xmp`, `save` (`options`, `pdfa: false`, `pdfua: true`, `encryption`, `document_id`).
The answer carries a report per step (`violations`, `output`, ...), the refused calls and the saved files.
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
