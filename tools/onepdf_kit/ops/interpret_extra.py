"""The optional answers of `interpret` beyond the display-list text (docs/suite-interpret.md, Optional answers).

- `registry_results`: what each `registry_ops` step answered, compared entry by entry on the keys the case states.
- `decoder_calls`: what the test decoders were asked (filter, encoded data and globals, declared size, colour transform).
- `meshes`: the decoded mesh of every `sh` (types 4 to 7), compared as resolved triangles and patches, not by index.
- `art`: invariants of a generated annotation appearance read from the display list (counts, colours, device-space bounds).
"""

from __future__ import annotations

import re

from . import interpret_dlist as dl

TOL = 1e-4


def _eq(e, g) -> bool:
    if isinstance(e, bool) or isinstance(g, bool):
        return e is g
    if isinstance(e, (int, float)) and isinstance(g, (int, float)):
        return abs(e - g) <= TOL + 1e-6 * max(abs(e), abs(g))
    return e == g


def _subset(e: dict, g, where: str):
    if not isinstance(g, dict):
        return f"{where}: expected an object, got {g!r}"
    for k, v in e.items():
        if k not in g:
            return f"{where}: no {k!r} in {g}"
        if not _eq(v, g[k]):
            return f"{where}.{k}: expected {v!r}, got {g[k]!r}"
    return None


def _list(name, exp, got):
    if not isinstance(got, list) or len(got) != len(exp):
        return f"{name}: {len(got) if isinstance(got, list) else got!r} entries, expected {len(exp)}"
    for i, (e, g) in enumerate(zip(exp, got)):
        if isinstance(e.get("images"), list):
            why = _subset({k: v for k, v in e.items() if k != "images"}, g, f"{name}[{i}]")
            if why:
                return why
            why = _list(f"{name}[{i}].images", e["images"], g.get("images"))
        else:
            why = _subset(e, g, f"{name}[{i}]")
        if why:
            return why
    return None


def _nums(e, g, name):
    if not isinstance(g, list) or len(g) != len(e):
        return f"{name}: {len(g) if isinstance(g, list) else g!r} numbers, expected {len(e)}"
    for i, (x, y) in enumerate(zip(e, g)):
        if y is None or abs(x - y) > TOL + 1e-6 * abs(x):
            return f"{name}[{i}]: expected {x}, got {y}"
    return None


def _triangles(m):
    """The mesh's triangles as lists of vertex data: the library's own indexing does not matter."""
    st = m["stride"]
    v = m["vertices"]
    t = m["triangles"]
    return [[v[t[i + k] * st:(t[i + k] + 1) * st] for k in range(3)] for i in range(0, len(t), 3)]


