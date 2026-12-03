"""Cases of the `layout` suite for pages and output: sizes, margins, headers and footers, sections and page labels, print
geometry, units, colours, the save routes, determinism, streaming, diagnostics and errors (feature rows `layoutdoc.page.*`,
`layoutdoc.units`, `layoutdoc.colors`, `layoutdoc.output.*`, `layoutdoc.diagnostics`, `layoutdoc.error.*`).
"""

from __future__ import annotations

from .layout_common import COL, N, ROW, T, doc, item, page, text, fill
from .layout_doc import DR, MONO, XD, FB, dcase, one, pg, hello, HELLO
from .layout_doc_opts import NT, fonts_with, SERIF

MM = 72 / 25.4


def corner_pair(color):
    """Two 10 pt squares, one in the top-left and one in the bottom-right corner of the area the element is laid out against."""
    sq = lambda *al: N(box={}, decorate=[*al, ("width", 10), ("height", 10), ("background", color)])
    return N(layers={"items": [{**sq(("align_bottom",), ("align_right",)), "primary": True}, sq()]})
BR = lambda: N(page_break={})


def cases():
    return (size_cases() + margin_cases() + header_cases() + section_cases() + print_cases() + unit_cases() + color_cases()
            + save_cases() + determinism_cases() + stream_cases() + diag_cases() + error_cases() + toc_cases())


# -- page size ----------------------------------------------------------------------------------------------------

SIZES = {"a0": (841, 1189, "mm"), "a1": (594, 841, "mm"), "a2": (420, 594, "mm"), "a3": (297, 420, "mm"), "a4": (210, 297, "mm"), "a5": (148, 210, "mm"),
         "a6": (105, 148, "mm"), "b4": (250, 353, "mm"), "b5": (176, 250, "mm"), "letter": (8.5, 11, "in"), "legal": (8.5, 14, "in"),
         "tabloid": (11, 17, "in"), "executive": (7.25, 10.5, "in")}


def pt(v, unit):
    return v * MM if unit == "mm" else v * 72


def named_page(size, content=None, **kw):
    p = {"size": size, "margin": 0}
    if content is not None:
        p["content"] = content
    p.update(kw)
    return p


def size_cases():
    out = []
    r = [f"{XD}: PageSize constants A0 to A6 and ISO B4 and B5 in millimetres, US Letter, Legal, Tabloid and Executive in inches (1 pt = 1/72 in); the size is used as given unless Landscape or Portrait is called"]
    for name, (w, h, u) in SIZES.items():
        W, H = pt(w, u), pt(h, u)
        out.append(dcase(f"size/{name}", "layoutdoc.page.size", r, doc([named_page(name, T("x"))]),
                         {"pages": 1, "doc": {"boxes": {"0": {"MediaBox": [0, 0, W, H]}}, "boxes_tol": 0.5},
                          "model": {"pages": [{"width": W, "height": H, "orientation": "Portrait"}]}}))
    A4 = (210 * MM, 297 * MM)
    box = lambda w, h: {"pages": 1, "doc": {"boxes": {"0": {"MediaBox": [0, 0, w, h]}}, "boxes_tol": 0.5}}
    out.append(dcase("size/default-is-a4", "layoutdoc.page.size", r + [f"{XD}: Size, default A4"], doc([{"content": T("x")}]), {**box(*A4), "model": {"pages": [{"width": A4[0], "height": A4[1]}]}}))
    out.append(dcase("size/custom-points", "layoutdoc.page.size", r, doc([pg(T("x"), 300, 200, 0)]), box(300, 200)))
    out.append(dcase("size/landscape-swaps-the-sides", "layoutdoc.page.size", r, doc([named_page("a4", T("x"), landscape=True)]),
                     {**box(A4[1], A4[0]), "model": {"pages": [{"orientation": "Landscape"}]}}))
    out.append(dcase("size/landscape-keeps-a-landscape-size", "layoutdoc.page.size", r, doc([pg(T("x"), 300, 200, 0, landscape=True)]), box(300, 200)))
    out.append(dcase("size/portrait-turns-a-landscape-size", "layoutdoc.page.size", r, doc([pg(T("x"), 300, 200, 0, portrait=True)]),
                     {**box(200, 300), "model": {"pages": [{"orientation": "Portrait"}]}}))
    out.append(dcase("size/without-orientation-the-size-is-used-as-given", "layoutdoc.page.size", r + [f"{DR}: Size(1260, 810) is a landscape page"], doc([pg(T("x"), 1260, 810, 0)]), box(1260, 810)))
    out.append(dcase("size/landscape-then-portrait-last-wins", "layoutdoc.page.size", r, doc([pg(T("x"), 300, 200, 0, landscape=True, portrait=True)]), box(200, 300)))
    out.append(dcase("size/each-section-has-its-own-size", "layoutdoc.page.size", r, doc([named_page("a5", T("one")), named_page("letter", T("two"), landscape=True)]),
                     {"pages": 2, "doc": {"boxes": {"0": {"MediaBox": [0, 0, 148 * MM, 210 * MM]}, "1": {"MediaBox": [0, 0, 792, 612]}}, "boxes_tol": 0.5}}))
    return out


# -- margins ------------------------------------------------------------------------------------------------------

def margin_cases():
    out = []
    r = [f"{XD}: Margin is the space between the page edge and the header, content and footer, in points, default 36; one value, horizontal and vertical, or top, right, bottom and left"]
    ab = lambda *f, **kw: T("ab", 10, 1.0, *f, **kw)
    out.append(dcase("margin/default-is-36", "layoutdoc.page.margin", r, doc([{"size": [200, 100], "content": ab()}]), {"pages": 1, "checks": [text("ab", 36, 44)],
                     "model": {"pages": [{"margin": [36, 36, 36, 36]}]}}))
    out.append(dcase("margin/one-value", "layoutdoc.page.margin", r, doc([pg(ab(), 200, 100, 20)]), {"pages": 1, "checks": [text("ab", 20, 28)], "model": {"pages": [{"margin": [20, 20, 20, 20]}]}}))
    out.append(dcase("margin/two-values", "layoutdoc.page.margin", r, doc([pg(ab(), 200, 100, [10, 30])]), {"pages": 1, "checks": [text("ab", 10, 38)], "model": {"pages": [{"margin": [30, 10, 30, 10]}]}}))
    out.append(dcase("margin/four-values-top-right-bottom-left", "layoutdoc.page.margin", r, doc([pg(ab(), 200, 100, [5, 10, 15, 20])]), {"pages": 1, "checks": [text("ab", 20, 13)], "model": {"pages": [{"margin": [5, 10, 15, 20]}]}}))
    out.append(dcase("margin/right-and-bottom-edges", "layoutdoc.page.margin", r,
                     doc([pg(COL(ab(["align_end"]) if False else ab(["align_right"])), 200, 100, [5, 10, 15, 20])]), {"pages": 1, "checks": [text("ab", 178, 13)]}))
    out.append(dcase("margin/bottom-edge-leaves-the-margin-free", "layoutdoc.page.margin", r,
                     doc([pg(ab(decorate=[("align_bottom",)]), 200, 100, [5, 10, 15, 20])]), {"pages": 1, "checks": [text("ab", 20, 100 - 15 - 10 + 8)]}))
    out.append(dcase("margin/zero", "layoutdoc.page.margin", r, doc([pg(ab(), 200, 100, 0)]), {"pages": 1, "checks": [text("ab", 0, 8)]}))
    out.append(dcase("margin/narrows-the-lines", "layoutdoc.page.margin", r, doc([pg(T("aa bb cc", 10, 1.0), 40, 100, 14)]),
                     {"pages": 1, "checks": [text("aa", 14, 22), text("bb", 14, 32), text("cc", 14, 42)]}))
    out.append(dcase("margin/each-section-sets-its-own", "layoutdoc.page.margin", r, doc([pg(ab(), 200, 100, 10), pg(ab(), 200, 100, 30)]),
                     {"pages": 2, "checks": [text("ab", 10, 18, page=0), text("ab", 30, 38, page=1)]}))
    return out


