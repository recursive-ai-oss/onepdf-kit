"""Cases of the `layout` suite: columns, rows, layers, spacers, page-break rules, lists, multi-column flow, canvases
and the pagination core (feature rows `layoutflow.*`)."""

from __future__ import annotations

import math
import random

from .layout_common import *  # noqa: F401,F403
from .layout_common import COL, N, ROW, T, case, doc, fill, ink, item, once, order, page, std_fonts, text
from .layout_box import GREY, RED, GREEN, BLUE

DREF = "onepdf-csharp docs/layout.md"
PAG = [f"{DREF}, Pagination core: items go in order; spacing is never added at a page top; a break ends the page"]
RTLREF = [f"{DREF}, Tagging and direction: rows run right to left"]


def FB(w, h, color=GREY, *dec):
    """A box of a given size and colour: an empty text under a fixed size."""
    return T("", 10, decorate=[("width", w), ("height", h), ("background", color)] + list(dec))


def BR():
    return N(page_break={})


def pg(content, w=200, h=200, **kw):
    return doc([page(content, w, h, 0)], **kw)


def cases():
    return (column_cases() + row_cases() + layer_cases() + spacer_break_cases() + keep_cases() + list_cases()
            + multicolumn_cases() + canvas_cases() + paginate_cases())


# -- column -----------------------------------------------------------------------------------------------------------

def column_cases():
    out = []
    r = [f"{DREF}, Rows, columns, layers, lists, images: Column with Spacing, ItemAlignment and Item"]
    out.append(case("flow/column/spacing", "layoutflow.column", r, pg(COL(T("A1"), T("B2"), T("C3"), spacing=5)),
                    [text("A1", 0, 8), text("B2", 0, 23), text("C3", 0, 38)], pages=1))
    out.append(case("flow/column/no-spacing", "layoutflow.column", r, pg(COL(T("A1"), T("B2"), T("C3"))),
                    [text("A1", 0, 8), text("B2", 0, 18), text("C3", 0, 28)], pages=1))
    for al, x in (("left", 0), ("center", 80), ("right", 160), ("start", 0), ("end", 160)):
        out.append(case(f"flow/column/item-alignment-{al}", "layoutflow.column", r, pg(COL(FB(40, 10), FB(40, 10, BLUE), align=al, spacing=2)),
                        [fill((x, 0, x + 40, 10), GREY), fill((x, 12, x + 40, 22), BLUE)], pages=1))
    for al, x in (("start", 160), ("end", 0), ("left", 0), ("right", 160)):
        out.append(case(f"flow/column/item-alignment-{al}-rtl", "layoutflow.column", r + RTLREF, pg(COL(FB(40, 10), align=al), direction="rtl"),
                        [fill((x, 0, x + 40, 10), GREY)], pages=1))
    out.append(case("flow/column/splits-across-pages", "layoutflow.column", r + PAG,
                    pg(COL(*[T(f"I{i}") for i in range(1, 5)], spacing=5), h=40),
                    [text("I1", 0, 8, page=0), text("I2", 0, 23, page=0), text("I3", 0, 38, page=0), text("I4", 0, 8, page=1)], pages=2))
    out.append(case("flow/column/paragraph-splits-with-widows-and-orphans", "layoutflow.column", r + PAG,
                    pg(COL(T("aa bb cc dd ee ff", 10, decorate=[("width", 12)])), h=50),
                    [text(w, 0, 8 + 10 * i, page=0) for i, w in enumerate(("aa", "bb", "cc", "dd"))] + [text("ee", 0, 8, page=1), text("ff", 0, 18, page=1)], pages=2))
    out.append(case("flow/column/nested-columns", "layoutflow.column", r, pg(COL(COL(T("A1"), T("A2"), spacing=1), COL(T("B1")), spacing=6)),
                    [text("A1", 0, 8), text("A2", 0, 19), text("B1", 0, 8 + 21 + 6)], pages=1))
    return out


# -- row --------------------------------------------------------------------------------------------------------------

