"""Shared helpers of the case modules: turning a finished document into a case."""

from __future__ import annotations

import copy

from .casegen import Spec
from .pdfb import Doc, N, S, Ref, D, base_doc  # noqa: F401

# What each generated case records about how its expectation was made. The witness is run by `build.py --witness`.
PROV = {"generator": "tools/gen (written from the ISO 32000-2 clauses in refs; every byte is chosen by the generator)",
        "witness": "qpdf 12.3.2 reads every object, stored and decoded stream bytes as constructed (build.py --witness)"}

WITNESS: dict[str, dict] = {}      # case id -> what the qpdf witness run compares
PDFIUM: dict[str, dict] = {}       # case id -> bytes and page count pdfium must read (the standing second witness)


def tags(*rows: str) -> list[str]:
    return [f"feature:{r}" for r in rows]


def tsub(t: dict) -> dict:
    return {k: v for k, v in t.items() if k in ("Size", "Root", "Info", "ID", "Prev", "XRefStm")}


def objs(entries: list[dict], positions: bool) -> list[dict]:
    out = []
    for e in copy.deepcopy(entries):
        if not positions:
            e.pop("offset", None)
            e.pop("container", None)
        out.append(e)
    return out


def from_doc(cid: str, doc: Doc, refs: list[str], rows: list[str], *, revisions: bool = False, positions: bool = False,
             witness: bool | str = True, version: str | None = None, extra_expect: dict | None = None,
             args: dict | None = None, suite: str = "syntax", provenance: dict | None = None,
             input_name: str = "input.pdf", pdf: bytes | None = None, trailer: bool = True,
             only: int | None = None) -> Spec:
    data = pdf if pdf is not None else doc.finish()
    last = doc.revisions[-1]
    hi = max(max(doc.cur, default=1), doc.max_num) + 2
    a = {"probe": [only, only] if only else [1, hi]}
    if revisions:
        a["revisions"] = True
    a.update(args or {})
    expect: dict = {"status": "ok", "version": version or doc.version}
    if trailer:
        expect["trailer"] = tsub(last["trailer"])
    expect["objects"] = objs([e for e in last["objects"] if only is None or e["number"] == only], positions)
    if revisions:
        expect["revisions"] = [
            {"xref_offset": r["xref_offset"], "xref_stream": r["xref_stream"], "end_offset": r["end_offset"],
             **({"eol_after_eof": r["eol_after_eof"]} if r["eol_after_eof"] != 1 else {}), "page_count": r["page_count"], "trailer": tsub(r["trailer"]), "objects": objs(r["objects"], positions)}
            for r in doc.revisions]
    if extra_expect:
        expect.update(extra_expect)
    PDFIUM[cid] = {"pdf": data, "pages": last["page_count"]}
    if witness is True:
        WITNESS[cid] = {"pdf": data, "objects": [e for e in last["objects"] if only is None or e["number"] == only], "probe": (a["probe"][0], a["probe"][1])}
    return Spec(id=cid, suite=suite, refs=refs, expect=expect, args=a, files={input_name: data},
                tags=tags(*rows), requires=["dump"] + (["dump:revisions"] if revisions else []),
                provenance=provenance or dict(PROV))