# -- headers, footers, background and foreground ------------------------------------------------------------------

def header_cases():
    out = []
    r = [f"{XD}: Header and Footer are laid out inside the margins on every page and their height comes off the content area; the first page's variants replace them on a section's first page, the even ones on pages whose displayed number is even (but not the first); Background and Foreground fill the whole page, margins ignored, as artifacts"]
    body = lambda: COL(T("c1"), BR(), T("c2"), BR(), T("c3"), BR(), T("c4"))
    P = lambda **kw: pg(body(), 100, 100, 10, **kw)
    H = lambda t: T(t)
    # Page size 100: header baseline 18, content 28, footer baseline 88 (top 80).
    hdr = lambda *names: [text(n, 10, 18, page=i) for i, n in enumerate(names)]
    ftr = lambda *names: [text(n, 10, 88, page=i) for i, n in enumerate(names)]
    cont = [text(f"c{i + 1}", 10, 28, page=i) for i in range(4)]
    cont18 = [text(f"c{i + 1}", 10, 18, page=i) for i in range(4)]    # no header: the content starts at the margin
    out.append(dcase("headers/header-and-footer-on-every-page", "layoutdoc.page.headers", r, doc([P(header=H("H"), footer=H("F"))]),
                     {"pages": 4, "checks": hdr("H", "H", "H", "H") + ftr("F", "F", "F", "F") + cont,
                      "model": {"pages": [{"header": True, "footer": True, "first_header": False, "even_header": False}]}}))
    out.append(dcase("headers/first-page-header", "layoutdoc.page.headers", r, doc([P(header=H("H"), first_page_header=H("FH"))]),
                     {"pages": 4, "checks": hdr("FH", "H", "H", "H") + cont, "model": {"pages": [{"first_header": True, "even_header": False}]}}))
    out.append(dcase("headers/even-page-header", "layoutdoc.page.headers", r, doc([P(header=H("H"), even_page_header=H("EH"))]),
                     {"pages": 4, "checks": hdr("H", "EH", "H", "EH") + cont, "model": {"pages": [{"even_header": True}]}}))
    out.append(dcase("headers/first-and-even-headers", "layoutdoc.page.headers", r, doc([P(header=H("H"), first_page_header=H("FH"), even_page_header=H("EH"))]),
                     {"pages": 4, "checks": hdr("FH", "EH", "H", "EH") + cont}))
    out.append(dcase("headers/first-page-footer", "layoutdoc.page.headers", r, doc([P(footer=H("F"), first_page_footer=H("FF"))]),
                     {"pages": 4, "checks": ftr("FF", "F", "F", "F") + cont18, "model": {"pages": [{"first_footer": True, "even_footer": False}]}}))
    out.append(dcase("headers/even-page-footer", "layoutdoc.page.headers", r, doc([P(footer=H("F"), even_page_footer=H("EF"))]),
                     {"pages": 4, "checks": ftr("F", "EF", "F", "EF") + cont18, "model": {"pages": [{"even_footer": True}]}}))
    out.append(dcase("headers/first-and-even-footers", "layoutdoc.page.headers", r, doc([P(footer=H("F"), first_page_footer=H("FF"), even_page_footer=H("EF"))]),
                     {"pages": 4, "checks": ftr("FF", "EF", "F", "EF") + cont18}))
    out.append(dcase("headers/even-variants-without-an-ordinary-one", "layoutdoc.page.headers", r, doc([P(even_page_header=H("EH"), even_page_footer=H("EF"))]),
                     {"pages": 4, "checks": [text("EH", 10, 18, page=1), text("EH", 10, 18, page=3), text("EF", 10, 88, page=1), text("c1", 10, 18, page=0), text("c3", 10, 18, page=2)]}))
    out.append(dcase("headers/empty-spacer-gives-no-first-page-header", "layoutdoc.page.headers", r, doc([P(header=H("H"), first_page_header=N(spacer={"height": 0}))]),
                     {"pages": 4, "checks": [text("c1", 10, 18, page=0), text("H", 10, 18, page=1), text("c2", 10, 28, page=1), text("c3", 10, 28, page=2)]}))
    # Page 100, margin 10: a header of two lines (20) and a footer of one (10) leave 50 for the content, five lines a page.
    out.append(dcase("headers/header-height-comes-off-the-content", "layoutdoc.page.headers", r,
                     doc([pg(COL(*[T(f"c{i}") for i in range(1, 8)]), 100, 100, 10, header=COL(T("h1"), T("h2")), footer=T("F"))]),
                     {"pages": 2, "checks": [text("c1", 10, 38, page=0), text("c5", 10, 78, page=0), text("c6", 10, 38, page=1)]}))
    # Displayed numbers: a section starting at 5 has the pages 5 (its first), 6 (even) and 7.
    sec2 = pg(COL(T("d1"), BR(), T("d2"), BR(), T("d3")), 100, 100, 10, header=H("H"), even_page_header=H("EH"), start_number=5)
    out.append(dcase("headers/even-means-the-displayed-number", "layoutdoc.page.headers", r, doc([pg(T("s1"), 100, 100, 10), sec2]),
                     {"pages": 4, "checks": [text("H", 10, 18, page=1), text("EH", 10, 18, page=2), text("H", 10, 18, page=3)]}))
    out.append(dcase("headers/first-page-of-each-section", "layoutdoc.page.headers", r,
                     doc([pg(COL(T("a1"), BR(), T("a2")), 100, 100, 10, header=H("H"), first_page_header=H("FH")), pg(COL(T("b1"), BR(), T("b2")), 100, 100, 10, header=H("H"), first_page_header=H("FH"))]),
                     {"pages": 4, "checks": hdr("FH", "H", "FH", "H")}))
    GREY, RED = "#808080", "#ff0000"
    bg = corner_pair(GREY)
    fg = N(box={}, decorate=[("width", 10), ("height", 10), ("background", RED)])
    out.append(dcase("headers/background-and-foreground", "layoutdoc.page.headers", r,
                     doc([pg(COL(T("body"), BR(), T("more")), 100, 100, 10, background=bg, foreground=fg)]),
                     {"pages": 2, "checks": [{"fill": {"bbox": [0, 0, 10, 10], "color": GREY, "artifact": True, "page": 0}}, {"fill": {"bbox": [90, 90, 100, 100], "color": GREY, "artifact": True, "page": 0}},
                                             {"fill": {"bbox": [0, 0, 10, 10], "color": GREY, "artifact": True, "page": 1}}, {"fill": {"bbox": [90, 90, 100, 100], "color": GREY, "artifact": True, "page": 1}},
                                             {"fill": {"bbox": [0, 0, 10, 10], "color": RED, "artifact": True, "page": 0}}, {"fill": {"bbox": [0, 0, 10, 10], "color": RED, "artifact": True, "page": 1}},
                                             {"sequence": {"page": 0, "items": [{"op": "fill", "color": GREY}, {"text": "body"}, {"op": "fill", "color": RED}]}}],
                      "model": {"pages": [{"background": True, "foreground": True}]}, "overlap_ok": True}))
    return out


