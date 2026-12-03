"""Cases of the `layout` suite for the document's options, default text style and fonts (feature rows `layoutdoc.options`,
`layoutdoc.tagged`, `layoutdoc.maxpages`, `layoutdoc.widows`, `layoutdoc.linebreaking`, `layoutdoc.defaulttextstyle`,
`layoutdoc.fonts`, `layoutdoc.debug`). Kit fonts: mono 6, bold 7, italic 5, bold italic 8 per em/10; serif 5 with an 'fi'
ligature (7), 'AV' kerning (-2) and a 3-wide sups form of '2'; sym 4 (Greek, Cyrillic, Hebrew); weights 300/500/900 advance 4/5.5/9.
"""

from __future__ import annotations

from .layout_common import COL, N, T, doc, item, page, text, fill
from .layout_doc import DR, MONO, XD, dcase, one, pg, FB

SERIF = {"input": "serif", "family": "Kit Serif"}
KIT_STYLE = f"{XD}: DefaultTextStyleDescriptor"


def NT(content, size=None, *fmt, **kw):
    """A text that sets no line height (and, without `size`, no size), so the default text style shows through."""
    f = ([["font_size", size]] if size else []) + [list(x) if isinstance(x, (list, tuple)) else [x] for x in fmt]
    t = {"content": content}
    if f:
        t["format"] = f
    return N(text=t, **kw)


def fonts_with(*extra):
    from .layout_common import std_fonts
    return std_fonts(list(extra))


def cases():
    return option_cases() + widow_cases() + style_cases() + font_cases() + debug_cases()


# -- options ------------------------------------------------------------------------------------------------------

