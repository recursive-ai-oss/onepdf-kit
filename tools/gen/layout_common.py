"""Shared helpers of the `layout` case generators (docs/suite-layout.md).

Every expectation is built from the test fonts' metrics (1000 units per em, ascent 800, descent 200, no line gap, one
advance per face) and from the box arithmetic the library's public documentation states; no library output is used.
"""

from __future__ import annotations

from .casegen import Spec

FONT_FILES = {
    "mono": "suites/layout/fonts/kit-mono-regular.ttf",
    "mono_b": "suites/layout/fonts/kit-mono-bold.ttf",
    "mono_i": "suites/layout/fonts/kit-mono-italic.ttf",
    "mono_bi": "suites/layout/fonts/kit-mono-bolditalic.ttf",
    "serif": "suites/layout/fonts/kit-serif.ttf",
    "sym": "suites/layout/fonts/kit-sym.ttf",
    "w300": "suites/layout/fonts/kit-weights-300.ttf",
    "w500": "suites/layout/fonts/kit-weights-500.ttf",
    "w900": "suites/layout/fonts/kit-weights-900.ttf",
    "mark": "suites/layout/fonts/kit-hb-mark.ttf",
    "locl": "suites/layout/fonts/kit-locl.ttf",
    "arabic": "suites/layout/fonts/noto/NotoSansArabic-Subset-Regular.ttf",
    "deva": "suites/layout/fonts/noto/NotoSansDevanagari-Subset-Regular.ttf",
    "bengali": "suites/layout/fonts/noto/NotoSansBengali-Subset-Regular.ttf",
    "tamil": "suites/layout/fonts/noto/NotoSansTamil-Subset-Regular.ttf",
    "hebrew": "suites/layout/fonts/noto/NotoSansHebrew-Subset-Regular.ttf",
    "thai": "suites/layout/fonts/noto/NotoSansThai-Subset-Regular.ttf",
    "cjk": "suites/layout/fonts/noto/NotoSansCJK-Subset.otf",
    "ttc": "suites/layout/fonts/kit-collection.ttc",
    "color": "suites/layout/fonts/kit-color.ttf",
    "red": "suites/layout/fonts/red-8x8.png",
    "blue": "suites/layout/fonts/blue-16x8.png",
}
MONO = {"regular": 0.6, "bold": 0.7, "italic": 0.5, "bolditalic": 0.8}   # advance in em
ASC, DESC = 0.8, 0.2

PROV = {"generator": "tools/gen/layout_*.py: the document and every expected position are written by the generator",
        "witness": "construction: the test fonts' metrics (tools/record/layout_fonts.py) and the documented box arithmetic; "
                   "the kit's reader is cross-checked against pdftotext -bbox and pdfium (tests/test_layout_pdf.py)"}

DOCS = "docs/layout.md of the library's public documentation"


def std_fonts(extra=()):
    add = [{"input": "mono", "family": "Kit Mono", "weight": 400, "italic": False},
           {"input": "mono_b", "family": "Kit Mono", "weight": 700, "italic": False},
           {"input": "mono_i", "family": "Kit Mono", "weight": 400, "italic": True},
           {"input": "mono_bi", "family": "Kit Mono", "weight": 700, "italic": True}]
    add += list(extra)
    return {"add": add, "default_family": "Kit Mono"}


def doc(pages, fonts=None, **kw):
    d = {"fonts": std_fonts() if fonts is None else fonts}
    d.update(kw)
    d["pages"] = pages
    return d


def page(content=None, w=200, h=200, margin=0, **kw):
    p = {"size": [w, h]}
    if margin is not None:
        p["margin"] = margin
    if content is not None:
        p["content"] = content
    p.update(kw)
    return p


def T(text, size=10, lh=1.0, *fmt, **kw):
    """A text node. `fmt` are extra [name, args...] calls on the text; `kw` become decorators of the node."""
    f = [["font_size", size], ["line_height", lh]] + [list(x) if isinstance(x, (list, tuple)) else [x] for x in fmt]
    return N(text={"content": text, "format": f}, **kw)


def spans(parts, size=10, lh=1.0, *fmt, **kw):
    """Rich text: parts are strings or (text, [format...]) or ("line", text, [format...])."""
    sp = []
    for p in parts:
        if isinstance(p, str):
            sp.append({"span": p})
        elif p[0] == "line":
            sp.append({"line": p[1], **({"format": [list(x) if isinstance(x, (list, tuple)) else [x] for x in p[2]]} if len(p) > 2 else {})})
        else:
            sp.append({"span": p[0], **({"format": [list(x) if isinstance(x, (list, tuple)) else [x] for x in p[1]]} if len(p) > 1 else {})})
    f = [["font_size", size], ["line_height", lh]] + [list(x) if isinstance(x, (list, tuple)) else [x] for x in fmt]
    return N(text={"spans": sp, "format": f}, **kw)


