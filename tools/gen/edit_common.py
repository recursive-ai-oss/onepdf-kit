"""Shared by the forms and annotate case modules: turning a document, a list of steps and an expectation into a case."""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path

from .casegen import Spec

KIT = Path(__file__).resolve().parents[2]

WITNESS_TEXT = ("qpdf (--check, --json) reads every saved file; pdftotext (poppler) and pypdfium2 (pdfium) read its text; "
                "the expectation is what the generator put in, read through the clause named in refs")


def prov(extra: str = "") -> dict:
    p = {"generator": "tools/gen (every byte of the input is chosen by the generator; the expected result follows the clauses in refs)",
         "witness": WITNESS_TEXT}
    if extra:
        p["note"] = extra
    return p


def step(do: str, **kw) -> dict:
    d = {"do": do}
    d.update(kw)
    return d


def make_case(suite: str, op: str, cid: str, pdf: bytes, steps: list, steps_expect: list | None, output: dict | None, rows: list[str],
              refs: list[str], *, save: dict | None = None, open_: dict | None = None, expect_extra: dict | None = None,
              extra_files: dict | None = None, note: str = "", requires: list | None = None) -> Spec:
    args = {"steps": steps}
    if open_:
        args["open"] = open_
    args["save"] = save if save is not None else {"mode": "full"}
    expect: dict = {"status": "ok"}
    expect["steps"] = steps_expect if steps_expect is not None else [None] * len(steps)
    if output is not None:
        expect["output"] = output
    if expect_extra:
        expect.update(expect_extra)
    files = {"input.pdf": pdf}
    files.update(extra_files or {})
    s = Spec(id=f"own:{suite}/{cid}", suite=suite, refs=refs, expect=expect, args=args, op=op, files=files,
             tags=[f"feature:{r}" for r in sorted(rows)], requires=requires or [op], provenance=prov(note))
    return s


def compress(case_ids: list[str], by_row: dict[str, list[str]]) -> dict[str, str]:
    """For every row the pattern cell that matches exactly the cases tagged with it: `dir/*` where a whole directory carries the
    row, the case ids otherwise."""
    dirs: dict[str, list[str]] = {}
    for c in case_ids:
        dirs.setdefault(c.rsplit("/", 1)[0], []).append(c)
    out = {}
    for row, ids in by_row.items():
        want = set(ids)
        pats = []
        used = set()
        for d, members in sorted(dirs.items()):
            hit = [m for m in members if m in want]
            if hit and len(hit) == len(members) and len(members) > 1:
                if any(fnmatch.fnmatchcase(c, d + "/*") and c not in want for c in case_ids):
                    continue
                pats.append(d + "/*")
                used.update(m for m in case_ids if fnmatch.fnmatchcase(m, d + "/*"))
        pats += sorted(want - used)
        # a pattern must match exactly the tagged cases
        for p in pats:
            for c in case_ids:
                if fnmatch.fnmatchcase(c, p) and c not in want:
                    raise SystemExit(f"pattern {p} of {row} also matches {c}")
        out[row] = ", ".join(pats)
    return out