def option_cases():
    out = []
    r = [f"{XD}: LayoutOptions are the layout switches that apply to a whole document: Tagged (default true), MaxPages (default 100000), Widows and Orphans (default 2), LineBreakMode (default Greedy), KnuthPlass, Fonts, ColorPalette, TableOfContents (null looks for a table)"]
    out.append(dcase("options/defaults", "layoutdoc.options", r, one(),
                     {"pages": 1, "model": {"options": {"tagged": True, "max_pages": 100000, "widows": 2, "orphans": 2, "line_break_mode": "Greedy", "debug": False, "table_of_contents": None}}}))
    out.append(dcase("options/every-member-set", "layoutdoc.options", r, one(options={"tagged": False, "max_pages": 9, "widows": 3, "orphans": 4, "line_break_mode": "knuth_plass", "debug": True, "table_of_contents": True}),
                     {"pages": 1, "invariants": False, "model": {"options": {"tagged": False, "max_pages": 9, "widows": 3, "orphans": 4, "line_break_mode": "KnuthPlass", "debug": True, "table_of_contents": True}}}))
    out.append(dcase("options/tagged-false", ["layoutdoc.options", "layoutdoc.tagged"], r, one(options={"tagged": False}), {"pages": 1, "doc": {"struct": False}}))
    rt = [f"{XD}: DocumentComposer.Tagged: tagging is on by default; Tagged(false) writes no structure tree and no marked content"]
    out.append(dcase("tagged/composer-false-writes-no-structure", "layoutdoc.tagged", rt, one(tagged=False), {"pages": 1, "doc": {"struct": False}}))
    out.append(dcase("tagged/on-by-default", "layoutdoc.tagged", rt, one(T("x", 10, 1.0)), {"pages": 1, "doc": {"catalog": {"MarkInfo": {"Marked": True}}, "struct": {"has": [{"S": "P"}]}}}))
    out.append(dcase("tagged/composer-true-is-the-default", "layoutdoc.tagged", rt, one(T("x", 10, 1.0), tagged=True), {"pages": 1, "doc": {"catalog": {"MarkInfo": {"Marked": True}}, "struct": {"has": [{"S": "P"}]}}}))
    three = lambda **kw: doc([pg(COL(T("a"), N(page_break={}), T("b"), N(page_break={}), T("c")), 100, 100, 0)], **kw)
    rm = [f"{XD}: DocumentComposer.MaxPages: a document that would need more pages than the limit is refused with a layout error that names the limit (default 100000)"]
    out.append(dcase("options/max-pages", ["layoutdoc.options", "layoutdoc.maxpages"], r + rm, three(options={"max_pages": 2}), {"refused": {"kind": "layout", "message_contains": ["2"]}}))
    out.append(dcase("maxpages/composer-limit-refuses-a-longer-document", "layoutdoc.maxpages", rm, three(max_pages=2), {"refused": {"kind": "layout", "message_contains": ["2"]}}))
    out.append(dcase("maxpages/a-document-of-exactly-the-limit-is-laid-out", "layoutdoc.maxpages", rm, three(max_pages=3), {"pages": 3, "checks": [text("c", 0, 8, page=2)]}))
    out.append(dcase("maxpages/limit-one", "layoutdoc.maxpages", rm, three(max_pages=1), {"refused": {"kind": "layout", "message_contains": ["1"]}}))
    out.append(dcase("options/line-break-mode-knuth-plass", ["layoutdoc.options", "layoutdoc.linebreaking"], r, KP_DOC(options={"line_break_mode": "knuth_plass"}),
                     {"pages": 1, "checks": lines84(KP_LINES)}))
    rl = [f"{XD}: DocumentComposer.LineBreaking and LineBreakMode: Greedy (default) fills each line; KnuthPlass breaks the whole paragraph for the best total fit"]
    out.append(dcase("linebreaking/composer-knuth-plass", "layoutdoc.linebreaking", rl, KP_DOC(line_breaking="knuth_plass"), {"pages": 1, "checks": lines84(KP_LINES)}))
    out.append(dcase("linebreaking/composer-greedy", "layoutdoc.linebreaking", rl, KP_DOC(line_breaking="greedy"), {"pages": 1, "checks": lines84(GREEDY_LINES)}))
    out.append(dcase("linebreaking/greedy-is-the-default", "layoutdoc.linebreaking", rl, KP_DOC(), {"pages": 1, "checks": lines84(GREEDY_LINES)}))
    out.append(dcase("options/line-break-mode-greedy", ["layoutdoc.options", "layoutdoc.linebreaking"], r, KP_DOC(options={"line_break_mode": "greedy"}), {"pages": 1, "checks": lines84(GREEDY_LINES)}))
    out.append(dcase("options/knuth-plass-knobs-reach-the-breaker", "layoutdoc.options", r + [f"{XD}: KnuthPlassOptions: the knobs of KnuthPlass for text elements that give none; Looseness asks for that many lines more than the optimum (Knuth and Plass 1981, section 3)"],
                     KP2_DOC(options={"line_break_mode": "knuth_plass", "knuth_plass": {"looseness": 1}}),
                     {"pages": 1, "checks": lines78(["a aa aa a a", "a aaaa aaaaa", "aa"])}))
    out.append(dcase("options/knuth-plass-default-knobs", "layoutdoc.options", r, KP2_DOC(options={"line_break_mode": "knuth_plass"}),
                     {"pages": 1, "checks": lines78(["a aa aa a a a", "aaaa aaaaa aa"])}))
    # Palette: kit-color draws 'A' as two layers, palette 0 red and green, palette 1 (tagged for dark backgrounds) blue and yellow.
    cf = fonts_with({"input": "color", "family": "Kit Color"})
    colour = lambda c1, c2: [text("A", 0, 16, run=True, color=c1), text("", 0, 16, run=True, color=c2)]
    ca = lambda *dec: one(T("A", 20, 1.0, ["font_family", "Kit Color"], *dec), fonts=cf, options={"color_palette": "dark"})
    out.append(dcase("options/color-palette-dark", "layoutdoc.options", r + [f"{XD}: ColorPalette is the palette colour glyphs are drawn with when a text does not choose"], ca(),
                     {"pages": 1, "checks": colour("#0000ff", "#ffff00"), "overlap_ok": True}, inputs=MONO + ("color",)))
    out.append(dcase("options/color-palette-default", "layoutdoc.options", r, one(T("A", 20, 1.0, ["font_family", "Kit Color"]), fonts=cf),
                     {"pages": 1, "checks": colour("#ff0000", "#00ff00"), "overlap_ok": True}, inputs=MONO + ("color",)))
    out.append(dcase("options/color-palette-index", "layoutdoc.options", r, one(T("A", 20, 1.0, ["font_family", "Kit Color"]), fonts=cf, options={"color_palette": {"index": 1}}),
                     {"pages": 1, "checks": colour("#0000ff", "#ffff00"), "overlap_ok": True}, inputs=MONO + ("color",)))
    out.append(dcase("options/color-palette-text-overrides", "layoutdoc.options", r, ca(["palette", "default"]),
                     {"pages": 1, "checks": colour("#ff0000", "#00ff00"), "overlap_ok": True}, inputs=MONO + ("color",)))
    out.append(dcase("options/fonts-replace-the-registry", "layoutdoc.options", r, one(T("ab", 10, 1.0, ["font_family", "Kit Serif"]), options={"fonts": {"add": [SERIF], "default_family": "Kit Serif"}}),
                     {"pages": 1, "checks": [text("ab", 0, 8, x1=10)]}, inputs=MONO + ("serif",)))
    return out