def row_cases():
    out = []
    r = [f"{DREF}, Rows, columns, layers, lists, images: Row with Spacing, vertical alignment, ConstantItem, RelativeItem and AutoItem"]
    FH = lambda c: T("", 10, decorate=[("height", 10), ("background", c)])  # noqa: E731
    sizes = ROW(item(FH("#ffcccc"), 50), item(T("", 10, decorate=[("height", 10), ("background", "#ccffcc")]), ("rel", 1)),
                item(T("", 10, decorate=[("height", 10), ("background", "#ccccff")]), ("rel", 2)), item(T("XY", 10, decorate=[("background", "#ffffcc")]), None), spacing=5)
    out.append(case("flow/row/constant-relative-auto-and-spacing", "layoutflow.row", r, pg(sizes),
                    [fill((0, 0, 50, 10), "#ffcccc"), fill((55, 0, 96, 10), "#ccffcc"), fill((101, 0, 183, 10), "#ccccff"), fill((188, 0, 200, 10), "#ffffcc")], pages=1))
    out.append(case("flow/row/relative-weights-share-the-rest", "layoutflow.row", r,
                    pg(ROW(item(T("", 10, decorate=[("height", 10), ("background", "#ccffcc")]), ("rel", 1)), item(T("", 10, decorate=[("height", 10), ("background", "#ccccff")]), ("rel", 3)))),
                    [fill((0, 0, 50, 10), "#ccffcc"), fill((50, 0, 200, 10), "#ccccff")], pages=1))
    out.append(case("flow/row/auto-items-take-their-content", "layoutflow.row", r,
                    pg(ROW(item(T("ABC", 10, decorate=[("background", "#ccffcc")]), None), item(T("D", 10, decorate=[("background", "#ccccff")]), None), spacing=3)),
                    [fill((0, 0, 18, 10), "#ccffcc"), fill((21, 0, 27, 10), "#ccccff")], pages=1))
    for al, ys in (("top", (0, 0)), ("middle", (10, 0)), ("bottom", (20, 0))):
        out.append(case(f"flow/row/vertical-alignment-{al}", "layoutflow.row", r,
                        pg(ROW(item(FB(40, 10, "#ccffcc"), 50), item(FB(40, 30, "#ccccff"), 50), align=al)),
                        [fill((0, ys[0], 40, ys[0] + 10), "#ccffcc"), fill((50, 0, 90, 30), "#ccccff")], pages=1))
    out.append(case("flow/row/rtl-mirrors", "layoutflow.row", r + RTLREF,
                    pg(ROW(item(FH("#ccffcc"), 40), item(FH("#ccccff"), 40), spacing=10), direction="rtl"),
                    [fill((160, 0, 200, 10), "#ccffcc"), fill((110, 0, 150, 10), "#ccccff")], pages=1))
    out.append(case("flow/row/item-text-wraps-in-its-width", "layoutflow.row", r,
                    pg(ROW(item(T("AB CD EF"), 24), item(T("XY"), 30))),
                    [text("AB", 0, 8, run=True), text("CD", 0, 18, run=True), text("EF", 0, 28, run=True), text("XY", 24, 8)], pages=1))
    out.append(case("flow/row/height-is-the-tallest-item", "layoutflow.row", r, pg(COL(ROW(item(T("AB"), 30), item(T("CD EF GH"), 18)), T("ZZ"))),
                    [text("ZZ", 0, 38)], pages=1))
    return out


# -- layers -----------------------------------------------------------------------------------------------------------

def layer_cases():
    out = []
    r = [f"{DREF}, Rows, columns, layers, lists, images: Layers, PrimaryLayer sets the size, the others are laid out at its size"]
    bg = lambda c="#ccffcc": T("", 10, decorate=[("background", c), ("expand_height",)])  # noqa: E731
    prim = lambda: COL(T("A1"), T("B2"))  # noqa: E731
    out.append(case("flow/layers/primary-sets-the-size", "layoutflow.layers", r,
                    pg(N(layers={"items": [dict(bg(), **{}), dict(prim(), primary=True)]})),
                    [fill((0, 0, 200, 20), "#ccffcc"), text("A1", 0, 8), text("B2", 0, 18)], pages=1))
    out.append(case("flow/layers/back-to-front", "layoutflow.layers", r,
                    pg(N(layers={"items": [dict(bg(), **{}), dict(prim(), primary=True), dict(T("TOP", 10, decorate=[("align_right",)]))]})),
                    [{"sequence": {"items": [{"op": "fill", "color": "#ccffcc"}, {"op": "text", "text": "A1"}, {"op": "text", "text": "TOP"}]}}], pages=1))
    out.append(case("flow/layers/primary-not-first", "layoutflow.layers", r,
                    pg(N(layers={"items": [dict(T("W1", 10, decorate=[("align_right",)])), dict(prim(), primary=True)]})),
                    [text("W1", 188, 8), text("B2", 0, 18)], pages=1, extra_expect={"overlap_ok": True}))
    out.append(case("flow/layers/overflow-of-other-layers-is-cut-with-a-note", "layoutflow.layers", r,
                    pg(N(layers={"items": [dict(COL(*[T(f"W{i}") for i in range(1, 7)])), dict(prim(), primary=True)]})),
                    [text("W1", 0, 8), text("W2", 0, 18), {"absent": {"tokens": ["W3"]}}, {"diagnostic": {"contains": ""}}], pages=1, extra_expect={"overlap_ok": True}))
    out.append(case("flow/layers/primary-splits-and-layers-repeat", "layoutflow.layers", r + PAG,
                    pg(N(layers={"items": [dict(bg()), dict(COL(*[T(f"L{i}") for i in range(1, 7)]), primary=True)]}), h=40),
                    [fill((0, 0, 200, 40), "#ccffcc", page=0), fill((0, 0, 200, 20), "#ccffcc", page=1), text("L5", 0, 8, page=1)], pages=2))
    out.append(case("flow/layers/watermark-style-layer-above", "layoutflow.layers", r,
                    pg(N(layers={"items": [dict(prim(), primary=True), dict(T("DRAFT", 20, decorate=[("align_center",), ("align_middle",)]))]})),
                    [{"text": {"text": "DRAFT", "size": 20, "run": True}}, text("A1", 0, 8)], pages=1, extra_expect={"overlap_ok": True}))
    return out