# -- sections and page labels ----------------------------------------------------------------------------------------

def section_cases():
    out = []
    r = [f"{XD}: each section has NumberStyle (default decimal), StartNumber (default: continue from the section before) and LabelPrefix, written as the document's page labels (ISO 32000-2 12.4.2) only where numbering does not simply continue"]
    s = lambda n, **kw: pg(COL(*[x for i in range(n) for x in ([T(f"p{i + 1}")] + ([BR()] if i < n - 1 else []))]), 100, 60, 0, **kw)
    out.append(dcase("sections/continuing-numbering-writes-no-labels", "layoutdoc.page.sections", r, doc([s(2), s(1)]), {"pages": 3, "doc": {"labels": None}}))
    out.append(dcase("sections/roman-then-decimal", "layoutdoc.page.sections", r, doc([s(2, number_style="lower_roman"), s(3, number_style="arabic", start_number=1)]),
                     {"pages": 5, "doc": {"label_strings": ["i", "ii", "1", "2", "3"]}, "model": {"pages": [{"number_style": "LowerRoman", "start_number": None}, {"number_style": "Arabic", "start_number": 1}]}}))
    out.append(dcase("sections/style-without-a-start-continues-the-count", "layoutdoc.page.sections", r, doc([s(2), s(2, number_style="lower_roman")]),
                     {"pages": 4, "doc": {"label_strings": ["1", "2", "iii", "iv"]}}))
    out.append(dcase("sections/start-number", "layoutdoc.page.sections", r, doc([s(1), s(2, start_number=10)]), {"pages": 3, "doc": {"label_strings": ["1", "10", "11"]}}))
    out.append(dcase("sections/start-number-below-one-counts-as-one", "layoutdoc.page.sections", r + [f"{XD}: A value below 1 counts as 1"], doc([s(1), s(2, start_number=0)]),
                     {"pages": 3, "doc": {"label_strings": ["1", "1", "2"]}}))
    out.append(dcase("sections/prefix", "layoutdoc.page.sections", r, doc([s(2), s(2, label_prefix="A-", start_number=1)]), {"pages": 4, "doc": {"label_strings": ["1", "2", "A-1", "A-2"]}, "model": {"pages": [{"label_prefix": None}, {"label_prefix": "A-"}]}}))
    out.append(dcase("sections/prefix-and-style", "layoutdoc.page.sections", r, doc([s(3, label_prefix="App-", number_style="upper_letters", start_number=1)]), {"pages": 3, "doc": {"label_strings": ["App-A", "App-B", "App-C"]}}))
    for style, labs in (("lower_letters", ["a", "b", "c"]), ("upper_letters", ["A", "B", "C"]), ("lower_roman", ["i", "ii", "iii"]), ("upper_roman", ["I", "II", "III"])):
        out.append(dcase(f"sections/style-{style.replace('_', '-')}", "layoutdoc.page.sections", r, doc([s(3, number_style=style, start_number=1)]), {"pages": 3, "doc": {"label_strings": labs}}))
    out.append(dcase("sections/arabic-style-is-the-default", "layoutdoc.page.sections", r, doc([s(2, number_style="arabic", start_number=1)]), {"pages": 2, "doc": {"label_strings": ["1", "2"]}, "model": {"pages": [{"number_style": "Arabic"}]}}))
    out.append(dcase("sections/letters-run-on-after-z", "layoutdoc.page.sections", r + ["ISO 32000-2 12.4.2 Table 159: a to z for the first 26 pages, then aa to zz for the next 26, and so on (the letter repeats)"], doc([s(28, number_style="lower_letters", start_number=1)]),
                     {"pages": 28, "doc": {"label_strings": [chr(97 + i) for i in range(26)] + ["aa", "bb"]}}))
    out.append(dcase("sections/each-section-has-its-own-header-and-size", "layoutdoc.page.sections", r,
                     doc([pg(T("one"), 100, 60, 10, header=T("S1")), pg(T("two"), 150, 80, 10, header=T("S2"))]),
                     {"pages": 2, "checks": [text("S1", 10, 18, page=0), text("S2", 10, 18, page=1)], "doc": {"boxes": {"0": {"MediaBox": [0, 0, 100, 60]}, "1": {"MediaBox": [0, 0, 150, 80]}}}}))
    out.append(dcase("sections/blank-section-is-one-page", "layoutdoc.page.sections", r, doc([s(1), pg(None, 100, 60, 0), s(1)]), {"pages": 3, "checks": [text("p1", 0, 8, page=0), text("p1", 0, 8, page=2)]}))
    return out


# -- print geometry --------------------------------------------------------------------------------------------------

