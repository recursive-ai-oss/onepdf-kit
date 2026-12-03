"""Shared pieces of the `create` and `fonts` generators: a case builder over the script operations, reference documents
whose display lists the recorder computes, and the committed test fonts."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "record"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True
import record_interpret_core as recorder  # noqa: E402
from gen.casegen import Spec  # noqa: E402
from gen.interpret_pdf import Pdf  # noqa: E402

FONTS = Path(__file__).resolve().parent / "data" / "fonts"
ISO = "ISO 32000-2"
PROV = {"generator": "tools/gen/create_cases.py and tools/gen/fonts_cases.py (the script states what the library is asked to draw or embed; "
                     "the reference document spells out the operators and geometry that request means)",
        "witness": "qpdf --check and --json read every saved file; the recorder (tools/record, from ISO 32000-2) interprets the reference "
                   "document and the saved page; pdftotext reads text; fontTools reads embedded programs"}


def font(name: str) -> bytes:
    return (FONTS / name).read_bytes()


def tags(rows):
    return [f"feature:{r}" for r in ([rows] if isinstance(rows, str) else rows)]


def ref_text(content: str, res: str = "", media: str = "0 0 200 200", build=None, args=None) -> str:
    pdf = Pdf(content, res, media=media)
    if build:
        build(pdf)
    return recorder.record(pdf.finish(), dict(args or {}))


def case(specs: list, cid: str, suite: str, rows, refs, steps, *, op: str, create=True, page=(200, 200), files=None, inputs=None,
         outputs=None, expect=None, report=None, failures=None, failure_codes=None, save=None, isolate=False, writer=None,
         drawn=None, args=None, input_pdf: bytes | None = None, extra_args=None):
    """One script case. `steps` run after the first blank page (when `create` and a page size are given)."""
    steps = list(steps)
    if create and page and not writer:
        steps.insert(0, {"do": "blank_page", "index": 0, "width": page[0], "height": page[1]})
    a = {"steps": steps}
    if writer is not None:
        a["writer"] = writer
    elif create:
        a["create"] = True
    a["save"] = save if save is not None else {"mode": "full", "options": {}}
    if extra_args:
        a.update(extra_args)
    ex = {"status": "ok"}
    outs = outputs if outputs is not None else [{}]
    if drawn is not None:
        outs = [dict(outs[0], drawn=drawn)] + outs[1:]
    ex["outputs"] = outs
    if report:
        ex["report"] = {str(k): v for k, v in report.items()}
    if failures is not None:
        ex["failures"] = failures
        ex["outputs"] = outputs if outputs is not None else ([] if failures and failures[-1]["step"] >= len(steps) else [{}])
    if failure_codes:
        ex["failure_codes"] = {str(k): v for k, v in failure_codes.items()}
    if expect:
        ex.update(expect)
    fl = dict(files or {})
    extra = {}
    if inputs:
        extra["inputs"] = {}
        for name, fname in inputs.items():
            fl[fname] = font(fname) if (FONTS / fname).exists() else (IMAGES_DIR_READ(fname) if (IMAGES / fname).exists() else fl[fname])
            extra["inputs"][name] = {"file": fname}
    if input_pdf is not None:
        fl["input.pdf"] = input_pdf
    specs.append(Spec(id=f"own:{suite}/{cid}", suite=suite, refs=list(refs), expect=ex, args=a, op=op, files=fl, tags=tags(rows),
                      requires=[op], provenance=dict(PROV), isolate=isolate, operation_extra=extra))


def drawn_ref(content: str, res: str = "", media: str = "0 0 200 200", build=None, mask=None, page=0, options=None):
    """(files, drawn-spec) for a case whose page is compared with the display list of a reference document."""
    text = ref_text(content, res, media, build, options)
    item = {"page": page, "file": "expected.txt"}
    if mask:
        item["mask"] = mask
    if options:
        item["options"] = options
    return {"expected.txt": text.encode("utf-8")}, [item]


IMAGES = Path(__file__).resolve().parent / "data" / "images"


def IMAGES_DIR_READ(name: str) -> bytes:
    return (IMAGES / name).read_bytes()