# -- spacer, page break -----------------------------------------------------------------------------------------------

def spacer_break_cases():
    out = []
    r = [f"{DREF}, Rows, columns, layers, lists, images: Spacer"]
    out.append(case("flow/spacer/height", "layoutflow.spacer", r, pg(COL(T("A1"), N(spacer={"height": 15}), T("B2"))), [text("A1", 0, 8), text("B2", 0, 33)], pages=1))
    out.append(case("flow/spacer/width-in-a-row", "layoutflow.spacer", r,
                    pg(ROW(item(T("AB"), None), item(N(spacer={"height": 5, "width": 20}), None), item(T("CD"), None))),
                    [text("AB", 0, 8, run=True), text("CD", 32, 8, run=True)], pages=1))
    out.append(case("flow/spacer/with-spacing", "layoutflow.spacer", r, pg(COL(T("A1"), N(spacer={"height": 10}), T("B2"), spacing=3)), [text("B2", 0, 8 + 13 + 13)], pages=1))
    out.append(case("flow/spacer/at-a-page-top-takes-space", "layoutflow.spacer", r + PAG,
                    pg(COL(T("A1"), BR(), N(spacer={"height": 12}), T("B2"))), [text("B2", 0, 20, page=1)], pages=2))
    p = [f"{DREF}, Pagination core: a break ends the page; at the top of a page it is ignored; a break with nothing after it starts a final blank page"]
    out.append(case("flow/pagebreak/ends-the-page", "layoutflow.pagebreak", p, pg(COL(T("A1"), BR(), T("B2"))),
                    [text("A1", 0, 8, page=0), text("B2", 0, 8, page=1), {"page_of": {"tokens": {"A1": 0, "B2": 1}}}], pages=2))
    out.append(case("flow/pagebreak/at-a-page-top-is-ignored", "layoutflow.pagebreak", p, pg(COL(BR(), T("A1"))), [text("A1", 0, 8, page=0)], pages=1))
    out.append(case("flow/pagebreak/two-in-a-row-count-once", "layoutflow.pagebreak", p, pg(COL(T("A1"), BR(), BR(), T("B2"))),
                    [{"page_of": {"tokens": {"A1": 0, "B2": 1}}}], pages=2))
    out.append(case("flow/pagebreak/with-nothing-after-starts-a-blank-page", "layoutflow.pagebreak", p, pg(COL(T("A1"), BR())),
                    [text("A1", 0, 8, page=0), {"page_count_text": {"page": 1, "n": 0}}], pages=2))
    out.append(case("flow/pagebreak/in-a-row-item-column", "layoutflow.pagebreak", p, pg(COL(T("A1"), BR(), T("B2"), BR(), T("C3"))),
                    [{"page_of": {"tokens": {"A1": 0, "B2": 1, "C3": 2}}}], pages=3))
    return out


# -- keep rules -------------------------------------------------------------------------------------------------------