def print_cases():
    out = []
    r = [f"{XD}: PrintSetup: the page size is the trim size; the trim box is the page size, the bleed box is the trim box grown by Bleed and the media box is the bleed box grown by Slug; content is laid out exactly as without print geometry (ISO 32000-2 14.11.2)"]
    W, H, m = 100, 80, 10
    content = lambda: T("ab", 10, 1.0)

    def geo(bl, sl):
        """Boxes (y up) for per-side bleed and slug given as (left, bottom, right, top) and the baseline of the text."""
        tx, ty = bl[0] + sl[0], bl[1] + sl[1]
        mw, mh = tx + W + bl[2] + sl[2], ty + H + bl[3] + sl[3]
        boxes = {"MediaBox": [0, 0, mw, mh], "BleedBox": [sl[0], sl[1], tx + W + bl[2], ty + H + bl[3]], "TrimBox": [tx, ty, tx + W, ty + H]}
        return boxes, text("ab", tx + m, mh - (ty + H) + m + 8)

    def pcase(path, setup_doc=None, setup_page=None, rows="layoutdoc.page.print", bl=(0, 0, 0, 0), sl=(0, 0, 0, 0), extra=None, content_=None, refs=r):
        boxes, t = geo(bl, sl)
        p = pg(content_ or content(), W, H, m, **({"print": setup_page} if setup_page is not None else {}))
        d = doc([p], **({"print": setup_doc} if setup_doc is not None else {}))
        e = {"pages": 1, "checks": [t], "doc": {"boxes": {"0": boxes}}}
        if extra:
            e.update(extra)
        return dcase(f"print/{path}", rows, refs, d, e)

    out.append(pcase("document-bleed-and-slug", setup_doc={"bleed": 9, "slug": 18}, bl=(9,) * 4, sl=(18,) * 4, extra={"model": {"document": {"print": True}}}))
    out.append(pcase("composer-bleed-and-slug-numbers", setup_doc=[9, 18], bl=(9,) * 4, sl=(18,) * 4))
    out.append(pcase("section-print-replaces-the-documents", setup_doc={"bleed": 9, "slug": 18}, setup_page={"bleed": 3}, bl=(3,) * 4, sl=(0,) * 4, extra={"model": {"pages": [{"print": True}]}}))
    out.append(pcase("section-without-print-takes-the-documents", setup_doc={"bleed": 4, "slug": 6}, bl=(4,) * 4, sl=(6,) * 4))
    out.append(pcase("bleed-only", setup_doc={"bleed": 9}, bl=(9,) * 4))
    out.append(pcase("slug-only", setup_doc={"slug": 12}, sl=(12,) * 4))
    out.append(pcase("no-print-media-box-is-the-page-size", bl=(0,) * 4, extra={"doc": {"boxes": {"0": {"MediaBox": [0, 0, W, H], "TrimBox": None, "BleedBox": None, "CropBox": None}}}}))
    out.append(pcase("per-side-bleed-and-slug", setup_doc={"bleed_sides": [1, 2, 3, 4], "slug_sides": [5, 6, 7, 8]}, bl=(1, 2, 3, 4), sl=(5, 6, 7, 8)))
    out.append(pcase("per-side-replaces-the-uniform-value", setup_doc={"bleed": 20, "slug": 20, "bleed_sides": [1, 2, 3, 4], "slug_sides": [5, 6, 7, 8]}, bl=(1, 2, 3, 4), sl=(5, 6, 7, 8)))
    out.append(pcase("per-side-composer-overload", setup_doc=[[1, 2, 3, 4], [5, 6, 7, 8], {"crop_marks": False, "registration_marks": False}], bl=(1, 2, 3, 4), sl=(5, 6, 7, 8)))
    out.append(pcase("equal-sides-are-the-uniform-setup", setup_doc={"bleed_sides": [9, 9, 9, 9], "slug_sides": [18, 18, 18, 18]}, bl=(9,) * 4, sl=(18,) * 4))
    out.append(pcase("section-composer-overload", setup_page=[9, 18, {"crop_marks": False, "registration_marks": False}], bl=(9,) * 4, sl=(18,) * 4))
    # Explicit boxes are in points from the trim box's lower-left corner, y up.
    tx = ty = 27
    out.append(pcase("explicit-crop-box", setup_doc={"bleed": 9, "slug": 18, "crop_box": [-5, -5, 105, 85]}, bl=(9,) * 4, sl=(18,) * 4,
                     extra={"checks": [], "invariants": False, "doc": {"boxes": {"0": {"CropBox": [tx - 5, ty - 5, tx + 105, ty + 85], "TrimBox": [tx, ty, tx + W, ty + H], "BleedBox": [18, 18, 27 + 100 + 9, 27 + 80 + 9], "MediaBox": [0, 0, 154, 134]}}}}))
    out.append(pcase("explicit-art-box", setup_doc={"bleed": 9, "slug": 18, "art_box": [10, 10, 90, 70]}, bl=(9,) * 4, sl=(18,) * 4,
                     extra={"doc": {"boxes": {"0": {"ArtBox": [tx + 10, ty + 10, tx + 90, ty + 70], "CropBox": None}}}}))
    out.append(pcase("negative-crop-origin-reaches-into-the-bleed", setup_doc={"bleed": 9, "slug": 18, "crop_box": [-9, -9, 109, 89]}, bl=(9,) * 4, sl=(18,) * 4,
                     extra={"checks": [], "invariants": False, "doc": {"boxes": {"0": {"CropBox": [18, 18, 136, 116]}}}}))
    # Box colour guides: /BoxColorInfo (ISO 32000-2 14.11.2.2).
    guide = {"red": 1, "green": 0.5, "blue": 0, "line_width": 2, "style": "dashed", "dash": [4, 2]}
    want = {"C": [1, 0.5, 0], "W": 2, "S": "/D", "D": [4, 2]}
    for box, key in (("crop_box_color", "CropBox"), ("bleed_box_color", "BleedBox"), ("trim_box_color", "TrimBox"), ("art_box_color", "ArtBox")):
        out.append(pcase(f"{box.replace('_', '-')}", setup_doc={"bleed": 9, "slug": 18, box: guide}, bl=(9,) * 4, sl=(18,) * 4, extra={"doc": {"page_dicts": {"0": {"BoxColorInfo": {key: want}}}}}))
    out.append(pcase("box-colour-defaults", setup_doc={"bleed": 9, "slug": 18, "trim_box_color": {"red": 0, "green": 0, "blue": 1}}, bl=(9,) * 4, sl=(18,) * 4,
                     extra={"doc": {"page_dicts": {"0": {"BoxColorInfo": {"TrimBox": {"C": [0, 0, 1]}}}}}}))
    # Bleed backgrounds run into the bleed.
    GREY = "#808080"
    # A Box with no child has no height of its own, so the area a background is laid out against is shown by two 10 pt squares: one in the
    # top-left corner and one in the bottom-right corner (a primary layer takes the whole area and aligns its child).
    bgnode = corner_pair(GREY)

    def bgcase(path, setup, box):
        x0, y0, x1, y1 = box
        return dcase(f"print/{path}", "layoutdoc.page.print", r, doc([pg(content(), W, H, m, background=bgnode, print=setup)]),
                     {"pages": 1, "checks": [{"fill": {"bbox": [x0, y0, x0 + 10, y0 + 10], "color": GREY, "artifact": True}}, {"fill": {"bbox": [x1 - 10, y1 - 10, x1, y1], "color": GREY, "artifact": True}}], "overlap_ok": True})
    out.append(bgcase("background-bleeds-by-default", {"bleed": 9, "slug": 18}, [18, 18, 136, 116]))
    out.append(bgcase("background-stays-on-the-trim-size-when-asked", {"bleed": 9, "slug": 18, "bleed_background": False}, [27, 27, 127, 107]))
    out.append(bgcase("background-without-bleed-covers-the-trim-size", {"slug": 18}, [18, 18, 118, 98]))
    out.append(bgcase("background-bleeds-per-side", {"bleed_sides": [1, 2, 3, 4], "slug_sides": [5, 6, 7, 8]}, [5, 8, 109, 94]))
    # Printer's marks lie in the slug, outside the bleed box.
    mk = {"crop_marks": True, "registration_marks": True}
    marks = lambda tag, **kw: {"trim": [27, 27, 127, 107], "bleed": [18, 18, 136, 116], "media": [0, 0, 154, 134], "offset": 3, "length": 14, "registration_size": 10, **kw}
    out.append(dcase("print/marks-both-kinds", "layoutdoc.page.print", r + [f"{XD}: PdfPrinterMarks: crop marks are a horizontal and a vertical line at each trim corner, reaching away from the page, registration marks a circle with a cross hair at the middle of each side; all outside the bleed box with a gap of Offset"],
                     doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 36, "marks": mk})]),
                     {"pages": 1, "checks": [text("ab", 37 + 18, 45 + 18)], "invariants": False,
                      "doc": {"marks": {"trim": [45, 45, 145, 125], "bleed": [36, 36, 154, 134], "media": [0, 0, 190, 170], "offset": 3, "length": 14, "cross": 15, "circle": 10, "crop": True, "registration": True}}}))
    out.append(dcase("print/marks-crop-only", "layoutdoc.page.print", r, doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 36, "marks": {"crop_marks": True, "registration_marks": False}})]),
                     {"pages": 1, "checks": [text("ab", 37 + 18, 45 + 18)], "invariants": False,
                      "doc": {"marks": {"trim": [45, 45, 145, 125], "bleed": [36, 36, 154, 134], "media": [0, 0, 190, 170], "offset": 3, "length": 14, "cross": 15, "circle": 10, "crop": True, "registration": False}}}))
    out.append(dcase("print/marks-registration-only", "layoutdoc.page.print", r, doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 36, "marks": {"crop_marks": False, "registration_marks": True}})]),
                     {"pages": 1, "checks": [text("ab", 37 + 18, 45 + 18)], "invariants": False,
                      "doc": {"marks": {"trim": [45, 45, 145, 125], "bleed": [36, 36, 154, 134], "media": [0, 0, 190, 170], "offset": 3, "length": 14, "cross": 15, "circle": 10, "crop": False, "registration": True}}}))
    out.append(dcase("print/marks-custom-sizes", "layoutdoc.page.print", r, doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 36, "marks": {"crop_marks": True, "registration_marks": True, "length": 8, "offset": 5, "registration_size": 6, "line_width": 0.5}})]),
                     {"pages": 1, "invariants": False, "checks": [text("ab", 55, 63)],
                      "doc": {"marks": {"trim": [45, 45, 145, 125], "bleed": [36, 36, 154, 134], "media": [0, 0, 190, 170], "offset": 5, "length": 8, "cross": 9, "circle": 6, "crop": True, "registration": True}}}))
    out.append(dcase("print/marks-composer-overload", "layoutdoc.page.print", r, doc([pg(content(), W, H, m)], print=[9, 36, mk]),
                     {"pages": 1, "invariants": False, "checks": [text("ab", 55, 63)],
                      "doc": {"marks": {"trim": [45, 45, 145, 125], "bleed": [36, 36, 154, 134], "media": [0, 0, 190, 170], "offset": 3, "length": 14, "cross": 15, "circle": 10, "crop": True, "registration": True}}}))
    out.append(dcase("print/no-marks-draws-nothing-in-the-slug", "layoutdoc.page.print", r, doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 36})]),
                     {"pages": 1, "invariants": False, "checks": [text("ab", 55, 63)], "doc": {"marks": {"none": True, "bleed": [36, 36, 154, 134], "media": [0, 0, 190, 170]}}}))
    out.append(dcase("print/marks-need-a-slug", "layoutdoc.page.print", r + [f"{XD}: A slug smaller than MinimumSlug on any side is refused with an ArgumentException when the document is laid out"],
                     doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 4, "marks": mk})]), {"refused": {"kind": "argument"}}))
    # MinimumSlug = gap + the longest mark + half the line width = 3 + 15 + 0.125 = 18.125 with the defaults; exactly that much is accepted.
    ms = 18.125
    t0 = 9 + ms
    exact = {"trim": [t0, t0, t0 + 100, t0 + 80], "bleed": [ms, ms, t0 + 109, t0 + 89], "media": [0, 0, 2 * ms + 118, 2 * ms + 98], "offset": 3, "length": 14, "cross": 15, "circle": 10, "crop": True, "registration": True}
    out.append(dcase("print/marks-fit-the-minimum-slug-exactly", "layoutdoc.page.print", r + [f"{XD}: PdfPrinterMarks.MinimumSlug is the gap, the longest mark and half the line width, 18.125 pt with the defaults"],
                     doc([pg(content(), W, H, m, print={"bleed": 9, "slug": ms, "marks": mk})]), {"pages": 1, "invariants": False, "checks": [], "doc": {"marks": exact}}))
    out.append(dcase("print/marks-just-below-the-minimum-slug-are-refused", "layoutdoc.page.print", r, doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 18.12, "marks": mk})]), {"refused": {"kind": "argument"}}))
    out.append(dcase("print/crop-marks-need-less-slug", "layoutdoc.page.print", r + [f"{XD}: a mark kind that is switched off needs no room: crop marks alone need the gap, the crop mark length and half the line width, 17.125 pt"],
                     doc([pg(content(), W, H, m, print={"bleed": 9, "slug": 17.125, "marks": {"crop_marks": True, "registration_marks": False}})]),
                     {"pages": 1, "invariants": False, "checks": [], "doc": {"marks": {**exact, "trim": [9 + 17.125] * 2 + [9 + 17.125 + 100, 9 + 17.125 + 80], "bleed": [17.125, 17.125, 9 + 17.125 + 109, 9 + 17.125 + 89], "media": [0, 0, 2 * 17.125 + 118, 2 * 17.125 + 98], "registration": False}}}))
    out.append(dcase("print/marks-need-a-slug-on-every-side", "layoutdoc.page.print", r, doc([pg(content(), W, H, m, print={"bleed": 9, "slug_sides": [36, 36, 36, 2], "marks": mk})]), {"refused": {"kind": "argument"}}))
    return out