def N(*decorate, **fill):
    """A node: decorators (outside in) and one element kind. `decorate=` may be passed as a list as well."""
    dec = fill.pop("decorate", None)
    node = {}
    d = list(decorate) + list(dec or [])
    if d:
        node["decorate"] = [list(x) if isinstance(x, (list, tuple)) else [x] for x in d]
    node.update(fill)
    return node


def COL(*items, spacing=None, align=None, **kw):
    c = {"items": list(items)}
    if spacing is not None:
        c["spacing"] = spacing
    if align:
        c["item_alignment"] = align
    return N(column=c, **kw)


def ROW(*items, spacing=None, align=None, **kw):
    r = {"items": list(items)}
    if spacing is not None:
        r["spacing"] = spacing
    if align:
        r["align"] = align
    return N(row=r, **kw)


def item(node, width=None):
    """A row item: width is a number (constant), ("rel", w), or None (automatic)."""
    node = dict(node)
    if width is not None:
        node["width_item"] = {"relative": width[1]} if isinstance(width, tuple) else {"constant": width}
    return node


def tw(text, size=10, adv=0.6):
    return len(text) * adv * size


def line_top_baseline(top, size=10):
    return top + ASC * size


# -- checks ---------------------------------------------------------------------------------------------------------


def fill(bbox, color, **kw):
    return {"fill": {"bbox": list(bbox), "color": color, **kw}}


def text(t, x0, baseline, line=False, **kw):
    """A text check: a run of that text starting at x0 on that baseline; `line=True` matches a whole line instead
    (runs of equal baseline joined)."""
    if not line:
        kw.setdefault("run", True)
    return {"text": {"text": t, "x0": x0, "baseline": baseline, **kw}}


def ink(color, *rects, page=0):
    return {"ink": {"color": color, "rects": [list(r) for r in rects], "page": page}}


def once(*tokens):
    return {"once": {"tokens": list(tokens)}}


def order(*tokens):
    return {"order": {"tokens": list(tokens)}}


# -- specs ----------------------------------------------------------------------------------------------------------


def case(path, rows, refs, document, checks, pages=None, fonts=("mono", "mono_b", "mono_i", "mono_bi"), status="ok", extra_expect=None,
         inputs=None, provenance=None, extra_inputs=()):
    rows = [rows] if isinstance(rows, str) else rows
    expect = {"status": status}
    if status == "ok":
        expect["checks"] = checks
        if pages is not None:
            expect["pages"] = pages
    if extra_expect:
        expect.update(extra_expect)
    inputs = [f["input"] for f in document.get("fonts", {}).get("add", [])] + list(extra_inputs) + [i for i in (inputs or ()) if i in ("red", "blue")]
    files = {k: {"path": FONT_FILES[k]} for k in inputs}
    return Spec(id=f"own:layout/{path}", suite="layout", refs=list(refs), expect=expect, args={"document": document}, op="layout",
                tags=[f"feature:{r}" for r in rows], provenance=provenance or PROV, operation_extra={"inputs": files})


def para(path, rows, refs, args, expect, inputs=("mono", "mono_b", "mono_i", "mono_bi"), provenance=None):
    rows = [rows] if isinstance(rows, str) else rows
    inputs = [f["input"] for f in args.get("fonts", {}).get("add", [])]
    files = {k: {"path": FONT_FILES[k]} for k in inputs}
    return Spec(id=f"own:layout/{path}", suite="layout", refs=list(refs), expect=expect, args=args, op="layout_paragraph",
                tags=[f"feature:{r}" for r in rows], provenance=provenance or PROV, operation_extra={"inputs": files})


def pa(path, rows, refs, spans_, width, expect, paragraph=None, fonts=None, inputs=("mono", "mono_b", "mono_i", "mono_bi"), registry=None, repeat=None, **extra):
    """A paragraph-engine case: styled spans [(text, style-dict)] laid out at a width."""
    args = {"fonts": fonts or std_fonts(), "empty_registry": True, "width": width,
            "spans": [{"text": t, **({"style": st} if st else {})} for t, st in spans_]}
    if paragraph:
        args["paragraph"] = paragraph
    if repeat:
        args["spans"][0]["repeat"] = repeat
    args.update(extra)
    return para(path, rows, refs, args, expect, inputs=inputs)