def keep_cases():
    out = []
    k = [f"{DREF}, Pagination core: KeepTogether moves a child that would split to the next page; a child taller than a page splits anyway and a LayoutDiagnostic is recorded"]
    blk = lambda n=3, kt=True: COL(*[T(f"B{i}") for i in range(1, n + 1)], decorate=[("keep_together",)] if kt else [])  # noqa: E731
    out.append(case("flow/keeptogether/moves-the-block-whole", "layoutflow.keeptogether", k, pg(COL(T("A1"), blk()), h=35),
                    [text("A1", 0, 8, page=0), text("B1", 0, 8, page=1), text("B2", 0, 18, page=1), text("B3", 0, 28, page=1)], pages=2))
    out.append(case("flow/keeptogether/without-it-the-block-splits", "layoutflow.keeptogether", k, pg(COL(T("A1"), blk(kt=False)), h=35),
                    [text("B1", 0, 18, page=0), text("B2", 0, 28, page=0), text("B3", 0, 8, page=1)], pages=2))
    out.append(case("flow/keeptogether/fits-stays-in-place", "layoutflow.keeptogether", k, pg(COL(T("A1"), blk()), h=100),
                    [text("B1", 0, 18), text("B3", 0, 38)], pages=1))
    out.append(case("flow/keeptogether/taller-than-a-page-splits-with-a-note", "layoutflow.keeptogether", k, pg(COL(blk(6)), h=35),
                    [once("B1", "B2", "B3", "B4", "B5", "B6"), {"diagnostic": {"contains": ""}}, text("B4", 0, 8, page=1)], pages=2))
    out.append(case("flow/keeptogether/paragraph", "layoutflow.keeptogether", k,
                    pg(COL(T("A1"), T("aa bb cc", 10, decorate=[("width", 12), ("keep_together",)])), h=35),
                    [text("aa", 0, 8, page=1), text("bb", 0, 18, page=1), text("cc", 0, 28, page=1)], pages=2))
    w = [f"{DREF}, Pagination core: an item with keep-with-next is placed only if the chain up to the first item without it fits whole"]
    kw = lambda t: T(t, 10, decorate=[("keep_with_next",)])  # noqa: E731
    out.append(case("flow/keepwithnext/heading-moves-with-its-paragraph", "layoutflow.keepwithnext", w,
                    pg(COL(T("X1"), T("X2"), T("X3"), kw("HD"), T("PP")), h=40),
                    [{"page_of": {"tokens": {"X3": 0, "HD": 1, "PP": 1}}}, text("HD", 0, 8, page=1), text("PP", 0, 18, page=1)], pages=2))
    out.append(case("flow/keepwithnext/without-it-the-heading-is-stranded", "layoutflow.keepwithnext", w,
                    pg(COL(T("X1"), T("X2"), T("X3"), T("HD"), T("PP")), h=40), [{"page_of": {"tokens": {"HD": 0, "PP": 1}}}], pages=2))
    out.append(case("flow/keepwithnext/chain-of-two", "layoutflow.keepwithnext", w,
                    pg(COL(T("X1"), T("X2"), kw("H1"), kw("H2"), T("PP")), h=40),
                    [{"page_of": {"tokens": {"X2": 0, "H1": 1, "H2": 1, "PP": 1}}}], pages=2))
    out.append(case("flow/keepwithnext/at-a-page-top-the-chain-is-placed-as-it-comes", "layoutflow.keepwithnext", w + ["onepdf-csharp docs/layout.md: at the top of a page the rule cannot help"],
                    pg(COL(*[kw(f"K{i}") for i in range(1, 6)], T("LAST")), h=30),
                    [once("K1", "K2", "K3", "K4", "K5", "LAST"), order("K1", "K2", "K3", "K4", "K5", "LAST")]))
    out.append(case("flow/keepwithnext/passes-through-wrappers", "layoutflow.keepwithnext", w + [f"{DREF}, Element tree: a wrapper passes a keep-with-next request on"],
                    pg(COL(T("X1"), T("X2"), T("X3"), T("HD", 10, decorate=[("keep_with_next",), ("padding", 0), ("margin", 0)]), T("PP")), h=40),
                    [{"page_of": {"tokens": {"HD": 1, "PP": 1}}}], pages=2))
    e = [f"{DREF}, Decorators: EnsureSpace starts a new page when less than the stated height remains"]
    out.append(case("flow/ensurespace/enough-room-stays", "layoutflow.ensurespace", e, pg(COL(T("A1"), T("B2", 10, decorate=[("ensure_space", 30)])), h=50),
                    [text("B2", 0, 18, page=0)], pages=1))
    out.append(case("flow/ensurespace/too-little-room-moves-on", "layoutflow.ensurespace", e, pg(COL(T("A1"), T("B2", 10, decorate=[("ensure_space", 45)])), h=50),
                    [text("A1", 0, 8, page=0), text("B2", 0, 8, page=1)], pages=2))
    out.append(case("flow/ensurespace/at-a-page-top-is-satisfied-by-an-empty-page", "layoutflow.ensurespace", e, pg(COL(T("B2", 10, decorate=[("ensure_space", 45)])), h=50),
                    [text("B2", 0, 8, page=0)], pages=1))
    return out


# -- lists ------------------------------------------------------------------------------------------------------------

def LST(items, **opts):
    return N(list={**opts, "items": items})


def LI(t, marker=None, **kw):
    n = T(t, 10, **kw)
    if marker is not None:
        n["marker"] = marker
    return n


