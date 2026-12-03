"""`pageops`: page operations, geometry and print setup by a script, then a save (docs/suite-pages.md); the request and
the judging are those of `save` (ops/write.py).

Request: `input` is the primary document (`""` with `args.create`), `inputs` the other documents by name, `args` the
script (`open`, `create`, `sources`, `steps`, `save`). The answer carries the saved files and the calls the library
refused; the kit reads the files with qpdf and the adapter's own `dump` (tools/onepdf_kit/readback.py).
"""

from __future__ import annotations

from .. import readback
from ..cases import read_ref


def request(case):
    return readback.script_request(case)


def execute(case, adapter, payload, args):
    return readback.execute(case, adapter, payload, args)


def judge(case, resp):
    op = case.operation
    return readback.judge(case, resp, read_ref(case.base, op["input"]) if "input" in op else None)