# -- units, colours --------------------------------------------------------------------------------------------------

def unit_cases():
    out = []
    r = [f"{XD}: Units converts millimetres, centimetres and inches to points (72 points to the inch, 25.4 mm to the inch)"]
    box = lambda w, color="#808080": N(box={}, decorate=[("width", w), ("height", 10), ("background", color)])
    for name, w, v in (("mm", {"mm": 10}, 10 * MM), ("cm", {"cm": 2}, 20 * MM), ("inch", {"inch": 1}, 72), ("mm-fraction", {"mm": 2.5}, 2.5 * MM), ("inch-fraction", {"inch": 0.5}, 36),
                       ("cm-fraction", {"cm": 0.5}, 5 * MM), ("zero", {"mm": 0}, 0), ("large", {"cm": 21}, 210 * MM)):
        if name in ("zero",):
            continue
        out.append(dcase(f"units/{name}", "layoutdoc.units", r, one(COL(box(w)), w=700), {"pages": 1, "checks": [fill((0, 0, v, 10), "#808080")]}))
    out.append(dcase("units/page-size-in-millimetres", "layoutdoc.units", r, doc([{"size": [{"mm": 100}, {"mm": 150}], "margin": 0, "content": T("x")}]),
                     {"pages": 1, "doc": {"boxes": {"0": {"MediaBox": [0, 0, 100 * MM, 150 * MM]}}}}))
    out.append(dcase("units/margin-in-centimetres", "layoutdoc.units", r, doc([{"size": [200, 100], "margin": {"cm": 1}, "content": T("ab")}]), {"pages": 1, "checks": [text("ab", 10 * MM, 10 * MM + 8)]}))
    out.append(dcase("units/a-letter-page-is-8-5-by-11-inches", "layoutdoc.units", r, doc([{"size": [{"inch": 8.5}, {"inch": 11}], "margin": 0, "content": T("x")}]), {"pages": 1, "doc": {"boxes": {"0": {"MediaBox": [0, 0, 612, 792]}}}}))
    out.append(dcase("units/ten-millimetres-equal-one-centimetre", "layoutdoc.units", r, one(COL(box({"mm": 10}), box({"cm": 1}, "#ff0000")), w=700),
                     {"pages": 1, "checks": [fill((0, 0, 10 * MM, 10), "#808080"), fill((0, 10, 10 * MM, 20), "#ff0000")]}))
    return out