def KP_DOC(**kw):
    return doc([pg(T("a aa aa aa a a aaaaaa aa a aaaa", 10, 1.0, ["justify"], decorate=[("width", 84)]), 200, 100, 0)], **kw)


def KP2_DOC(**kw):
    return doc([pg(T("a aa aa a a a aaaa aaaaa aa", 10, 1.0, ["justify"], decorate=[("width", 78)]), 200, 100, 0)], **kw)


# Greedy fills each line; the total fit (Knuth and Plass 1981: glue stretches by half and shrinks by a third of a space, badness
# 100 r^3, demerits (10 + badness)^2, last line free) breaks the same 10 words so that no line is stretched past 1. The lines were
# worked out by an independent solver for 6-pt characters; each justified line is exactly as wide as its box (x1 = width) except the last.
GREEDY_LINES = ["a aa aa aa a a", "aaaaaa aa a", "aaaa"]
KP_LINES = ["a aa aa aa a", "a aaaaaa aa a", "aaaa"]


def _lines(texts, width):
    return [text(t, 0, 8 + 10 * i, line=True, **({"x1": width} if i < len(texts) - 1 else {})) for i, t in enumerate(texts)]


def lines84(texts):
    return _lines(texts, 84)


def lines78(texts):
    return _lines(texts, 78)


# -- widows and orphans --------------------------------------------------------------------------------------------

WO = [f"{DR}, Pagination core: a paragraph starts on a page only with at least orphans lines there and leaves at least widows for the next (default 2 and 2); a paragraph shorter than both together is not split"]


def para7(n):
    """A paragraph of n lines w1..wn, each two characters wide in a 12-pt box."""
    return T(" ".join(f"w{i}" for i in range(1, n + 1)), 10, 1.0, decorate=[("width", 12)])


def _page_lines(spec):
    """spec: [(page, [labels])] -> checks of each label at baseline 8 + 10 i on that page."""
    out = []
    for pgi, labels in spec:
        out += [text(lab, 0, 8 + 10 * i, page=pgi) for i, lab in enumerate(labels)]
    return out


def wo_doc(content, **kw):
    return doc([pg(content, 100, 60, 0)], **kw)


def widow_cases():
    out = []
    w = lambda *ns: [f"w{n}" for n in ns]
    # Seven lines on a six-line page: the natural split leaves one line for the next page.
    out.append(dcase("widows/default-two-and-two", "layoutdoc.widows", WO, wo_doc(para7(7)), {"pages": 2, "checks": _page_lines([(0, w(1, 2, 3, 4, 5)), (1, w(6, 7))])}))
    out.append(dcase("widows/eight-lines-split-six-and-two", "layoutdoc.widows", WO, wo_doc(para7(8)), {"pages": 2, "checks": _page_lines([(0, w(1, 2, 3, 4, 5, 6)), (1, w(7, 8))])}))
    out.append(dcase("widows/one-allows-a-single-line-on-the-next-page", "layoutdoc.widows", WO, wo_doc(para7(7), widows_and_orphans=[1, 2]),
                     {"pages": 2, "checks": _page_lines([(0, w(1, 2, 3, 4, 5, 6)), (1, w(7))])}))
    out.append(dcase("widows/three-carries-three-lines", "layoutdoc.widows", WO, wo_doc(para7(7), widows_and_orphans=[3, 2]),
                     {"pages": 2, "checks": _page_lines([(0, w(1, 2, 3, 4)), (1, w(5, 6, 7))])}))
    five = lambda: COL(*[T(f"p{i}") for i in range(1, 6)], para7(4))
    out.append(dcase("widows/orphans-default-moves-the-whole-paragraph", "layoutdoc.widows", WO, wo_doc(five()),
                     {"pages": 2, "checks": _page_lines([(0, [f"p{i}" for i in range(1, 6)]), (1, w(1, 2, 3, 4))])}))
    out.append(dcase("widows/orphans-one-starts-with-one-line", "layoutdoc.widows", WO, wo_doc(five(), widows_and_orphans=[2, 1]),
                     {"pages": 2, "checks": _page_lines([(0, [f"p{i}" for i in range(1, 6)] + w(1)), (1, w(2, 3, 4))])}))
    out.append(dcase("widows/short-paragraph-is-not-split", "layoutdoc.widows", WO, wo_doc(COL(*[T(f"p{i}") for i in range(1, 6)], para7(3))),
                     {"pages": 2, "checks": _page_lines([(0, [f"p{i}" for i in range(1, 6)]), (1, w(1, 2, 3))])}))
    out.append(dcase("widows/options-route-widows", "layoutdoc.widows", WO + [f"{XD}: LayoutOptions.Widows and Orphans"], wo_doc(para7(7), options={"widows": 1}),
                     {"pages": 2, "checks": _page_lines([(0, w(1, 2, 3, 4, 5, 6)), (1, w(7))]), "model": {"options": {"widows": 1, "orphans": 2}}}))
    out.append(dcase("widows/options-route-orphans", "layoutdoc.widows", WO, wo_doc(five(), options={"orphans": 1}),
                     {"pages": 2, "checks": _page_lines([(0, [f"p{i}" for i in range(1, 6)] + w(1)), (1, w(2, 3, 4))]), "model": {"options": {"widows": 2, "orphans": 1}}}))
    out.append(dcase("widows/model-after-the-call", "layoutdoc.widows", WO, wo_doc(para7(7), widows_and_orphans=[3, 4]),
                     {"pages": 2, "model": {"options": {"widows": 3, "orphans": 4}}, "checks": _page_lines([(0, w(1, 2, 3, 4)), (1, w(5, 6, 7))])}))
    return out