def list_cases():
    out = []
    LP = lambda node, **kw: pg(node, default_text_style=[["font_size", 10], ["line_height", 1]], **kw)  # noqa: E731
    r = [f"{DREF}, Lists: markers share one column as wide as the widest marker, contents line up on a hanging indent, markers end at the same place"]
    g = dict(marker_gap=4)
    out.append(case("flow/list/bulleted-default-bullet", "layoutflow.list", r, LP(LST([LI("one"), LI("two")], bulleted=True, **g)),
                    [text("\u2022", 0, 8, x1=6), text("one", 10, 8), text("\u2022", 0, 18), text("two", 10, 18)], pages=1))
    out.append(case("flow/list/bullet-text", "layoutflow.list", r, LP(LST([LI("one")], bulleted=True, bullet="*", **g)), [text("*", 0, 8), text("one", 10, 8)], pages=1))
    for style, labels in (("arabic", ["1.", "2.", "3."]), ("lower_letters", ["a.", "b.", "c."]), ("upper_letters", ["A.", "B.", "C."]),
                          ("lower_roman", ["i.", "ii.", "iii."]), ("upper_roman", ["I.", "II.", "III."])):
        out.append(case(f"flow/list/numbered-{style.replace('_', '-')}", "layoutflow.list", r,
                        LP(LST([LI("x"), LI("y"), LI("z")], numbered=style, marker_gap=2)),
                        [text(lab, 6 * max(map(len, labels)) - 6 * len(lab), 8 + 10 * i, x1=6 * max(map(len, labels))) for i, lab in enumerate(labels)]
                    + [text(t, 6 * max(map(len, labels)) + 2, 8 + 10 * i) for i, t in enumerate("xyz")], pages=1))
    out.append(case("flow/list/roman-numerals-of-4-9-14", "layoutflow.list", r,
                    LP(LST([LI("a"), LI("b"), LI("c")], numbered="lower_roman", start=4, marker_gap=0)), [text("iv.", 0, 8), text("v.", 6, 18), text("vi.", 0, 28), text("a", 18, 8)], pages=1))
    out.append(case("flow/list/start-and-widest-marker-column", "layoutflow.list", r,
                    LP(LST([LI("nine"), LI("ten")], numbered="arabic", start=9, marker_gap=4)),
                    [text("9.", 6, 8, x1=18), text("10.", 0, 18, x1=18), text("nine", 22, 8), text("ten", 22, 18)], pages=1))
    out.append(case("flow/list/suffix", "layoutflow.list", r, LP(LST([LI("x"), LI("y")], numbered="arabic", suffix=")", marker_gap=4)),
                    [text("1)", 0, 8), text("2)", 0, 18), text("x", 16, 8)], pages=1))
    out.append(case("flow/list/empty-suffix", "layoutflow.list", r, LP(LST([LI("x")], numbered="arabic", suffix="", marker_gap=4)), [text("1", 0, 8), text("x", 10, 8)], pages=1))
    out.append(case("flow/list/marker-format", "layoutflow.list", r, LP(LST([LI("x"), LI("y")], numbered="arabic", marker_format={"template": "[{n}]"}, marker_gap=4)),
                    [text("[1]", 0, 8), text("[2]", 0, 18), text("x", 22, 8)], pages=1))
    out.append(case("flow/list/custom-marker-per-item", "layoutflow.list", r, LP(LST([LI("x", "A."), LI("y", "B.")], bulleted=True, marker_gap=4)),
                    [text("A.", 0, 8), text("B.", 0, 18), text("x", 16, 8)], pages=1))
    out.append(case("flow/list/marker-width-and-gap", "layoutflow.list", r, LP(LST([LI("x")], bulleted=True, marker_width=30, marker_gap=8)),
                    [text("\u2022", 24, 8, x1=30), text("x", 38, 8)], pages=1))
    out.append(case("flow/list/marker-size-and-colour", "layoutflow.list", r,
                    LP(LST([LI("x")], numbered="arabic", marker_size=20, marker_color=RED, marker_gap=2)),
                    [text("1.", 0, 16, size=20, color=RED, x1=24), text("x", 26, 8, color="#000000")], pages=1))
    fonts = std_fonts([{"input": "serif", "family": "Kit Serif"}])
    out.append(case("flow/list/marker-font", "layoutflow.list", r, doc([page(LST([LI("x")], numbered="arabic", marker_font="Kit Serif", marker_gap=2), 200, 200, 0)], fonts=fonts,
                        default_text_style=[["font_size", 10], ["line_height", 1]]),
                    [text("1.", 0, 8, x1=10, font_contains="Kit-Serif"), text("x", 12, 8, font_contains="Kit-Mono")], pages=1, fonts=("mono", "mono_b", "mono_i", "mono_bi", "serif")))
    out.append(case("flow/list/spacing", "layoutflow.list", r, LP(LST([LI("x"), LI("y"), LI("z")], bulleted=True, spacing=5, marker_gap=2)),
                    [text("x", 8, 8), text("y", 8, 23), text("z", 8, 38)], pages=1))
    out.append(case("flow/list/nesting-alternates-bullet-and-dash", "layoutflow.list", r,
                    LP(LST([N(column={"items": [T("outer"), LST([LI("inner")], bulleted=True, marker_gap=4)]})], bulleted=True, marker_gap=4)),
                    [text("\u2022", 0, 8), text("outer", 10, 8), text("\u2013", 10, 18), text("inner", 20, 18)], pages=1))
    out.append(case("flow/list/wrapped-item-hangs-and-repeats-no-marker", "layoutflow.list", r,
                    LP(LST([T("aa bb cc", 10, decorate=[("width", 12)])], bulleted=True, marker_gap=4)),
                    [text("\u2022", 0, 8), text("aa", 10, 8), text("bb", 10, 18), text("cc", 10, 28), once("\u2022")], pages=1))
    out.append(case("flow/list/continues-across-pages", "layoutflow.list", r + PAG,
                    LP(LST([LI("i1"), LI("i2"), LI("i3"), LI("i4")], numbered="arabic", marker_gap=4), h=30),
                    [text("3.", 0, 28, page=0), text("4.", 0, 8, page=1), text("i4", 16, 8, page=1)], pages=2))
    out.append(case("flow/list/rtl-markers-hang-on-the-right", "layoutflow.list", r + RTLREF,
                    LP(LST([LI("x"), LI("y")], numbered="arabic", marker_gap=4), direction="rtl"),
                    [{"text": {"contains": "1", "x1": 200, "baseline": 8, "run": True}}, text("x", 178, 8, x1=184)], pages=1))
    return out