def color_cases():
    out = []
    r = [f"{XD}: LayoutColor is DeviceRGB with components 0..1; FromBytes takes 8-bit components, Grey a level (clamped to 0..1), FromHex #RRGGBB, RRGGBB, #RGB or RGB; Colors names Black, White, Red #FF0000, Green #00A000, Blue #0000FF, Yellow #FFE000, Orange #FF8000, Grey #808080, LightGrey #D9D9D9, DarkGrey #404040"]
    box = lambda c: T("", 10, 1.0, decorate=[("width", 20), ("height", 10), ("background", c)])
    forms = [("hex-with-hash", "#336699", "#336699"), ("hex-without-hash", "336699", "#336699"), ("hex-short-with-hash", "#369", "#336699"), ("hex-short-without-hash", "369", "#336699"),
             ("hex-upper-case", "#AABBCC", "#aabbcc"), ("rgb-components", {"rgb": [0.2, 0.4, 0.6]}, "#336699"), ("bytes", {"bytes": [51, 102, 153]}, "#336699"),
             ("grey-level", {"gray": 0.2}, "#333333"), ("grey-zero-is-black", {"gray": 0}, "#000000"), ("grey-one-is-white", {"gray": 1}, "#ffffff"),
             ("grey-above-one-is-clamped", {"gray": 1.5}, "#ffffff"), ("grey-below-zero-is-clamped", {"gray": -1}, "#000000")]
    for name, c, hexv in forms:
        out.append(dcase(f"colors/{name}", "layoutdoc.colors", r, one(box(c)), {"pages": 1, "checks": [fill((0, 0, 20, 10), hexv)]}))
    named = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#00a000", "blue": "#0000ff", "yellow": "#ffe000", "orange": "#ff8000", "grey": "#808080", "light_grey": "#d9d9d9", "dark_grey": "#404040"}
    for n, hexv in named.items():
        out.append(dcase(f"colors/named-{n.replace('_', '-')}", "layoutdoc.colors", r, one(box(n)), {"pages": 1, "checks": [fill((0, 0, 20, 10), hexv)]}))
    out.append(dcase("colors/text-colour", "layoutdoc.colors", r, one(T("ab", 10, 1.0, ["font_color", "#336699"])), {"pages": 1, "checks": [text("ab", 0, 8, color="#336699")]}))
    out.append(dcase("colors/border-colour", "layoutdoc.colors", r, one(N(box={}, decorate=[("width", 20), ("height", 10), ("border", 2, {"bytes": [255, 0, 0]})])),
                     {"pages": 1, "checks": [{"stroke": {"stroke_color": "#ff0000", "count": 4}} if False else {"ink": {"color": "#ff0000", "rects": [[0, 0, 20, 2], [0, 8, 20, 10], [0, 2, 2, 8], [18, 2, 20, 8]]}}]}))
    cf = fonts_with({"input": "color", "family": "Kit Color"})
    colour = lambda c1, c2: [text("A", 0, 16, run=True, color=c1), text("", 0, 16, run=True, color=c2)]
    pal = lambda name, fmt, c1, c2: dcase(f"colors/palette-{name}", "layoutdoc.colors", r + [f"{XD}: ColorPalette: Default is palette 0, Light and Dark the first palette the font tags for a light or dark background (palette 0 when none is), FromIndex the palette with that index (a font with fewer palettes uses palette 0)"],
                                          one(T("A", 20, 1.0, ["font_family", "Kit Color"], *fmt), fonts=cf), {"pages": 1, "checks": colour(c1, c2), "overlap_ok": True}, inputs=MONO + ("color",))
    out.append(pal("default", [["palette", "default"]], "#ff0000", "#00ff00"))
    out.append(pal("dark", [["palette", "dark"]], "#0000ff", "#ffff00"))
    out.append(pal("light-without-a-tagged-palette-is-the-default", [["palette", "light"]], "#ff0000", "#00ff00"))
    out.append(pal("index-zero", [["palette", {"index": 0}]], "#ff0000", "#00ff00"))
    out.append(pal("index-one", [["palette", {"index": 1}]], "#0000ff", "#ffff00"))
    out.append(pal("index-beyond-the-font-is-palette-zero", [["palette", {"index": 9}]], "#ff0000", "#00ff00"))
    out.append(dcase("colors/palette-negative-index-is-refused", "layoutdoc.colors", r, one(T("A", 20, 1.0, ["font_family", "Kit Color"], ["palette", {"index": -1}]), fonts=cf), {"refused": {"kind": "argument"}}, inputs=MONO + ("color",)))
    out.append(dcase("colors/palette-index-above-65535-is-refused", "layoutdoc.colors", r, one(T("A", 20, 1.0, ["font_family", "Kit Color"], ["palette", {"index": 65536}]), fonts=cf), {"refused": {"kind": "argument"}}, inputs=MONO + ("color",)))
    out.append(dcase("colors/bad-hex-is-refused", "layoutdoc.colors", r + ["LayoutColor.FromHex: the text is not one of those forms"], one(box("#12345")), {"refused": {"kind": "argument"}}))
    return out


# -- save routes, determinism, streaming -------------------------------------------------------------------------------

def save_cases():
    out = []
    r = [f"{XD}: Save(stream, PdfSaveOptions) lays the document out and saves it through the core library, for encryption, PDF/A and object streams, which the streaming writer does not offer; PdfDocumentWriterOptions set compression, the document id, the cross-reference format and the version"]
    titled = lambda **kw: doc([pg(COL(T("Hello"), T("world")), 200, 100, 10)], title="Archive copy", language="en", **kw)
    chk = [text("Hello", 10, 18), text("world", 10, 28)]
    out.append(dcase("save/pdfa-2b", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "verapdf": "2b", "doc": {"xmp": {"dc:title": "Archive copy"}}}, save={"pdf_a": {"part": "part2", "conformance": "b"}}))
    out.append(dcase("save/pdfa-2u", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "verapdf": "2u"}, save={"pdf_a": {"part": "part2", "conformance": "u"}}))
    out.append(dcase("save/pdfa-3b", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "verapdf": "3b"}, save={"pdf_a": {"part": "part3", "conformance": "b"}}))
    out.append(dcase("save/pdfa-3u", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "verapdf": "3u"}, save={"pdf_a": {"part": "part3", "conformance": "u"}}))
    out.append(dcase("save/pdfua-1", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "verapdf": "ua1", "doc": {"catalog": {"Lang": "en", "ViewerPreferences": {"DisplayDocTitle": True}}}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("save/object-streams", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"object_streams": True, "xref": "stream"}}, save={"use_object_streams": True}))
    out.append(dcase("save/no-object-streams", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"object_streams": False, "xref": "table"}}, save={"use_object_streams": False, "xref_format": "table"}))
    out.append(dcase("save/xref-stream", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"xref": "stream"}}, save={"xref_format": "stream"}))
    # CompressStreams leaves a stream alone when Flate would not shrink it (writing.md), so the page needs enough repeated drawing to shrink.
    longer = doc([pg(COL(*[T("Hello world") for _ in range(8)]), 200, 120, 10)], title="Archive copy", language="en")
    out.append(dcase("save/compression-on", "layoutdoc.output.save", r, longer, {"pages": 1, "checks": [text("Hello world", 10, 18 + 10 * i) for i in range(8)], "doc": {"stream_filter": "FlateDecode"}}, save={"compress_streams": True}))
    out.append(dcase("save/document-id", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"id": "0f0e0d0c0b0a09080706050403020100"}}, save={"document_id": "0f0e0d0c0b0a09080706050403020100"}))
    out.append(dcase("save/minimum-version", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"version": "1.7"}}, save={"minimum_version": "1.7"}))
    # ISO 32000-2 7.6.3 (Table 21) and 7.6.4: the revision, key length and stream cipher each cipher names; qpdf reports them.
    for cipher, enc in (("rc4", {"R": 3, "V": 2, "bits": 128}), ("aes128", {"R": 4, "V": 4, "bits": 128, "streammethod": "AESv2", "stringmethod": "AESv2"}),
                        ("aes256", {"R": 6, "V": 5, "bits": 256, "streammethod": "AESv3", "stringmethod": "AESv3"})):
        out.append(dcase(f"save/encryption-{cipher}", "layoutdoc.output.save", r + (["writing.md: RC4 is not offered for new files, only by keeping an RC4 file"] if cipher == "rc4" else []), titled(),
                         {"pages": 1, "checks": chk, "password": "open", "encryption": {**enc, "opens_with": ["open"], "refuses": ["wrong"]}, "invariants": True},
                         save={"encryption": "set", "new_encryption": {"user_password": "open", "owner_password": "owner", "cipher": cipher}}))
    out.append(dcase("save/encryption-needs-the-password", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "password": "open", "encryption": {"opens_with": ["open"], "refuses": ["nope", ""]}},
                     save={"encryption": "set", "new_encryption": {"user_password": "open", "cipher": "aes128"}}))
    # Table 22: bit 3 is printing; with only that permission /P is the reserved bits (7, 8 and 13 to 32) plus bit 3, and the other rights stay off.
    perm_p = (0xFFFFF0C0 | 0x4) - 2**32
    out.append(dcase("save/encryption-permissions", "layoutdoc.output.save", r, titled(),
                     {"pages": 1, "checks": chk, "password": "open", "encryption": {"R": 4, "P": perm_p, "capabilities": {"printlow": True, "printhigh": False, "modifyother": False, "extract": False, "modifyannotations": False, "modifyforms": False}}},
                     save={"encryption": "set", "new_encryption": {"user_password": "open", "owner_password": "o", "cipher": "aes128", "permissions": ["print"]}}))
    out.append(dcase("save/to-a-pdf-document-then-save", "layoutdoc.output.save", r + [f"{XD}: ToPdfDocument returns the file as an editable PdfDocument (encryption, PDF/A, object streams, signing and page operations)"], titled(),
                     {"pages": 1, "checks": chk, "verapdf": "2b"}, output="pdf_document_save", save={"pdf_a": {"part": "part2", "conformance": "b"}}))
    out.append(dcase("save/pdfa-and-object-streams", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "verapdf": "2b", "doc": {"object_streams": True}}, save={"pdf_a": {"part": "part2", "conformance": "b"}, "use_object_streams": True}))
    # Writer options of the streaming route.
    out.append(dcase("save/writer-compression-on", "layoutdoc.output.save", r, longer, {"pages": 1, "checks": [text("Hello world", 10, 18 + 10 * i) for i in range(8)], "doc": {"stream_filter": "FlateDecode"}}, writer={"compress_streams": True}))
    out.append(dcase("save/writer-compression-off", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"stream_filter": "none"}}, writer={"compress_streams": False}))
    out.append(dcase("save/writer-document-id", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"id": "0102030405060708090a0b0c0d0e0f10"}}, writer={"document_id": "0102030405060708090a0b0c0d0e0f10"}))
    out.append(dcase("save/writer-xref-table", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"xref": "table"}}, writer={"xref_format": "table"}))
    out.append(dcase("save/writer-xref-stream", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"xref": "stream"}}, writer={"xref_format": "stream"}))
    out.append(dcase("save/writer-version", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"version": "1.6"}}, writer={"version": "1.6"}))
    out.append(dcase("save/writer-viewer-preferences-win", "layoutdoc.output.save", r + [f"{XD}: ViewerPreferences: a ViewerPreferences passed to a save takes precedence"], titled(viewer_preferences={"num_copies": 2}),
                     {"pages": 1, "checks": chk, "doc": {"catalog": {"ViewerPreferences": {"NumCopies": 5}}}}, writer={"viewer_preferences": {"num_copies": 5}}))
    out.append(dcase("save/writer-language-for-render-writer", "layoutdoc.output.save", r, titled(), {"pages": 1, "checks": chk, "doc": {"catalog": {"Lang": "fr"}}}, output="render_writer", writer={"language": "fr", "display_document_title": True}))
    return out


