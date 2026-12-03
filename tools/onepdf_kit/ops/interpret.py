"""`interpret`: one page of the input interpreted into the display list, answered as its text form.

Request: the file as `input`; `args`: `page` (index, default 0), `options` (`box`, `apply_rotation`, `apply_user_unit`,
`scale`, `dpi`, `annotations` none|view|print, `generate_appearances`, `glyph_outlines`, `oc_override`
{`show`,`hide`} lists of group names), `decoders` (fixed test decoders, below), and the optional answers
`registry_ops`, `decoder_calls` and `meshes` (docs/suite-interpret.md).

Answer: `text` (display-list format 6) and `diagnostics` (list of {severity, message}).

Judging (docs/suite-interpret.md): the `text` is compared with the case's expected file record by record under the
tolerance of docs/tolerance.md. `expect.mask` lists fields the case leaves out of the comparison. `expect.warnings`
({min, max}) bounds the number of warning-or-worse diagnostics.
"""

from __future__ import annotations

import re

from ..cases import CaseError, b64, read_ref
from . import interpret_dlist as dl
from .interpret_extra import judge_more


def request(case):
    op = case.operation
    if "input" not in op:
        raise CaseError(f"{case.where}: an interpret case needs an input")
    return {"input": b64(read_ref(case.base, op["input"]))}, dict(op.get("args", {}))


def check(case) -> None:
    ex = case.expect
    if "bounds_ops" in case.operation.get("args", {}):
        return
    if ex.get("status") == "ok" and "file" not in ex and not ex.get("invariants_only"):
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
    if resp["status"] == "error" and ex.get("also_error") and resp["error"]["category"] == ex["also_error"]:
        return None       # a page over a limit may be refused with that error or skipped leniently; both are allowed
    if resp["status"] == "error":
        return f"the library refused the page ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    if "bounds_ops" in case.operation.get("args", {}):
        ops = case.operation["args"]["bounds_ops"]
        got = resp.get("bounds_results")
        if not isinstance(got, list) or len(got) != len(ops):
            return "the answer has no bounds_results for every operation"
        for k, (op, g) in enumerate(zip(ops, got)):
            e = _bounds_expected(op)
            if isinstance(e, list):
                if not isinstance(g, list) or len(g) != len(e) or any(abs(x - y) > 1e-9 for x, y in zip(e, g)):
                    return f"bounds_ops[{k}] {op['op']}: expected {e}, got {g}"
            elif e != g:
                return f"bounds_ops[{k}] {op['op']}: expected {e}, got {g}"
        return None
    text = resp.get("text")
    if not isinstance(text, str):
        return "the answer has no display list text"
    if ex.get("invariants_only"):
        return judge_invariants(ex, text, resp)
    expected = read_ref(case.base, {"file": ex["file"]}).decode("utf-8")
    why = dl.compare(expected, text, set(ex.get("mask", [])))
    if why:
        return why
    extra = judge_extras(case, resp, expected)
    if extra:
        return extra
    dmin = ex.get("diagnostics_min")
    if dmin is not None and len(resp.get("diagnostics", [])) < dmin:
        return f"diagnostics: {len(resp.get('diagnostics', []))}, expected at least {dmin}"
    w = ex.get("warnings")
    if w:
        n = sum(1 for d in resp.get("diagnostics", []) if d.get("severity") in ("warning", "error"))
        if n < w.get("min", 0) or n > w.get("max", 10**9):
            return f"diagnostics: {n} warnings, expected {w}"
    return None


_NONFINITE = re.compile(r"(?<![A-Za-z0-9/#_.])-?(?:nan|inf|huge)(?![A-Za-z0-9_.])")


