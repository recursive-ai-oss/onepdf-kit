"""`interpret`: one page of the input interpreted into the display list, answered as its text form.

Request: the file as `input`; `args`: `page` (index, default 0), `options` (`box`, `apply_rotation`, `apply_user_unit`,
`scale`, `dpi`, `annotations` none|view|print, `generate_appearances`, `glyph_outlines`, `oc_override`
{`show`,`hide`} lists of group names), `decoders` (fixed test decoders, below).

Answer: `text` (display-list format 6) and `diagnostics` (list of {severity, message}).

Judging (docs/suite-interpret.md): the `text` is compared with the case's expected file record by record under the
tolerance of docs/tolerance.md. `expect.mask` lists fields the case leaves out of the comparison. `expect.warnings`
({min, max}) bounds the number of warning-or-worse diagnostics.
"""

from __future__ import annotations

from ..cases import CaseError, b64, read_ref
from . import interpret_dlist as dl


def request(case):
    op = case.operation
    if "input" not in op:
        raise CaseError(f"{case.where}: an interpret case needs an input")
    return {"input": b64(read_ref(case.base, op["input"]))}, dict(op.get("args", {}))


def check(case) -> None:
    ex = case.expect
    if ex.get("status") == "ok" and "file" not in ex:
        raise CaseError(f"{case.where}: expect.file names the recorded display list")
    if "file" in ex:
        read_ref(case.base, {"file": ex["file"]})


def judge(case, resp) -> str | None:
    ex = case.expect
    if ex["status"] == "error":
        if resp["status"] != "error":
            return f"expected error {ex['category']!r}, the library interpreted the page"
        cat = resp["error"]["category"]
        return None if cat == ex["category"] else f"expected error category {ex['category']!r}, got {cat!r}"
    if resp["status"] == "error":
        return f"the library refused the page ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    text = resp.get("text")
    if not isinstance(text, str):
        return "the answer has no display list text"
    expected = read_ref(case.base, {"file": ex["file"]}).decode("utf-8")
    why = dl.compare(expected, text, set(ex.get("mask", [])))
    if why:
        return why
    dmin = ex.get("diagnostics_min")
    if dmin is not None and len(resp.get("diagnostics", [])) < dmin:
        return f"diagnostics: {len(resp.get('diagnostics', []))}, expected at least {dmin}"
    w = ex.get("warnings")
    if w:
        n = sum(1 for d in resp.get("diagnostics", []) if d.get("severity") in ("warning", "error"))
        if n < w.get("min", 0) or n > w.get("max", 10**9):
            return f"diagnostics: {n} warnings, expected {w}"
    return None