def determinism_cases():
    out = []
    r = [f"{DR}: two runs give the same bytes (use a fixed PdfDocumentWriterOptions.DocumentId); {XD}: system fonts are never used; no clock"]
    rich = doc([pg(COL(T("Title", 14, 1.0, decorate=[("heading", 1)]), T("alpha beta gamma delta", 10, 1.0, decorate=[("width", 60)]),
                       N(table={"columns": [{"constant": 40}, {"relative": 1}], "rows": [{"cells": [T("a"), T("b")]}]})), 150, 150, 10, header=T("H"), footer=T("F"))],
               title="Report", author="Me", language="en")
    out.append(dcase("deterministic/identical-bytes-with-a-fixed-id", "layoutdoc.output.deterministic", r, rich, {"pages": 1, "checks": [text("Title", 10, 10 + 11.2 + 8) if False else {"once": {"tokens": ["Title"]}}], "doc": {"id": "0102030405060708090a0b0c0d0e0f10"}}))
    out.append(dcase("deterministic/a-different-id-changes-the-bytes", "layoutdoc.output.deterministic", r, rich, {"pages": 1, "other_id": {"differs": True}, "doc": {"id": "0102030405060708090a0b0c0d0e0f10"}}, other_id="ffffffffffffffffffffffffffffffff"))
    out.append(dcase("deterministic/no-clock-in-the-information-dictionary", "layoutdoc.output.deterministic", r, rich, {"pages": 1, "doc": {"no_dates": True}}))
    out.append(dcase("deterministic/no-clock-in-a-pdfa-save", "layoutdoc.output.deterministic", r, rich, {"pages": 1, "doc": {"no_dates": True}}, save={"pdf_a": {"part": "part2", "conformance": "b"}}))
    out.append(dcase("deterministic/identical-bytes-in-a-pdfa-save", "layoutdoc.output.deterministic", r, rich, {"pages": 1, "verapdf": "2b"}, save={"pdf_a": {"part": "part2", "conformance": "b"}, "document_id": "0102030405060708090a0b0c0d0e0f10"}))
    out.append(dcase("deterministic/identical-bytes-with-object-streams", "layoutdoc.output.deterministic", r, rich, {"pages": 1}, save={"use_object_streams": True, "document_id": "0102030405060708090a0b0c0d0e0f10"}))
    for route in ("stream", "path", "pdf_document", "render_writer"):
        out.append(dcase(f"deterministic/route-{route.replace('_', '-')}", "layoutdoc.output.deterministic", r, rich, {"pages": 1}, output=route))
    return out