# -- default text style ----------------------------------------------------------------------------------------------

DS = [f"{DR}, Default text style: page.DefaultTextStyle sets the style all text on those pages starts from and doc.DefaultTextStyle for every page; inheritance is field by field; a page's settings win over the document's; the line height multiple is 1.2 when nothing else is said"]
STYLE_FONTS = fonts_with(SERIF, {"input": "sym", "family": "Kit Sym"})
STYLE_IN = MONO + ("serif", "sym")


def sd(path, calls, node=None, checks=None, page_calls=None, w=200, h=100, **kw):
    node = node or NT("ab")
    if calls is not None and not any(c[0] == "font_size" for c in calls):
        calls = [["font_size", 10]] + calls     # the built-in default size is not part of the contract
    p = pg(node, w, h, 0)
    if page_calls is not None:
        p["default_text_style"] = page_calls
    d = doc([p], fonts=STYLE_FONTS, **({"default_text_style": calls} if calls is not None else {}), **kw)
    return dcase(f"style/{path}", "layoutdoc.defaulttextstyle", DS, d, {"pages": 1, "checks": checks or [], "overlap_ok": True}, inputs=STYLE_IN)


def style_cases():
    out = []
    B = 9.0           # first baseline at size 10 with the default line height 1.2: (12 - 10) / 2 + 8
    out.append(sd("line-height-default-is-1-2", None, NT("aa bb", None, ["font_size", 10], decorate=[("width", 12)]), [text("aa", 0, 9), text("bb", 0, 21)]))
    out.append(sd("family-serif", [["font_family", "Kit Serif"]], None, [text("ab", 0, B, x1=10, font_contains="Serif")]))
    out.append(sd("family-list-names-fallbacks", [["font_family", "Kit Mono", "Kit Sym"]], NT("a\u03b1"), [text("a", 0, B, x1=6, font_contains="Mono"), text("\u03b1", 6, B, x1=10, font_contains="Sym")]))
    out.append(sd("italic", [["italic"]], None, [text("ab", 0, B, x1=10)]))
    out.append(sd("bold", [["bold"]], None, [text("ab", 0, B, x1=14)]))
    out.append(sd("weight-700", [["weight", 700]], None, [text("ab", 0, B, x1=14)]))
    out.append(sd("bold-italic", [["bold"], ["italic"]], None, [text("ab", 0, B, x1=16)]))
    out.append(sd("font-size", [["font_size", 20]], None, [text("ab", 0, 18, x1=24, size=20)]))
    out.append(sd("font-color", [["font_color", "#ff0000"]], None, [text("ab", 0, B, color="#ff0000")]))
    out.append(sd("underline", [["underline"]], None, [fill((0, B + 1.0, 12, B + 1.5), "#000000")]))
    out.append(sd("strike", [["strike"]], None, [{"fill": {"x0": 0, "x1": 12, "color": "#000000", "bbox_h": 0.5, "y_centre": B - 3 + 0.25}}]))
    out.append(sd("underline-and-strike", [["underline"], ["strike"]], None, [{"count": {"n": 2, "color": "#000000", "ops": ["fill"]}}]))
    out.append(sd("letter-spacing", [["letter_spacing", 2]], None, [{"glyph_x": {"run_text": "ab", "xs": [0, 8]}}]))
    out.append(sd("letter-spacing-negative", [["letter_spacing", -1]], None, [{"glyph_x": {"run_text": "ab", "xs": [0, 5]}}]))
    out.append(sd("line-height", [["line_height", 2]], NT("aa bb", None, ["font_size", 10], decorate=[("width", 12)]), [text("aa", 0, 13), text("bb", 0, 33)]))
    ser = [["font_family", "Kit Serif"]]
    av = NT("AV")
    out.append(sd("kerning-on", ser + [["kerning", True]], av, [text("AV", 0, B, x1=8)]))
    out.append(sd("kerning-off", ser + [["kerning", False]], av, [text("AV", 0, B, x1=10)]))
    out.append(sd("kerning-default-is-on", ser, av, [text("AV", 0, B, x1=8)]))
    fi = NT("fi")
    out.append(sd("ligatures-on", ser + [["ligatures", True]], fi, [text("fi", 0, B, x1=7), {"glyph_codes": {"run_text": "fi", "glyphs": 1}}]))
    out.append(sd("ligatures-off", ser + [["ligatures", False]], fi, [text("fi", 0, B, x1=10), {"glyph_codes": {"run_text": "fi", "glyphs": 2}}]))
    out.append(sd("feature-liga-off", ser + [["feature", "liga", False]], fi, [text("fi", 0, B, x1=10)]))
    out.append(sd("feature-liga-value-zero", ser + [["feature", "liga", 0]], fi, [text("fi", 0, B, x1=10)]))
    out.append(sd("feature-kern-off", ser + [["feature", "kern", False]], av, [text("AV", 0, B, x1=10)]))
    out.append(sd("feature-sups-on", ser + [["feature", "sups", True]], NT("2"), [text("2", 0, B, x1=3)]))
    out.append(sd("feature-not-in-the-font-is-ignored", ser + [["feature", "smcp", True]], fi, [text("fi", 0, B, x1=7)]))
    out.append(sd("later-call-wins", [["font_size", 20], ["font_size", 5]], None, [text("ab", 0, 4.5, x1=6, size=5)]))
    out.append(sd("calls-add-up", [["bold"], ["font_color", "#00ff00"]], None, [text("ab", 0, B, x1=14, color="#00ff00")]))
    out.append(sd("page-wins-over-document", [["font_family", "Kit Serif"]], None, [text("ab", 0, B, x1=12)], page_calls=[["font_family", "Kit Mono"]]))
    out.append(sd("document-fills-what-the-page-leaves", [["font_family", "Kit Serif"], ["font_color", "#ff0000"]], None, [text("ab", 0, B, x1=12, color="#ff0000")], page_calls=[["font_family", "Kit Mono"]]))
    out.append(sd("text-own-size-keeps-the-styles-family", [["font_family", "Kit Serif"], ["font_size", 20]], NT("ab", 10), [text("ab", 0, B, x1=10, size=10, font_contains="Serif")]))
    out.append(sd("text-own-colour-keeps-the-styles-size", [["font_size", 20]], NT("ab", None, ["font_color", "#0000ff"]), [text("ab", 0, 18, x1=24, size=20, color="#0000ff")]))
    out.append(sd("span-takes-the-styles-colour", [["font_color", "#ff0000"]], N(text={"spans": [{"span": "ab"}, {"span": "cd", "format": [["bold"]]}], "format": [["font_size", 10]]}),
                  [text("ab", 0, B, color="#ff0000"), text("cd", 12, B, color="#ff0000")]))
    late = sd("set-after-the-slots", None, None, [text("ab", 0, B, x1=10)])
    d = late.args["document"]
    d["default_text_style"] = [["font_size", 10], ["font_family", "Kit Serif"]]       # after "pages" in the description
    out.append(late)
    # Reach: header, footer, first and even page variants, foreground, background, table and list text.
    reach = doc([pg(COL(NT("c1"), N(page_break={}), NT("c2")), 100, 100, 0, header=NT("hh"), footer=NT("ff"), first_page_header=NT("fh"), foreground=NT("fg", decorate=[("align_middle",)]))],
                fonts=STYLE_FONTS, default_text_style=[["font_size", 10], ["font_family", "Kit Serif"]])
    out.append(dcase("style/reach-header-footer-first-page-foreground", "layoutdoc.defaulttextstyle", DS, reach,
                     {"pages": 2, "overlap_ok": True, "checks": [text("fh", 0, 9, x1=10, page=0), text("hh", 0, 9, x1=10, page=1), text("ff", 0, 97, x1=10, page=0), text("ff", 0, 97, x1=10, page=1),
                                                                  text("c1", 0, 21, x1=10, page=0), text("c2", 0, 21, x1=10, page=1), text("fg", 0, 53, x1=10, page=0), text("fg", 0, 53, x1=10, page=1)]}, inputs=STYLE_IN))
    tab = N(table={"columns": [{"constant": 50}, {"constant": 50}], "cell_padding": 0, "rows": [{"cells": [NT("ab"), NT("cd")]}]})
    lst = N(list={"bulleted": True, "items": [NT("ab")]})
    out.append(dcase("style/reach-table-and-list", "layoutdoc.defaulttextstyle", DS, doc([pg(COL(tab, lst), 100, 100, 0)], fonts=STYLE_FONTS, default_text_style=[["font_size", 10], ["font_family", "Kit Serif"]]),
                     {"pages": 1, "overlap_ok": True, "checks": [text("ab", 0, 9, x1=10, font_contains="Serif"), text("cd", 50, 9, x1=60, font_contains="Serif"), {"text": {"text": "ab", "baseline": 21, "run": True, "font_contains": "Serif"}}]}, inputs=STYLE_IN))
    return out


