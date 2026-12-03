"""The optional answers of `interpret` beyond the display-list text (docs/suite-interpret.md, Optional answers).

- `registry_results`: what each `registry_ops` step answered, compared entry by entry on the keys the case states.
- `decoder_calls`: what the test decoders were asked (filter, encoded data and globals, declared size, colour transform).
- `meshes`: the decoded mesh of every `sh` (types 4 to 7), compared as resolved triangles and patches, not by index.
- `art`: invariants of a generated annotation appearance read from the display list (counts, colours, device-space bounds).
"""

from __future__ import annotations

import math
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
            if e.get("within_cap") and not (g.get("truncated") or g.get("triangle_count", 0) <= 1 << 20):
                return f"meshes[{k}]: {g.get('triangle_count')} triangles exceed the 2^20 cap without truncation"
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
    for bad in ex.get("text_absent", []):
        if bad in resp.get("text", ""):
            return f"the display list holds `{bad}`, the value of a computation that goes past a limit"
    if "art" in ex:
        why = judge_art(ex["art"], resp.get("text", ""))
        if why:
            return why
    return None


# ---------------------------------------------------------------- generated annotation art


def _records(text: str):
    """One entry per annotation bracket: (its begin line, the records inside as (kind, line, gs line))."""
    _, items = dl.parse(text)
    out, inside = [], False
    for it in items:
        if it[0] == "begin-annot":
            inside = True
            out.append((it[1], []))
        elif it[0] == "end-annot":
            inside = False
        elif inside:
            out[-1][1].append(it)
    return out


PAINT = ("fill", "stroke", "fillstroke")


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


def _ctm(state):
    m = re.search(r"ctm=\[([^\]]*)\]", state)
    return [float(x) for x in m.group(1).split()]


def _to_device(pts, state):
    a, b, c, d, e, f = _ctm(state)
    return [(x * a + y * c + e, x * b + y * d + f) for x, y in pts]


def _box(dev):
    return [min(p[0] for p in dev), min(p[1] for p in dev), max(p[0] for p in dev), max(p[1] for p in dev)]


def _color(state, which):
    m = re.search(rf"{which}=(\w+\([^)]*\)|\S+)", state)
    return m.group(1) if m else None


def _same_field(want, got: str) -> bool:
    if isinstance(want, list):
        return any(_same_field(w, got) for w in want)
    want = str(want)
    if want == got:
        return True
    a = re.findall(r"-?\d+(?:\.\d+)?", want)
    b = re.findall(r"-?\d+(?:\.\d+)?", got)
    if len(a) != len(b) or re.sub(r"-?\d+(?:\.\d+)?", "#", want) != re.sub(r"-?\d+(?:\.\d+)?", "#", got):
        return False
    return all(abs(float(x) - float(y)) <= 0.002 for x, y in zip(a, b))


def _text_geom(line, state):
    """(device x of the start, device x of the end, size, angle in degrees counterclockwise on the page) of a `text` record."""
    tm = [float(x) for x in re.search(r"tm=\[([^\]]*)\]", line).group(1).split()]
    adv = [float(x) for x in re.search(r"adv=(\S+) (\S+)", line).groups()]
    size = float(re.search(r"size=(\S+)", line).group(1))
    a, b, c, d, e, f = _ctm(state)
    sx = tm[4] * a + tm[5] * c + e
    sy = tm[4] * b + tm[5] * d + f
    dx, dy = tm[0] * a + tm[1] * c, tm[0] * b + tm[1] * d
    ex = sx + (adv[0] * a + adv[1] * c) * 1.0
    ey = sy + (adv[0] * b + adv[1] * d) * 1.0
    ang = math.degrees(math.atan2(-dy, dx))
    return sx, sy, ex, ey, size, ang