def judge_invariants(ex, text: str, resp=None):
    """Cases whose exact output the standard leaves open (a runaway recursion, a real-world file): the list is well formed and
    bounded. `expect.invariants` adds, per case: `finite` (no nan, inf or huge number), `items_sane` (the items answer, asked for with the `items`
    argument, has finite, ordered bounds) and `min_records`."""
    why = _structure(ex, text)
    if why:
        return why
    inv = ex.get("invariants") or {}
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if len(lines) < inv.get("min_records", 0):
        return f"{len(lines)} records, expected at least {inv['min_records']}"
    if inv.get("finite"):
        for ln in lines:
            m = _NONFINITE.search(ln.split(" dict=", 1)[0])
            if m:
                return f"a non-finite number in a record: {ln[:120]}"
    if inv.get("items_sane"):
        # Real pages draw outside the page and under clips, so a bound is not held to the page or to the geometry: it must be finite
        # and ordered, and every item that paints must have one.
        items = (resp or {}).get("items")
        if not isinstance(items, list):
            return "the answer has no items"
        for k, it in enumerate(items):
            b = it.get("bounds")
            if not b or all(v is None for v in b):
                continue
            if any(v is None or v != v or abs(v) > 1e9 for v in b):
                return f"item {k}: bounds {b} are not finite"
            if b[0] > b[2] or b[1] > b[3]:
                return f"item {k}: bounds {b} are not ordered"
    return None


def _structure(ex, text: str):
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if not lines or lines[0] != "onepdf-display-list 6" or lines[-1] != "end-page":
        return "the display list is not a complete page"
    if len(lines) > ex.get("records_max", 10**9):
        return f"{len(lines)} records, expected at most {ex['records_max']}"
    depth = 0
    for ln in lines:
        k = ln.split(" ", 1)[0]
        depth += 1 if k in dl.OPEN or k in ("clip", "text-clip", "begin-mc", "page") else 0
        depth -= 1 if k in dl.CLOSERS or k in ("pop-clip", "end-mc", "end-page") else 0
        if depth < 0:
            return "a bracket is closed that was not opened"
    if depth != 0:
        return "the display list leaves a bracket open"
    return None


def _tight(text: str):
    """The device-space bounding box of every record that has geometry, aligned with the display list's items: one entry
    per record other than `gs`, null where the case does not judge the item (docs/suite-interpret.md, Items)."""
    out = []
    _, items = dl.parse(text)
    import re
    for kind, line, state in items:
        if kind in ("fill", "stroke", "fillstroke"):
            nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", line.split(" ", 2)[2] if kind != "stroke" else line.split(" ", 1)[1])]
            m = re.search(r"ctm=\[([^\]]*)\]", state)
            a, b, c, d, e, f = (float(x) for x in m.group(1).split())
            pts = []
            toks = (line.split(" ", 2)[2] if kind != "stroke" else line.split(" ", 1)[1]).split()
            i = 0
            while i < len(toks):
                t = toks[i]
                if t in "ML":
                    pts.append((float(toks[i + 1]), float(toks[i + 2])))
                    i += 3
                elif t == "C":
                    pts += [(float(toks[i + j]), float(toks[i + j + 1])) for j in (1, 3, 5)]
                    i += 7
                else:
                    i += 1
            dev = [(x * a + y * c + e, x * b + y * d + f) for x, y in pts]
            out.append([min(p[0] for p in dev), min(p[1] for p in dev), max(p[0] for p in dev), max(p[1] for p in dev)])
        else:
            out.append(None)
    return out