# -- fonts ----------------------------------------------------------------------------------------------------------------

FN = [f"{DR}, Right to left and fonts: fonts are registered on doc.Fonts (grouped by family, weight and style); {XD}: DefaultFamily applies only when a style names no family or one that is not registered; FallbackFamilies are tried for glyphs the font lacks"]


def fo(path, fonts, node, checks, inputs=STYLE_IN, **kw):
    return dcase(f"fonts/{path}", "layoutdoc.fonts", FN, doc([pg(node, 200, 100, 0)], fonts=fonts, **kw), {"pages": 1, "checks": checks, "overlap_ok": True}, inputs=inputs)


def font_cases():
    out = []
    plain = lambda *extra, **k: {"add": [{"input": "mono", "family": "Kit Mono", "weight": 400, "italic": False}] + list(extra), **{"default_family": "Kit Mono", **k}}
    ser = {"input": "serif", "family": "Kit Serif"}
    out.append(fo("two-families", plain(ser), COL(T("ab"), T("ab", 10, 1.0, ["font_family", "Kit Serif"])), [text("ab", 0, 8, x1=12, font_contains="Mono"), text("ab", 0, 18, x1=10, font_contains="Serif")]))
    out.append(fo("default-family-applies-when-the-text-names-none", plain(ser, default_family="Kit Serif"), T("ab"), [text("ab", 0, 8, x1=10)]))
    out.append(fo("default-family-applies-to-an-unregistered-name", plain(ser, default_family="Kit Serif"), T("ab", 10, 1.0, ["font_family", "No Such Family"]), [text("ab", 0, 8, x1=10)]))
    out.append(fo("registered-name-beats-the-default", plain(ser, default_family="Kit Serif"), T("ab", 10, 1.0, ["font_family", "Kit Mono"]), [text("ab", 0, 8, x1=12)]))
    out.append(fo("alias", plain(ser, aliases={"Body": "Kit Serif"}), T("ab", 10, 1.0, ["font_family", "Body"]), [text("ab", 0, 8, x1=10)]))
    wt = [{"input": "w300", "family": "Kit Weights", "weight": 300}, {"input": "w500", "family": "Kit Weights", "weight": 500}, {"input": "w900", "family": "Kit Weights", "weight": 900}]
    for wgt, adv in ((300, 4), (500, 5.5), (900, 9)):
        out.append(fo(f"weight-{wgt}", plain(*wt), T("ab", 10, 1.0, ["font_family", "Kit Weights"], ["weight", wgt]), [text("ab", 0, 8, x1=2 * adv)], inputs=MONO + ("w300", "w500", "w900")))
    out.append(fo("italic-flag-picks-the-italic-face", plain({"input": "mono_i", "family": "Kit Mono", "weight": 400, "italic": True}), T("ab", 10, 1.0, ["italic"]), [text("ab", 0, 8, x1=10)]))
    out.append(fo("fallback-family-covers-missing-glyphs", plain({"input": "sym", "family": "Kit Sym"}, fallback_families=["Kit Sym"]), T("aα"), [text("a", 0, 8, x1=6), text("α", 6, 8, x1=10)]))
    out.append(fo("family-list-on-a-text-names-fallbacks", plain({"input": "sym", "family": "Kit Sym"}), T("a\u03b1", 10, 1.0, ["font_family", "Kit Mono", "Kit Sym"]), [text("a", 0, 8, x1=6, font_contains="Mono"), text("\u03b1", 6, 8, x1=10, font_contains="Sym")]))
    ttc = [{"input": "ttc", "family": "Kit TTC", "weight": 400, "face_index": 0}, {"input": "ttc", "family": "Kit TTC", "weight": 700, "face_index": 1}]
    out.append(fo("collection-face-zero", plain(*ttc), T("ab", 10, 1.0, ["font_family", "Kit TTC"]), [text("ab", 0, 8, x1=12)], inputs=MONO + ("ttc",)))
    out.append(fo("collection-face-one", plain(*ttc), T("ab", 10, 1.0, ["font_family", "Kit TTC"], ["weight", 700]), [text("ab", 0, 8, x1=14)], inputs=MONO + ("ttc",)))
    out.append(fo("width-class-is-accepted", plain({"input": "serif", "family": "Kit Serif", "width": 3}), T("ab", 10, 1.0, ["font_family", "Kit Serif"]), [text("ab", 0, 8, x1=10)]))
    out.append(fo("no-system-fonts-are-used", {"add": plain()["add"], "default_family": "Kit Mono"}, T("ab", 10, 1.0, ["font_family", "DejaVu Sans"]), [text("ab", 0, 8, x1=12, font_contains="Kit")]))
    return out


