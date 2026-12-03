"""Shared by the pdfua, tagging and structure case modules: building a case from a document, a list of steps and an expectation."""

from __future__ import annotations

from .casegen import Spec
from .edit_common import step  # noqa: F401  (re-exported for the case modules)
from .tagging_pdf import Name, Raw, Ref, TaggedDoc, pt, untagged  # noqa: F401

WITNESS = ("qpdf (--check, --json) reads every saved file; the tree and the marked content are read from qpdf's reading of the bytes; "
           "pdftotext (poppler) reads the text; veraPDF reads the files that claim conformance; the display list of the unchanged page "
           "is computed by the kit's own recorder from the operator semantics; the expectation is what the generator put in")


def prov(note: str = "") -> dict:
    p = {"generator": "tools/gen (every byte of the input is chosen by the generator; the expected result follows the clauses in refs)", "witness": WITNESS}
    if note:
        p["note"] = note
    return p


PDFUA1 = "ISO 14289-1 (PDF/UA-1)"
PDFUA2 = "ISO 14289-2 (PDF/UA-2)"
TAGGED = "ISO 32000-2 14.7 (logical structure), 14.8 (tagged PDF)"
MC = "ISO 32000-2 14.6 (marked content)"


def case(suite: str, op: str, cid: str, pdf: bytes, steps: list, rows: list[str], refs: list[str], *, steps_expect: list | None = None,
         output: dict | None = None, save: dict | None = None, open_: dict | None = None, expect_extra: dict | None = None,
         inputs: dict | None = None, note: str = "", isolate: bool = False, status_ok: bool = True, args_extra: dict | None = None) -> Spec:
    args: dict = {"steps": steps}
    if open_:
        args["open"] = open_
    args["save"] = save if save is not None else {"mode": "full"}
    args.update(args_extra or {})
    expect: dict = {"status": "ok"}
    expect["steps"] = steps_expect if steps_expect is not None else [None] * len(steps)
    if output is not None:
        expect["output"] = output
    expect.update(expect_extra or {})
    files = {"input.pdf": pdf}
    extra = {}
    if inputs:
        extra = {"inputs": {k: {"file": f"{k}.pdf"} for k in inputs}}
        files.update({f"{k}.pdf": v for k, v in inputs.items()})
    return Spec(id=f"own:{suite}/{cid}", suite=suite, refs=refs, expect=expect, args=args, op=op, files=files,
                tags=[f"feature:{r}" for r in sorted(rows)], requires=[op], provenance=prov(note), isolate=isolate, operation_extra=extra)
