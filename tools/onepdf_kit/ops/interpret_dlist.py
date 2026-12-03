"""Reading and comparing the display-list text format (docs/suite-interpret.md, docs/tolerance.md).

Both texts are reduced to a list of items: every record except `gs`, with the graphics state in force for it. The state
is the last `gs` line seen, restored when a bracket that holds its own content (pattern definition, soft mask, group,
Type 3 glyph, annotation) closes, so a writer may repeat a `gs` line or leave it out where it has not changed.
"""

from __future__ import annotations

import re

NUM = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])")
STATEFUL = {"fill", "stroke", "fillstroke", "clip", "text", "text-clip", "image", "shading", "begin-group", "begin-glyph"}
OPEN = {"pattern-def": "end-pattern-def", "begin-softmask": "end-softmask", "begin-group": "end-group",
        "begin-glyph": "end-glyph", "begin-annot": "end-annot"}
CLOSERS = set(OPEN.values())
HASH_KEYS = ("codes=", "fnv=", "trtable=")
ABS_TOL = 3e-4
REL_TOL = 1e-6


def parse(text: str):
    """(header, items); an item is (kind, line without indentation, state line or '')."""
    lines = text.split("\n")
    header = lines[0] if lines else ""
    items = []
    gs = ""
    saved: list[str] = []
    for raw in lines[1:]:
        line = raw.strip()
        if not line:
            continue
        kind = line.split(" ", 1)[0]
        if kind == "gs":
            gs = line
            continue
        if kind in CLOSERS:
            if saved:
                gs = saved.pop()
            items.append((kind, line, ""))
            continue
        if kind == "pattern-def" and line.split(" ")[3:4] == ["tiling"] or kind in ("begin-softmask", "begin-glyph", "begin-annot"):
            items.append((kind, line, gs if kind in STATEFUL else ""))
            saved.append(gs)
            continue
        if kind == "pattern-def":
            items.append((kind, line, ""))
            saved.append(gs)
            continue
        if kind == "begin-group":
            items.append((kind, line, gs))
            saved.append(gs)
            continue
        items.append((kind, line, gs if kind in STATEFUL else ""))
    return header, items


def masked(line: str, mask: set) -> str:
    # The format text puts `tk=0` after `op=`; the C# library writes it before. Both are accepted.
    line = re.sub(r" (tk=0)( op=\d\d\d)", r"\2 \1", line)
    if "glyph_ids" in mask and line.startswith("text "):
        line = re.sub(r":g\d+", "", line)
    if "font_name" in mask and line.startswith(("text ", "begin-glyph ")):
        line = re.sub(r"\bfont=\S*", "font=#", line)
    if "colors" in mask:
        line = re.sub(r"\b(fill|stroke)=[A-Za-z0-9:]+\([^)]*\)", r"\1=#", line)
    if "unicode" in mask and line.startswith("text "):
        line = re.sub(r":u[0-9a-f]+", "", line)
    if "mesh_cap" in mask and line.startswith("shading ") and line.endswith(" truncated"):
        line = re.sub(r" vertices=\d+", "", line)
    if "mesh_div" in mask and line.startswith("shading ") and " patches=" in line:
        line = re.sub(r" (vertices|triangles|div)=\d+", "", line)
    if "mesh_hash" in mask and line.startswith("shading "):
        line = re.sub(r" fnv=[0-9a-f]+", "", line)
    return line


def same(a: str, b: str) -> str | None:
    """None when the two lines are equal up to the numeric tolerance, else a short reason."""
    if a == b:
        return None
    # Hash-valued fields are compared exactly; everything else field by field with numbers read as numbers.
    ta, tb = a.split(" "), b.split(" ")
    if len(ta) != len(tb):
        return "different number of fields"
    for x, y in zip(ta, tb):
        if x == y:
            continue
        if x.startswith(HASH_KEYS):
            return f"{x[:40]} != {y[:40]}"
        px, py = NUM.split(x), NUM.split(y)
        nx, ny = NUM.findall(x), NUM.findall(y)
        if px != py or len(nx) != len(ny):
            return f"{x[:60]} != {y[:60]}"
        for u, v in zip(nx, ny):
            fu, fv = float(u), float(v)
            if abs(fu - fv) > ABS_TOL + REL_TOL * max(abs(fu), abs(fv)):
                return f"{x[:60]} != {y[:60]}"
    return None


def drop_generated(exp, act):
    """An expected bracket marked `generated=1` stands for art the library builds itself: the bracket's subtype and flags
    are compared, its rectangle and its content are not."""
    flags = [x[1].endswith(" generated=1") for x in exp if x[0] == "begin-annot"]

    def collapse(items, marks):
        out, k, skip = [], 0, False
        for it in items:
            if skip:
                if it[0] == "end-annot":
                    skip = False
                continue
            if it[0] == "begin-annot":
                gen = k < len(marks) and marks[k]
                k += 1
                if gen:
                    p = it[1].split(" ")
                    out.append(("annot-generated", f"annot {p[1]} {[x for x in p if x.startswith('flags=')][0]}", ""))
                    skip = True
                    continue
            out.append(it)
        return out
    return collapse(exp, flags), collapse(act, flags)


def compare(expected: str, actual: str, mask: set) -> str | None:
    he, ie = parse(expected)
    ha, ia = parse(actual)
    if any(x[0] == "begin-annot" and x[1].endswith(" generated=1") for x in ie):
        ie, ia = drop_generated(ie, ia)
    if ha != he:
        return f"header: expected {he!r}, got {ha[:60]!r}"
    n = 0
    for k, (e, a) in enumerate(zip(ie, ia)):
        n = k
        if e[0] != a[0]:
            return f"record {k + 1}: expected `{e[1][:100]}`, got `{a[1][:100]}`"
        why = same(masked(e[1], mask), masked(a[1], mask))
        if why is None and masked(e[2], mask) != masked(a[2], mask):
            why = same(masked(e[2], mask), masked(a[2], mask))
            if why:
                why = "graphics state " + why
                return f"record {k + 1} (`{e[1][:50]}`): {why}\n  expected {e[2]}\n  got      {a[2]}"
        if why:
            return f"record {k + 1}: {why}\n  expected {e[1][:300]}\n  got      {a[1][:300]}"
    if len(ie) != len(ia):
        k = min(len(ie), len(ia))
        extra = ia[k] if len(ia) > k else None
        miss = ie[k] if len(ie) > k else None
        return f"{len(ia)} records, expected {len(ie)}: " + (f"extra `{extra[1][:100]}`" if extra else f"missing `{miss[1][:100]}`")
    return None