# -- debug ---------------------------------------------------------------------------------------------------------------

def debug_cases():
    out = []
    r = [f"{XD}: Debug draws every placed element's box and name over the page content; off by default; the debug overlay is an artifact ({DR}, Tagging and direction)"]
    content = lambda: COL(NT("ab", 10, decorate=[("name", "Alpha"), ("background", "#00ff00")]), NT("cd", 10))
    base = [text("ab", 10, 19, x1=22), text("cd", 10, 31, x1=22), fill((10, 10, 190, 22), "#00ff00")]
    boxes = [[10, 10, 190, 22], [10, 22, 190, 34], [10, 10, 190, 34]]
    out.append(dcase("debug/off-draws-nothing-extra", "layoutdoc.debug", r, doc([pg(content(), 200, 100, 10)]), {"pages": 1, "checks": base, "doc": {"debug": {"absent": True}}}))
    out.append(dcase("debug/composer-draws-boxes-and-names", "layoutdoc.debug", r, doc([pg(content(), 200, 100, 10)], debug=[True]),
                     {"pages": 1, "checks": base, "overlap_ok": True, "doc": {"debug": {"boxes": boxes, "names": ["Alpha"]}}, "model": {"options": {"debug": True}}}))
    out.append(dcase("debug/options-route", "layoutdoc.debug", r, doc([pg(content(), 200, 100, 10)], options={"debug": True}),
                     {"pages": 1, "checks": base, "overlap_ok": True, "doc": {"debug": {"boxes": boxes, "names": ["Alpha"]}}}))
    out.append(dcase("debug/composer-false-turns-it-off", "layoutdoc.debug", r, doc([pg(content(), 200, 100, 10)], debug=[False]),
                     {"pages": 1, "checks": base, "doc": {"debug": {"absent": True}}, "model": {"options": {"debug": False}}}))
    out.append(dcase("debug/overlay-is-an-artifact", "layoutdoc.debug", r, doc([pg(content(), 200, 100, 10)], debug=[True]),
                     {"pages": 1, "checks": base, "overlap_ok": True, "doc": {"debug": {"boxes": boxes, "names": ["Alpha"], "artifacts": True}, "struct": {"flat": ["Document", "P", "P"]}}}))
    return out