# -- multi-column -----------------------------------------------------------------------------------------------------

def multicolumn_cases():
    out = []
    r = [f"{DREF}, Multi-column flow: Count, Gap, Rule, Spacing, Balanced and Sequential fill, ColumnBreak"]
    mc = lambda items, **o: N(multi_column={**o, "items": items})  # noqa: E731
    words = lambda n, p="w": [T(f"{p}{i}") for i in range(1, n + 1)]  # noqa: E731
    # Two columns of 90 wide with a 20 gap: the second starts at x = 110. Pages 40 high: 4 lines per column.
    out.append(case("flow/multicolumn/sequential-fills-down-then-across", "layoutflow.multicolumn", r,
                    pg(mc(words(6), count=2, gap=20, sequential=True), h=40),
                    [text(f"w{i}", 0, 8 + 10 * (i - 1)) for i in range(1, 5)] + [text("w5", 110, 8), text("w6", 110, 18)], pages=1))
    out.append(case("flow/multicolumn/onto-the-next-page", "layoutflow.multicolumn", r + PAG,
                    pg(mc(words(10), count=2, gap=20, sequential=True), h=40),
                    [text("w5", 110, 8, page=0), text("w8", 110, 38, page=0), text("w9", 0, 8, page=1), text("w10", 0, 18, page=1)], pages=2))
    out.append(case("flow/multicolumn/balanced-last-region", "layoutflow.multicolumn", r,
                    pg(mc(words(6), count=2, gap=20, balanced=True), h=100),
                    [text(f"w{i}", 0, 8 + 10 * (i - 1)) for i in range(1, 4)] + [text(f"w{i}", 110, 8 + 10 * (i - 4)) for i in range(4, 7)], pages=1))
    out.append(case("flow/multicolumn/balanced-is-the-default", "layoutflow.multicolumn", r,
                    pg(mc(words(4), count=2, gap=20), h=100), [text("w2", 0, 18), text("w3", 110, 8)], pages=1))
    out.append(case("flow/multicolumn/three-columns-and-gap", "layoutflow.multicolumn", r,
                    pg(mc(words(6), count=3, gap=10, sequential=True), h=20), [text("w1", 0, 8), text("w3", 70, 8), text("w5", 140, 8)], pages=1))
    out.append(case("flow/multicolumn/gap-default-is-12", "layoutflow.multicolumn", r,
                    pg(mc(words(2), count=2, sequential=True), h=10), [text("w2", 106, 8)], pages=1))
    out.append(case("flow/multicolumn/column-break", "layoutflow.multicolumn", r,
                    pg(mc([T("a1"), {"column_break": True}, T("b1"), T("b2")], count=2, gap=20, sequential=True), h=100),
                    [text("a1", 0, 8), text("b1", 110, 8), text("b2", 110, 18)], pages=1))
    out.append(case("flow/multicolumn/break-at-the-top-of-a-column-is-ignored", "layoutflow.multicolumn", r,
                    pg(mc([{"column_break": True}, T("a1"), T("a2")], count=2, gap=20, sequential=True), h=100), [text("a1", 0, 8), text("a2", 0, 18)], pages=1))
    out.append(case("flow/multicolumn/break-after-the-last-column-moves-on", "layoutflow.multicolumn", r,
                    pg(mc([T("a1"), {"column_break": True}, T("b1"), {"column_break": True}, T("c1")], count=2, gap=20, sequential=True), h=100),
                    [text("a1", 0, 8, page=0), text("b1", 110, 8, page=0), text("c1", 0, 8, page=1)], pages=2))
    out.append(case("flow/multicolumn/rule-between-columns", "layoutflow.multicolumn", r,
                    pg(mc(words(6), count=2, gap=20, rule=[2, RED], sequential=True), h=40), [ink(RED, (99, 0, 101, 40))], pages=1))
    out.append(case("flow/multicolumn/no-rule-without-content-in-the-next-column", "layoutflow.multicolumn", r,
                    pg(mc(words(2), count=2, gap=20, rule=[2, RED], sequential=True), h=40), [{"count": {"n": 0, "color": RED}}], pages=1))
    out.append(case("flow/multicolumn/spacing-between-items", "layoutflow.multicolumn", r,
                    pg(mc(words(3), count=2, gap=20, spacing=5, sequential=True), h=100), [text("w1", 0, 8), text("w2", 0, 23), text("w3", 0, 38)], pages=1))
    out.append(case("flow/multicolumn/between-full-width-items", "layoutflow.multicolumn", r,
                    pg(COL(T("TOP"), mc(words(2), count=2, gap=20, sequential=True), T("END")), h=100), [text("TOP", 0, 8), text("w1", 0, 18), text("w2", 0, 28), text("END", 0, 38)], pages=1))
    out.append(case("flow/multicolumn/one-column", "layoutflow.multicolumn", r, pg(mc(words(2), count=1)), [text("w2", 0, 18)], pages=1))
    out.append(case("flow/multicolumn/paragraph-wraps-in-the-column-width", "layoutflow.multicolumn", r,
                    pg(mc([T("aa bb cc dd ee ff gg hh")], count=2, gap=20, sequential=True), w=100, h=100),
                    [once("aa", "hh")], pages=1))
    for n in (0, 33):
        out.append(case(f"flow/multicolumn/count-{n}-is-refused", "layoutflow.multicolumn", [f"{DREF}, Multi-column flow: Count 1 to 32"], pg(mc(words(2), count=n)), [], status="error"))
    out.append(case("flow/multicolumn/thirty-two-columns", "layoutflow.multicolumn", [f"{DREF}, Multi-column flow: Count 1 to 32"],
                    pg(mc(words(32), count=32, gap=0, sequential=True), w=640, h=10), [text("w32", 620, 8)], pages=1))
    return out