def _shape_ok(sh, kind, line, state, bracket_rect):
    ok = True
    for key in ("fill", "stroke"):
        if key in sh:
            got = _color(state, key)
            ok = ok and got is not None and _same_field(sh[key], got)
    for key in ("lw", "bm", "fa", "sa", "cap", "join", "phase"):
        if key in sh:
            got = _color(state, key)
            ok = ok and got is not None and _same_field(sh[key], got)
    if "dash" in sh:
        m = re.search(r"dash=\[([^\]]*)\]", state)
        ok = ok and m is not None and _same_field(sh["dash"], m.group(1))
    tol = sh.get("tol", 0.02)
    if kind in PAINT or kind == "clip":
        dev = _to_device(_verts(line), state)
        if "closed" in sh:
            ok = ok and (line.rstrip().endswith(" Z") == sh["closed"])
        if ok and "box" in sh:
            ok = bool(dev) and all(abs(x - y) <= tol for x, y in zip(_box(dev), sh["box"]))
        if ok and "within" in sh:
            w, bx = sh["within"], (_box(dev) if dev else None)
            ok = bx is not None and bx[0] >= w[0] - tol and bx[1] >= w[1] - tol and bx[2] <= w[2] + tol and bx[3] <= w[3] + tol
        if ok and "height" in sh:
            ok = bool(dev) and abs((_box(dev)[3] - _box(dev)[1]) - sh["height"]) <= sh.get("size_tol", 0.5)
        if ok and "points" in sh:
            ok = all(any(abs(px - x) <= tol and abs(py - y) <= tol for x, y in dev) for px, py in sh["points"])
        if ok and "near" in sh:
            nx, ny, r = sh["near"]
            ok = any(math.hypot(x - nx, y - ny) <= r for x, y in dev)
        if ok and "vertical_at" in sh:
            segs = [a[0] for a, b in zip(dev, dev[1:]) if abs(a[0] - b[0]) <= 0.01 and abs(a[1] - b[1]) > 0.01]
            ok = all(any(abs(x - w) <= tol for x in segs) for w in sh["vertical_at"])
        if ok and "evenodd" in sh:
            ok = (line.split(" ")[1] == "evenodd") == sh["evenodd"]
    elif kind != "text":
        ok = ok and not any(k in sh for k in ("box", "within", "points", "near", "vertical_at"))
    if kind == "text":
        m = re.search(r"codes=([0-9a-f]*)", line)
        shown = bytes.fromhex(m.group(1)).decode("latin-1") if m else ""
        if "text" in sh:
            ok = ok and sh["text"] in shown
        sx, sy, ex, ey, size, ang = _text_geom(line, state)
        if "size" in sh:
            ok = ok and abs(size - sh["size"]) <= sh.get("size_tol", 0.01)
        if "angle" in sh:
            ok = ok and abs(((ang - sh["angle"] + 180) % 360) - 180) <= 1.0
        if "x_within" in sh:
            ok = ok and min(sx, ex) >= sh["x_within"][0] - 0.5 and max(sx, ex) <= sh["x_within"][1] + 0.5
        if "align" in sh:
            lo, hi = sh["align"]["span"]
            q, t = sh["align"]["q"], sh["align"].get("tol", 4)
            ok = ok and ((abs(min(sx, ex) - lo) <= t) if q == 0 else (abs((sx + ex) / 2 - (lo + hi) / 2) <= min(t, 1.5)) if q == 1 else (abs(max(sx, ex) - hi) <= t))
        if "within" in sh:
            w = sh["within"]
            ok = ok and min(sx, ex) >= w[0] - 0.5 and max(sx, ex) <= w[2] + 0.5 and w[1] - 4 <= sy <= w[3] + 4
    return ok


def judge_art(art, text):
    """`art` has one entry per annotation bracket, in order. Entry keys: `kind` (the subtype), `count` ({record kind: n}, `*` for every record,
    `paint` for fill, stroke and fillstroke), `rect` (the bracket's rectangle, exact), `rect_contains`, `all_within` (every painted record lies
    inside a device box), and `shapes`. A shape is satisfied by records of its `kind` (`paint` is any painting record) whose state and
    geometry agree with every key it names: `fill`, `stroke` (a string or a list of alternatives), `lw`, `bm`, `fa`, `sa`, `cap`, `join`,
    `dash`; for paths `box`, `within`, `height`, `points`, `near` [x, y, r], `vertical_at`, `closed`, `evenodd`; for text `text`, `size`,
    `angle`, `x_within`, `align` {q, span, tol}, `within`. `min`/`max` bound the number of matching records (default at least one).
    Device space: y grows downward."""
    brackets = _records(text)
    if len(brackets) != len(art):
        return f"art: {len(brackets)} annotation brackets, expected {len(art)}"
    for bi, (spec, (begin, recs)) in enumerate(zip(art, brackets)):
        if "subtype" in spec and not begin.startswith(f"begin-annot /{spec['subtype']} "):
            return f"art[{bi}]: bracket `{begin[:60]}`, expected subtype {spec['subtype']}"
        rm = re.search(r"rect=(\S+) (\S+) (\S+) (\S+)", begin)
        rect = [float(x) for x in rm.groups()] if rm else None
        if "rect" in spec and (rect is None or any(abs(x - y) > 0.01 for x, y in zip(rect, spec["rect"]))):
            return f"art[{bi}]: rect {rect}, expected {spec['rect']}"
        if "rect_contains" in spec and (rect is None or not (rect[0] <= spec["rect_contains"][0] + 0.01 and rect[1] <= spec["rect_contains"][1] + 0.01
                                                             and rect[2] >= spec["rect_contains"][2] - 0.01 and rect[3] >= spec["rect_contains"][3] - 0.01)):
            return f"art[{bi}]: rect {rect} does not contain {spec['rect_contains']}"
        for kind, n in spec.get("count", {}).items():
            have = sum(1 for r in recs if r[0] not in ("clip", "pop-clip", "begin-mc", "end-mc")) if kind == "*" else sum(1 for r in recs if (r[0] in PAINT if kind == "paint" else r[0] == kind))
            if have != n:
                return f"art[{bi}]: {have} `{kind}` records, expected {n}"
        if "all_within" in spec:
            w = spec["all_within"]
            for kind, line, state in recs:
                if kind in PAINT:
                    b = _box(_to_device(_verts(line), state))
                    if b[0] < w[0] - 0.02 or b[1] < w[1] - 0.02 or b[2] > w[2] + 0.02 or b[3] > w[3] + 0.02:
                        return f"art[{bi}]: a `{kind}` record at {[round(v, 2) for v in b]} lies outside {w}"
        for si, sh in enumerate(spec.get("shapes", [])):
            found = 0
            for kind, line, state in recs:
                want = sh["kind"]
                if (kind in PAINT) if want == "paint" else (kind == want):
                    if _shape_ok(sh, kind, line, state, rect):
                        found += 1
            if found < sh.get("min", 0 if "max" in sh else 1) or found > sh.get("max", 10**9):
                return (f"art[{bi}].shapes[{si}]: {found} matching `{sh['kind']}` records for {sh}; the bracket holds "
                        + ", ".join(r[0] for r in recs)[:300])
    return None