def stream_cases():
    out = []
    r = [f"{XD}: Render(PdfDocumentWriter) lays the document out and writes each page to the writer as soon as it is laid out, so memory does not grow with the page count beyond the writer's own bookkeeping; {DR}, Output: each page is committed when laid out"]
    # Each page holds a probe and a dozen distinct lines, so a page is a few hundred bytes and the whole file well over a megabyte of
    # writes at 300 pages: a writer that kept everything until the end would show zero bytes on the stream at every page.
    n = 300
    # The default size and line height are used (a dozen lines fit a 400 pt page whatever they are), which keeps the case file small.
    page = lambda i: COL(N(probe={"height": 10}), *[N(text={"content": f"p{i} line {j} " + "abcdefghij"[(i + j) % 10] * 7}) for j in range(12)])
    items = []
    for i in range(n):
        items += [page(i)] + ([BR()] if i < n - 1 else [])
    big = doc([pg(COL(*items), 200, 400, 5)], options={"tagged": False})
    out.append(dcase("streaming/pages-are-written-as-they-are-laid-out", "layoutdoc.output.streaming", r, big, {"pages": n, "probe": {"pages": n, "from_page": n * 9 // 10, "min_ratio": 0.5}, "invariants": False}, output="stream"))
    out.append(dcase("streaming/pages-are-written-as-they-are-laid-out-tagged", "layoutdoc.output.streaming", r, doc([pg(COL(*items), 200, 400, 5)]), {"pages": n, "probe": {"pages": n, "from_page": n * 9 // 10, "min_ratio": 0.3}, "invariants": False}, output="stream"))
    return out


# -- diagnostics and errors ------------------------------------------------------------------------------------------

def diag_cases():
    out = []
    r = [f"{XD}: LayoutDiagnostic is a note recorded while laying out: the element path where it happened and what happened; {DR}, Pagination core: KeepTogether moves a child that would split to the next page, a child taller than a page splits anyway and a LayoutDiagnostic is recorded"]
    lines = lambda n: COL(*[T(f"l{i}") for i in range(1, n + 1)], decorate=[("keep_together",)])
    # Page 60 with margin 10 holds four 10 pt lines. "a" takes page 0; the 14-line column is moved to page 1 and then splits: 4 + 4 + 4 + 2 lines.
    out.append(dcase("diagnostics/keep-together-taller-than-a-page", "layoutdoc.diagnostics", r, doc([pg(COL(T("a"), lines(14)), 100, 60, 10)]),
                     {"pages": 5, "diagnostics": {"expect": [{"path_prefix": "Page[1] > Content > Column > Item 1"}]}, "invariants": False}))
    out.append(dcase("diagnostics/none-when-keep-together-fits", "layoutdoc.diagnostics", r, doc([pg(COL(T("a"), lines(3)), 100, 60, 10)]), {"pages": 1, "diagnostics": {"none": True}}))
    out.append(dcase("diagnostics/none-for-a-plain-document", "layoutdoc.diagnostics", r, hello(), {"pages": 1, "diagnostics": {"none": True}}))
    # Fourteen lines on its own: 4 + 4 + 4 + 2 over four pages.
    out.append(dcase("diagnostics/the-path-names-the-page-and-the-slot", "layoutdoc.diagnostics", r, doc([pg(lines(14), 100, 60, 10)]),
                     {"pages": 4, "diagnostics": {"expect": [{"path_prefix": "Page[0] > Content"}]}, "invariants": False}))
    out.append(dcase("diagnostics/a-settled-table-of-contents-adds-none", "layoutdoc.diagnostics", r + [f"{DR}, Table of contents: at most six runs, with a note if they do not settle"], doc([pg(COL(T("Contents"), N(toc_doc={}), BR(), T("One", 10, 1.0, decorate=[("heading", 1)])), 100, 100, 10)], options={}),
                     {"pages": 2, "diagnostics": {"none": True}, "invariants": False}))
    return out


def error_cases():
    out = []
    r = [f"{XD}: PdfLayoutException: an element cannot be placed, it does not fit even at the top of an empty page; the message and properties name the element by its path (for example Page[0] > Content > Column > Item 3 > Image), the space it was offered and the space it needs"]
    tall = lambda h: T("b", 10, 1.0, decorate=[("height", h)])
    out.append(dcase("errors/element-taller-than-an-empty-page", "layoutdoc.error.layout", r, doc([pg(COL(T("a"), tall(300)), 200, 100, 10)]),
                     {"refused": {"kind": "layout", "path_prefix": "Page[1] > Content > Column > Item 1", "available": [180, 80], "requested": [180, 300]}}))
    out.append(dcase("errors/first-element-on-the-first-page", "layoutdoc.error.layout", r, doc([pg(COL(tall(300)), 200, 100, 10)]),
                     {"refused": {"kind": "layout", "path_prefix": "Page[0] > Content > Column > Item 0", "available": [180, 80], "requested": [180, 300]}}))
    out.append(dcase("errors/rotate-cannot-contain-a-page-break", "layoutdoc.error.layout", r + [f"{DR}: Rotate and Scale do not split their child: if the content would need a page break inside them, layout throws PdfLayoutException"],
                     doc([pg(COL(T("a"), N(decorate=[("rotate", 90)], column={"items": [T("b"), BR(), T("c")]})), 200, 100, 10)]),
                     {"refused": {"kind": "layout", "path_prefix": "Page[0] > Content > Column > Item 1", "available": [180, None]}}))
    out.append(dcase("errors/scale-cannot-contain-a-page-break", "layoutdoc.error.layout", r, doc([pg(COL(N(decorate=[("scale", 2)], column={"items": [T("b"), BR(), T("c")]})), 200, 100, 10)]),
                     {"refused": {"kind": "layout", "path_prefix": "Page[0] > Content > Column > Item 0"}}))
    out.append(dcase("errors/in-a-header", "layoutdoc.error.layout", r, doc([pg(T("x"), 200, 100, 10, header=tall(300))]), {"refused": {"kind": "layout", "path_prefix": "Page[0] > Header"}}))
    out.append(dcase("errors/in-a-table-cell", "layoutdoc.error.layout", r + [f"{DR}, Tables: any cell that cannot fit an empty page (Page[3] > Content > Table > Row 14 > Cell 2 > Image)"],
                     doc([pg(N(table={"columns": [{"relative": 1}], "rows": [{"cells": [tall(300)]}]}), 200, 100, 10)]), {"refused": {"kind": "layout", "path_prefix": "Page[0] > Content > Table > Row 0 > Cell 0"}}))
    out.append(dcase("errors/the-error-carries-no-partial-output", "layoutdoc.error.layout", r, doc([pg(COL(T("a"), tall(300)), 200, 100, 10)]), {"refused": {"kind": "layout"}}, output="path"))
    # A font that is not registered anywhere.
    r2 = [f"{DR}, Which package: text that resolves to no registered font, with the registry's default family missing too, throws PdfFontNotRegisteredException naming the requested family and the default; in the full package a missing default family throws InvalidOperationException as before"]
    nofont = lambda fam, default: doc([pg(T("ab", 10, 1.0, ["font_family", fam]), 200, 100, 10)], fonts={"add": [], "default_family": default})
    out.append(dcase("errors/font-not-registered", "layoutdoc.error.fontnotregistered", r2, nofont("Nope", "Nada"), {"refused": {"kind": "font_not_registered", "message_contains": ["Nope", "Nada"]}}, inputs=()))
    out.append(dcase("errors/font-not-registered-same-name", "layoutdoc.error.fontnotregistered", r2, nofont("Nope", "Nope"), {"refused": {"kind": "font_not_registered", "message_contains": ["Nope"]}}, inputs=()))
    out.append(dcase("errors/registered-default-resolves-an-unknown-family", "layoutdoc.error.fontnotregistered", r2, doc([pg(T("ab", 10, 1.0, ["font_family", "Nope"]), 200, 100, 10)]),
                     {"pages": 1, "checks": [text("ab", 10, 18, x1=22)]}))
    return out


# -- table of contents option -----------------------------------------------------------------------------------------

def toc_cases():
    out = []
    r = [f"{XD}: TableOfContents: null looks for a table in the element tree, true forces the extra runs for a table in a container the search does not know, false never makes them and a table then has no entries; {DR}, Table of contents: entries come from Heading elements, the number is the page's label"]
    tocdoc = lambda **kw: doc([pg(COL(T("Contents", 10, 1.0), N(toc_doc={}), BR(), T("Intro", 10, 1.0, decorate=[("heading", 1)]), BR(), T("Next", 10, 1.0, decorate=[("heading", 1)])), 200, 100, 10)], **kw)
    both = {"pages": 3, "invariants": False}
    out.append(dcase("toc/null-finds-the-table", "layoutdoc.options", r, tocdoc(), {**both, "doc": {"tokens": {"Intro": 2, "Next": 2}, "toc_lines": [{"page": 0, "starts": "Intro", "ends": "2"}, {"page": 0, "starts": "Next", "ends": "3"}]}, "model": {"options": {"table_of_contents": None}}}))
    out.append(dcase("toc/true-forces-the-runs", "layoutdoc.options", r, tocdoc(options={"table_of_contents": True}), {**both, "doc": {"tokens": {"Intro": 2, "Next": 2}, "toc_lines": [{"page": 0, "starts": "Intro", "ends": "2"}]}, "model": {"options": {"table_of_contents": True}}}))
    out.append(dcase("toc/false-leaves-the-table-empty", "layoutdoc.options", r, tocdoc(options={"table_of_contents": False}), {**both, "doc": {"tokens": {"Intro": 1, "Next": 1}}, "model": {"options": {"table_of_contents": False}}}))
    return out