def _lattice(e, g):
    """Lattice meshes: the vertices in row order, and every triangle inside one cell of the lattice."""
    st, vpr = g["stride"], e["vpr"]
    flat = [x for v in e["vertices"] for x in v]
    why = _nums(flat, g["vertices"][:len(flat)] if len(g["vertices"]) >= len(flat) else g["vertices"], "vertices")
    if why:
        return why
    if g["vertex_count"] != len(e["vertices"]):
        return f"{g['vertex_count']} vertices, expected {len(e['vertices'])}"
    t = g["triangles"]
    for i in range(0, len(t), 3):
        rows = [x // vpr for x in t[i:i + 3]]
        cols = [x % vpr for x in t[i:i + 3]]
        if max(rows) - min(rows) > 1 or max(cols) - min(cols) > 1 or len(set(t[i:i + 3])) != 3:
            return f"triangle {i // 3} {t[i:i + 3]} does not lie in one cell of the lattice"
    return None


def judge_more(case, resp) -> str | None:
    ex = case.expect
    if "registry_results" in ex:
        why = _list("registry_results", ex["registry_results"], resp.get("registry_results"))
        if why:
            return why
    if "decoder_calls" in ex:
        why = _list("decoder_calls", ex["decoder_calls"], resp.get("decoder_calls"))
        if why:
            return why
    if "meshes" in ex:
        got = resp.get("meshes")
        if not isinstance(got, list) or len(got) != len(ex["meshes"]):
            return f"meshes: {len(got) if isinstance(got, list) else got!r}, expected {len(ex['meshes'])}"
        for k, (e, g) in enumerate(zip(ex["meshes"], got)):
            for key in ("stride", "patch_count", "patch_divisions", "truncated", "vertex_count", "triangle_count"):
                if key in e and not _eq(e[key], g.get(key)):
                    return f"meshes[{k}].{key}: expected {e[key]!r}, got {g.get(key)!r}"
            if "lattice" in e:
                why = _lattice(e["lattice"], g)
                if why:
                    return f"meshes[{k}]: {why}"
            if "divisions_in" in e and g.get("patch_divisions") not in e["divisions_in"]:
                return f"meshes[{k}].patch_divisions: {g.get('patch_divisions')!r} is none of {e['divisions_in']}"
            if "triangles" in e:
                tg = _triangles(g)
                if len(tg) != len(e["triangles"]):
                    return f"meshes[{k}]: {len(tg)} triangles, expected {len(e['triangles'])}"
                for i, (te, tgot) in enumerate(zip(e["triangles"], tg)):
                    for j in range(3):
                        why = _nums(te[j], tgot[j], f"meshes[{k}].triangle[{i}].vertex[{j}]")
                        if why:
                            return why
            for key in ("patch_points", "patch_parameters"):
                if key in e:
                    why = _nums(e[key], g.get(key), f"meshes[{k}].{key}")
                    if why:
                        return why
    if ex.get("meshes_divisions_monotone"):
        divs = [g.get("patch_divisions") for g in resp.get("meshes", [])]
        if any(a < b for a, b in zip(divs, divs[1:])):
            return f"meshes: the divisions per patch side {divs} grow with the patch count"
    if "art" in ex:
        why = judge_art(ex["art"], resp.get("text", ""))
        if why:
            return why
    return None


# ---------------------------------------------------------------- generated annotation art


def _records(text: str):
    """The records between each `begin-annot` and its `end-annot`, as (kind, line, gs line)."""
    _, items = dl.parse(text)
    out, inside = [], False
    for it in items:
        if it[0] == "begin-annot":
            inside = True
            out.append([])
        elif it[0] == "end-annot":
            inside = False
        elif inside:
            out[-1].append(it)
    return out


def _verts(line):
    toks = line.split()
    pts, i = [], 1
    while i < len(toks):
        t = toks[i]
        if t in ("M", "L"):
            pts.append((float(toks[i + 1]), float(toks[i + 2])))
            i += 3
        elif t == "C":
            pts += [(float(toks[i + j]), float(toks[i + j + 1])) for j in (1, 3, 5)]
            i += 7
        else:
            i += 1
    return pts


def _to_device(pts, state):
    m = re.search(r"ctm=\[([^\]]*)\]", state)
    a, b, c, d, e, f = (float(x) for x in m.group(1).split())
    return [(x * a + y * c + e, x * b + y * d + f) for x, y in pts]


def _color(state, which):
    m = re.search(rf"{which}=(\w+\([^)]*\)|\S+)", state)
    return m.group(1) if m else None


def _same_field(want: str, got: str) -> bool:
    if want == got:
        return True
    a = re.findall(r"-?\d+(?:\.\d+)?", want)
    b = re.findall(r"-?\d+(?:\.\d+)?", got)
    if len(a) != len(b) or re.sub(r"-?\d+(?:\.\d+)?", "#", want) != re.sub(r"-?\d+(?:\.\d+)?", "#", got):
        return False
    return all(abs(float(x) - float(y)) <= 0.002 for x, y in zip(a, b))


def judge_art(art, text):
    """`art` is a list, one entry per annotation bracket in order: `count` (records of each kind) and `shapes`. A shape asks that
    at least one record of its `kind` exists whose stated fields agree: `fill` and `stroke` colours (as the format writes them),
    `lw`, `bm`, `fa`, `sa`, `cap`, `join`, `dash`, `evenodd`, `box` (device-space bounds within `tol`, default 0.02), `points`
    (device-space vertices that must all occur), `text` (a substring of the shown codes as Latin-1), and `min`/`max` counts of
    matching records (default at least one)."""
    brackets = _records(text)
    if len(brackets) != len(art):
        return f"art: {len(brackets)} annotation brackets, expected {len(art)}"
    for bi, (spec, recs) in enumerate(zip(art, brackets)):
        for kind, n in spec.get("count", {}).items():
            have = sum(1 for r in recs if r[0] == kind)
            if have != n:
                return f"art[{bi}]: {have} `{kind}` records, expected {n}"
        for si, sh in enumerate(spec.get("shapes", [])):
            tol = sh.get("tol", 0.02)
            found = 0
            for kind, line, state in recs:
                if kind != sh["kind"]:
                    continue
                ok = True
                for key in ("fill", "stroke"):
                    if key in sh:
                        got = _color(state, key)
                        ok = ok and got is not None and _same_field(sh[key], got)
                for key in ("lw", "bm", "fa", "sa", "cap", "join", "phase"):
                    if key in sh:
                        got = _color(state, key)
                        ok = ok and got is not None and _same_field(str(sh[key]), got)
                if "dash" in sh:
                    m = re.search(r"dash=\[([^\]]*)\]", state)
                    ok = ok and m is not None and _same_field(sh["dash"], m.group(1))
                dev = _to_device(_verts(line), state) if kind in ("fill", "stroke", "fillstroke", "clip") else []
                if ok and "box" in sh:
                    ok = bool(dev) and all(abs(x - y) <= tol for x, y in zip(
                        [min(p[0] for p in dev), min(p[1] for p in dev), max(p[0] for p in dev), max(p[1] for p in dev)], sh["box"]))
                if ok and "points" in sh:
                    ok = all(any(abs(px - x) <= tol and abs(py - y) <= tol for x, y in dev) for px, py in sh["points"])
                if ok and "evenodd" in sh:
                    ok = (line.split(" ")[1] == "evenodd") == sh["evenodd"]
                if ok and "text" in sh:
                    m = re.search(r"codes=([0-9a-f]*)", line)
                    ok = sh["text"] in (bytes.fromhex(m.group(1)).decode("latin-1") if m else "")
                if ok:
                    found += 1
            if found < sh.get("min", 1) or found > sh.get("max", 10**9):
                return (f"art[{bi}].shapes[{si}]: {found} matching `{sh['kind']}` records for {sh}; the bracket holds "
                        + ", ".join(r[0] for r in recs)[:300])
    return None