# -- canvas -----------------------------------------------------------------------------------------------------------

def canvas_cases():
    out = []
    r = [f"{DREF}, Rows, columns, layers, lists, images: Canvas hands you a clipped drawing surface; the origin of the surface is its bottom left"]
    cv = lambda h, ops, w=None: N(canvas={"height": h, "ops": ops, **({"width": w} if w else {})})  # noqa: E731
    out.append(case("flow/canvas/rectangle-in-the-box", "layoutflow.canvas", r,
                    pg(COL(T("AB"), cv(40, [["set_fill_rgb", 1, 0, 0], ["rectangle", 10, 5, 50, 20], ["fill"]], 100))),
                    [fill((10, 25, 60, 45), "#ff0000", clip=[0, 10, 100, 50])], pages=1))
    out.append(case("flow/canvas/is-clipped-to-its-box", "layoutflow.canvas", r,
                    pg(cv(40, [["set_fill_rgb", 0, 0, 1], ["rectangle", -20, -20, 300, 300], ["fill"]], 100)), [fill((-20, -240, 280, 60), "#0000ff", clip=[0, 0, 100, 40])], pages=1))
    out.append(case("flow/canvas/stroked-line", "layoutflow.canvas", r,
                    pg(cv(40, [["set_stroke_rgb", 0, 0, 1], ["set_line_width", 2], ["move_to", 0, 0], ["line_to", 100, 0], ["stroke"]], 100)),
                    [{"stroke": {"bbox": [0, 40, 100, 40], "stroke_color": "#0000ff", "lw": 2}}], pages=1))
    out.append(case("flow/canvas/default-width-is-the-offered-width", "layoutflow.canvas", r,
                    pg(cv(20, [["set_fill_rgb", 0, 1, 0], ["rectangle", 0, 0, 500, 20], ["fill"]]), w=150), [fill((0, 0, 500, 20), "#00ff00", clip=[0, 0, 150, 20])], pages=1))
    out.append(case("flow/canvas/height-takes-space", "layoutflow.canvas", r, pg(COL(cv(30, [], 50), T("AB"))), [text("AB", 0, 38)], pages=1))
    out.append(case("flow/canvas/graphics-state-does-not-leak", "layoutflow.canvas", r,
                    pg(COL(cv(30, [["set_fill_rgb", 1, 0, 0]], 50), T("AB"))), [text("AB", 0, 38, color="#000000")], pages=1))
    out.append(case("flow/canvas/does-not-split", "layoutflow.canvas", r + PAG,
                    pg(COL(T("A1"), cv(30, [["set_fill_rgb", 1, 0, 0], ["rectangle", 0, 0, 10, 10], ["fill"]], 50)), h=35),
                    [fill((0, 20, 10, 30), "#ff0000", page=1, clip=[0, 0, 50, 30])], pages=2))
    a = [f"{DREF}, Element tree: Aside and Footnote wrappers write structure elements of those types (ISO 32000-2 14.8.4)"]
    out.append(case("flow/aside/writes-an-aside-element", "layoutflow.aside", a, pg(COL(N(decorate=[("aside",)], **T("side note")), T("body"))),
                    [text("side note", 0, 8), {"struct": {"type": "Aside", "count": 1}}], pages=1))
    out.append(case("flow/aside/footnote-writes-a-note-element", "layoutflow.aside", a, pg(COL(N(decorate=[("footnote",)], **T("foot note")), T("body"))),
                    [text("foot note", 0, 8), {"struct": {"type": "FENote", "count": 1}}], pages=1))
    return out


