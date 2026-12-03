"""`compose`: a script of content-creation calls, then a save; judged by reading the saved files back (docs/suite-create.md).

Request: as `save` (docs/suite-write.md): `input` is the primary document (empty with `args.create`, or `args.writer` for the
streaming writer), `inputs` the font and image files by name, `args.steps` the calls, `args.save` the save options.
The answer carries a report per step, the refused calls and the saved files.
"""

from __future__ import annotations

from .. import readback
from ..cases import read_ref
from . import create_judge


def request(case):
    return readback.script_request(case)


def execute(case, adapter, payload, args):
    return readback.execute(case, adapter, payload, args)


def judge(case, resp):
    op = case.operation
    return create_judge.judge(case, resp, read_ref(case.base, op["input"]) if "input" in op else None)