def judge_extras(case, resp, expected_text: str):
    ex = case.expect
    more = judge_more(case, resp)
    if more:
        return more
    if "items" in ex:
        items = resp.get("items")
        want = _tight(expected_text)
        if not isinstance(items, list):
            return "the answer has no items"
        # one item per record other than `gs`, plus the page's begin and end
        if len(items) != len(want) - 0 and ex["items"].get("count_exact", True):
            return f"items: {len(items)}, expected {len(want)} (one per record other than gs)"
        for k, (it, w) in enumerate(zip(items, want)):
            if w is None:
                continue
            b = it.get("bounds")
            if not b or any(v is None for v in b):
                return f"item {k}: no bounds"
            if not (b[0] <= w[0] + 1e-3 and b[1] <= w[1] + 1e-3 and b[2] >= w[2] - 1e-3 and b[3] >= w[3] - 1e-3):
                return f"item {k}: bounds {b} do not contain the geometry {[round(v, 3) for v in w]}"
    if "replay" in ex:
        r = ex["replay"]
        full = resp.get("text", "")
        rep = resp.get("replay_text")
        if not isinstance(rep, str):
            return "the answer has no replay_text"
        clip = r.get("clip")
        if clip is None:
            if dl.compare(full, rep, set()):
                return "a replay without a clip rectangle differs from the original display list"
        else:
            _, fi = dl.parse(full)
            _, ri = dl.parse(rep)
            fl = [x[1] for x in fi]
            rl = [x[1] for x in ri]
            j = 0
            for line in rl:
                while j < len(fl) and fl[j] != line:
                    j += 1
                if j == len(fl):
                    return f"replay record not found in order in the original: {line[:80]}"
                j += 1
            tight = _tight(expected_text)
            for k, w in enumerate(tight):
                if w is None:
                    continue
                hit = not (w[2] < clip[0] or w[0] > clip[2] or w[3] < clip[1] or w[1] > clip[3])
                if hit and fl[k] not in rl:
                    return f"replay dropped a record that touches the clip rectangle: {fl[k][:80]}"
            if len(rl) >= len(fl):
                return "the clip rectangle culled nothing"
            for k in r.get("culled", []):
                if fl[k] in rl:
                    return f"replay kept a record far outside the clip rectangle: {fl[k][:80]}"
    if "outlines" in ex:
        got = resp.get("glyphs")
        if not isinstance(got, list) or len(got) != len(ex["outlines"]):
            return f"glyph outlines: {len(got) if isinstance(got, list) else got!r} glyphs, expected {len(ex['outlines'])}"
        for k, (e, g) in enumerate(zip(ex["outlines"], got)):
            if e["code"] != g.get("code") or ("gid" in e and e["gid"] != g.get("gid")):
                return f"glyph {k}: expected code {e['code']} gid {e.get('gid')}, got code {g.get('code')} gid {g.get('gid')}"
            why = None if e["contours"] is None else _same_outline(e["contours"], g.get("path", []), ex.get("outlines_unordered", False))
            if why:
                return f"glyph {k} (code {e['code']}): {why}"
    if "base_device" in ex:
        got = resp.get("base_device") or {}
        if got != ex["base_device"]:
            return f"a device on the base class saw {got}, expected {ex['base_device']}"
    return None


def _bounds_expected(op):
    a = [float(x) for x in op["a"]]
    if op["op"] == "union":
        b = [float(x) for x in op["b"]]
        return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
    if op["op"] == "intersects":
        b = [float(x) for x in op["b"]]
        return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])
    if op["op"] == "inflate":
        d = float(op["amount"])
        return [a[0] - d, a[1] - d, a[2] + d, a[3] + d]
    if op["op"] == "finite":
        return all(not (isinstance(x, str)) for x in op["a"])
    if op["op"] == "size":
        return [a[2] - a[0], a[3] - a[1]]
    return None


def _contours(path):
    """A path (verbs M, L, Z, with curves flattened to their end points) as closed point lists."""
    out, cur = [], None
    for seg in path:
        v = seg[0]
        if v == "M":
            cur = [[seg[1], seg[2]]]
            out.append(cur)
        elif v == "L" and cur is not None:
            cur.append([seg[1], seg[2]])
        elif v == "C" and cur is not None:
            cur.append([seg[5], seg[6]]) if len(seg) > 6 else None
    return out


def _canon(c):
    """A closed contour as the lexicographically smallest rotation of its points rounded to 1e-4."""
    if len(c) > 1 and c[-1] == c[0]:
        c = c[:-1]
    pts = [(round(x, 4), round(y, 4)) for x, y in c]
    return min(tuple(pts[i:] + pts[:i]) for i in range(len(pts))) if pts else ()


def _same_outline(expected, path, unordered=False):
    got = _contours(path)
    if len(got) != len(expected):
        return f"{len(got)} contours, expected {len(expected)}"
    if unordered:
        a, b = sorted(_canon(c) for c in expected), sorted(_canon(c) for c in got)
        return None if a == b else f"contours {b} differ from {a}"
    for e, g in zip(expected, got):
        if g and len(g) == len(e) + 1 and g[-1] == g[0]:
            g = g[:-1]
        if len(g) != len(e):
            return f"a contour of {len(g)} points, expected {len(e)}"
        # the same cycle of points, from any starting point, within 1e-4 em
        ok = any(all(abs(g[(i + s) % len(g)][0] - e[i][0]) < 1e-4 and abs(g[(i + s) % len(g)][1] - e[i][1]) < 1e-4 for i in range(len(e))) for s in range(len(g)))
        if not ok:
            return f"contour {g} differs from {e}"
    return None