# -- the pagination core -----------------------------------------------------------------------------------------------

def tree(rng, depth, counter, kinds):
    """A random flow tree whose leaves are short unique words."""
    k = rng.choice(kinds if depth < 3 else ["t"])
    if k == "t":
        counter[0] += 1
        n = rng.randint(1, 3)
        words = " ".join(f"t{counter[0]}x{j}" for j in range(n))
        dec = []
        if rng.random() < 0.15:
            dec.append(("keep_with_next",))
        if rng.random() < 0.1:
            dec.append(("keep_together",))
        if rng.random() < 0.1:
            dec.append(("ensure_space", rng.choice([15, 30])))
        return T(words, 10, decorate=dec + [("width", rng.choice([24, 48, 90, 140]))]), [f"t{counter[0]}x{j}" for j in range(n)]
    if k == "c":
        kids = [tree(rng, depth + 1, counter, kinds) for _ in range(rng.randint(1, 4))]
        node = COL(*[x[0] for x in kids], spacing=rng.choice([0, 3, 7]))
        if rng.random() < 0.2:
            node["decorate"] = [["keep_together"]]
        return node, [t for x in kids for t in x[1]]
    if k == "b":
        node, toks = tree(rng, depth + 1, counter, kinds)
        return N(decorate=[("padding", rng.choice([1, 4])), ("border", 1, RED)], **{kk: v for kk, v in node.items() if kk != "decorate"}) if False else node, toks
    counter[0] += 1
    return BR(), []


def paginate_cases():
    out = []
    r = [f"{DREF}, Pagination core: every element is placed exactly once, in order, inside its box"]
    for seed in range(1, 9):
        rng = random.Random(seed)
        counter = [0]
        kids = [tree(rng, 1, counter, ["t", "t", "c", "c", "br"]) for _ in range(rng.randint(8, 14))]
        toks = [t for x in kids for t in x[1]]
        h = rng.choice([60, 85, 120])
        out.append(case(f"flow/paginate/random-tree-{seed}", "layoutflow.paginate", r,
                        pg(COL(*[x[0] for x in kids], spacing=rng.choice([0, 4, 9])), h=h),
                        [once(*toks), order(*toks)]))
    p2 = [f"{DREF}, Pagination core: rule precedence, KeepTogether against keep-with-next and widows and orphans"]
    out.append(case("flow/paginate/keep-with-next-before-widows", "layoutflow.paginate", p2,
                    pg(COL(T("X1"), T("hd", 10, decorate=[("keep_with_next",)]), T("aa bb cc dd", 10, decorate=[("width", 12)])), h=40),
                    [order("X1", "hd", "aa", "bb", "cc", "dd"), once("X1", "hd", "aa", "bb", "cc", "dd")]))
    out.append(case("flow/paginate/orphans-keep-two-lines-at-the-page-bottom", "layoutflow.paginate", p2,
                    pg(COL(T("X1"), T("aa bb cc dd", 10, decorate=[("width", 12)])), h=20),
                    [text("aa", 0, 8, page=1), once("aa", "bb", "cc", "dd")], pages=3))
    out.append(case("flow/paginate/repeated-header-and-footer-on-every-page", "layoutflow.paginate", p2 + [f"{DREF}, Element tree: header and footer are laid out on every page and their height comes off the content area"],
                    doc([page(COL(*[T(f"L{i}") for i in range(1, 8)]), 200, 50, 0, header=T("HDR"), footer=T("FTR"))]),
                    [text("HDR", 0, 8, page=0), text("HDR", 0, 8, page=1), text("HDR", 0, 8, page=2), text("FTR", 0, 48, page=0), text("L1", 0, 18, page=0), text("L3", 0, 38, page=0), text("L4", 0, 18, page=1)], pages=3))
    out.append(case("flow/paginate/background-and-foreground-use-the-whole-page", "layoutflow.paginate", p2,
                    doc([page(COL(T("A1"), BR(), T("B2")), 200, 100, 5, background=FB(200, 100, "#eeeeee"), foreground=T("FG", 10, decorate=[("align_right",), ("align_bottom",)]))]),
                    [fill((0, 0, 200, 100), "#eeeeee", page=0), fill((0, 0, 200, 100), "#eeeeee", page=1), text("A1", 5, 13, page=0), text("FG", 188, 98, page=1)], pages=2, extra_expect={"overlap_ok": True}))
    return out
