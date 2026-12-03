"""Cases of the `layout` suite for dynamic content (feature rows `layoutdyn.*`): page numbers, page-number text, dynamic text,
page values, accounts, markers, table of contents, bookmarks, links and anchors.

Expectations are built from the test fonts (1000 units per em, ascent 800, descent 200, advance 0.6 em regular, 0.7 bold,
0.5 italic) and from the documented arithmetic of the elements; page contents are placed so every page of the output is
known by construction.
"""

from __future__ import annotations

from decimal import Decimal

from .casegen import Spec
from .layout_common import *  # noqa: F401,F403
from .layout_common import COL, N, ROW, T, case, doc, fill, item, page, text

DREF = "onepdf-csharp docs/layout.md"
R_PN = [f"{DREF}, Pages, numbers, links: Page numbers (a total is a reserved form, right-aligned in a box of ReservedDigits digits)"]
R_PNT = [f"{DREF}, Text: PageNumberText (one line as wide as its slot, aligned by its real width, AlignEnd by default)"]
R_DYN = [f"{DREF}, Values that depend on the page: DynamicText, one line whose string comes from the page's values"]
R_ACC = [f"{DREF}, Values that depend on the page: Accumulate adds an amount on the page where the content starts"]
R_MARK = [f"{DREF}, Values that depend on the page: Marker records a text; First, Last, Current and Entering"]
R_TOC = [f"{DREF}, Table of contents: entries from Heading and TocEntry; Levels, Leader, Indent, Gap, Spacing, Style and Level"]
R_NAV = [f"{DREF}, Pagination, links, structure: Hyperlink, LinkToAnchor, Anchor and Bookmark"]

FOOT = 10          # footer and header height: one line of 10 pt text with line height 1


def mcase(*a, **kw) -> Spec:
    """A `layout` case judged by the media judge (it also reads outlines, links and structure)."""
    s = case(*a, **kw)
    s.op = "layout_media"
    return s


def BR():
    return N(page_break={})


def rich(parts, size=10, lh=1.0, *fmt, **kw):
    """A text made of spans and page numbers. A part is a string (a span) or ("current"|"total"|"section", [calls])."""
    ps = []
    for p in parts:
        if isinstance(p, str):
            ps.append({"span": p})
        else:
            ps.append({"page_number": p[0], **({"calls": [list(c) if isinstance(c, (list, tuple)) else [c] for c in p[1]]} if len(p) > 1 else {})})
    f = [["font_size", size], ["line_height", lh]] + [list(x) if isinstance(x, (list, tuple)) else [x] for x in fmt]
    return N(rich_text={"format": f, "parts": ps}, **kw)


def pnt(fmt, size=10, lh=1.0, *calls, **kw):
    c = [["font_size", size], ["line_height", lh]] + [list(x) if isinstance(x, (list, tuple)) else [x] for x in calls]
    return N(page_number_text={"format": fmt, "calls": c}, **kw)


def dyn(parts, size=10, *calls, **kw):
    c = [["font_size", size]] + [list(x) if isinstance(x, (list, tuple)) else [x] for x in calls]
    return N(dynamic_text={"parts": parts, "calls": c}, **kw)


def V(what, key=None, fmt=None, none=None):
    d = {"value": what}
    if key is not None:
        d["key"] = key
    if fmt:
        d["format"] = fmt
    if none is not None:
        d["none"] = none
    return d


def pages_n(n, body=lambda i: T(f"c{i + 1}"), **kw):
    """A page whose content fills n pages: one item per page, a page break between."""
    items = []
    for i in range(n):
        if i:
            items.append(BR())
        items.append(body(i))
    return page(COL(*items), 200, 200, 0, **kw)


def roman(n, upper=False):
    out = ""
    for v, s in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out += s
            n -= v
    return out.upper() if upper else out


def letters(n, upper=False):
    # ISO 32000-2 12.4.2: a to z, then aa to zz, then aaa to zzz.
    s = chr(ord("a") + (n - 1) % 26) * ((n - 1) // 26 + 1)
    return s.upper() if upper else s


STYLES = {"arabic": lambda n: str(n), "lower_roman": roman, "upper_roman": lambda n: roman(n, True),
          "lower_letters": letters, "upper_letters": lambda n: letters(n, True)}


def cases():
    from . import layout_barcode, layout_dyn2, layout_media
    return pagenumber_cases() + pnt_cases() + dyn_cases() + values_cases() + layout_dyn2.cases() + layout_barcode.cases() + layout_media.cases()


# -- page numbers ---------------------------------------------------------------------------------------------------

def pagenumber_cases():
    out = []
    FY = 200 - FOOT          # top of a footer line
    base = FY + 8            # its baseline

    out.append(mcase("dyn/pagenumber/current-in-text", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(3, footer=rich(["Page ", ("current",)]))]),
                     [t for i in range(3) for t in (text("Page", 0, base, page=i), text(str(i + 1), 30, base, page=i))], pages=3))
    # The number is written in the section's numbering style, and numbering may start anywhere.
    for style, fn in STYLES.items():
        for start in (1, 4):
            out.append(mcase(f"dyn/pagenumber/style-{style}-from-{start}", "layoutdyn.pagenumber", R_PN + ["ISO 32000-2 12.4.2 page labels: the styles D, r, R, a, A"],
                             doc([pages_n(3, footer=rich([("current",)]), number_style=style, start_number=start)]),
                             [text(fn(start + i), 0, base, line=True, page=i) for i in range(3)], pages=3))
    out.append(mcase("dyn/pagenumber/letters-past-z", "layoutdyn.pagenumber", R_PN + ["ISO 32000-2 12.4.2: after z the letters double (aa, bb)"],
                     doc([pages_n(4, footer=rich([("current",)]), number_style="lower_letters", start_number=25)]),
                     [text(letters(25 + i), 0, base, line=True, page=i) for i in range(4)], pages=4))
    out.append(mcase("dyn/pagenumber/numbering-continues-over-sections", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(2, footer=rich([("current",)])), pages_n(2, footer=rich([("current",)]))]),
                     [text(str(i + 1), 0, base, line=True, page=i) for i in range(4)], pages=4))
    out.append(mcase("dyn/pagenumber/start-number-restarts-a-section", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(2, footer=rich([("current",)]), number_style="lower_roman"), pages_n(2, footer=rich([("current",)]), start_number=1)]),
                     [text(x, 0, base, line=True, page=i) for i, x in enumerate(["i", "ii", "1", "2"])], pages=4))
    # Totals: the document's count in text, the section's count in the section's style.
    out.append(mcase("dyn/pagenumber/total-in-text", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(3, footer=rich(["of ", ("total",)]))]),
                     [{"text": {"contains": "of", "page": i, "baseline": base}} for i in range(3)] + [_ends_with_digit(i, "3") for i in range(3)], pages=3))
    out.append(mcase("dyn/pagenumber/section-total-in-text", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(3, footer=rich(["n=", ("current",)])), pages_n(2, footer=rich(["of ", ("section",)]), number_style="lower_roman", start_number=1)]),
                     [_ends_with_digit(3, "ii"), _ends_with_digit(4, "ii")], pages=5))
    # A number inside text that wraps and splits across pages shows the right number on each page.
    wrap_words = "aa bb cc dd ee ff gg hh ii jj"
    wrapped = N(rich_text={"format": [["font_size", 10], ["line_height", 1.0]], "parts": [{"span": "ab cd "}, {"page_number": "current", "calls": [["reserved_digits", 1]]}, {"span": " ef gh ij kl "},
                                                                                       {"page_number": "current", "calls": [["reserved_digits", 1]]}, {"span": " mn op qr st"}]},
                decorate=[("width", 36)])
    out.append(mcase("dyn/pagenumber/number-in-a-split-paragraph", "layoutdyn.pagenumber", R_PN,
                     doc([page(COL(wrapped), 200, 20, 0)]),
                     [{"text": {"text": "1", "page": 0, "run": True, "count": 1}}, {"text": {"text": "2", "page": 1, "run": True, "count": 1}}], pages=None, extra_expect={"overlap_ok": True}))

    # Element form: a total is a form whose box holds ReservedDigits digits, the number right-aligned inside it.
    def total_row(kind, digits=None, align=None, extra=None, pre="of ", footer_pages=3, **pg_kw):
        props = {"kind": kind, "size": 10, "line_spacing": 1.0}
        if digits is not None:
            props["reserved_digits"] = digits
        if align:
            props["alignment"] = align
        props.update(extra or {})
        return ROW(item(T(pre, 10)), item(N(element={"class": "PageNumber", "props": props})))

    def case_total(path, row, x0_of_digits, text_, n_pages=3, **kw):
        return mcase(f"dyn/pagenumber/{path}", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(n_pages, footer=row, **kw)]),
                     [text(text_, x0_of_digits, base, page=i) for i in range(n_pages)], pages=n_pages)

    adv = 6.0
    # "of " is the first item; a trailing space does not count towards a text's width (docs/layout.md, Pages, numbers, links), so it is 12 wide.
    P0 = 12.0
    out.append(case_total("total-reserved-default-four-digits", total_row("document_total"), P0 + 4 * adv - adv, "3"))
    out.append(case_total("total-reserved-two-digits", total_row("document_total", 2), P0 + 2 * adv - adv, "3"))
    out.append(case_total("total-reserved-six-digits", total_row("document_total", 6), P0 + 6 * adv - adv, "3"))
    out.append(case_total("total-two-digit-number-right-aligned", total_row("document_total", 3), P0 + 3 * adv - 2 * adv, "12", n_pages=12))
    # In a box wider than the form, Alignment places the form (the number stays right-aligned inside it).
    for al, x in (("start", 18), ("center", 18 + 38), ("end", 18 + 76)):
        out.append(mcase(f"dyn/pagenumber/total-alignment-{al}", "layoutdyn.pagenumber", R_PN,
                         doc([pages_n(3, footer=N(element={"class": "PageNumber", "props": {"kind": "document_total", "size": 10, "line_spacing": 1.0, "alignment": al}}, decorate=[("width", 100)]))]),
                         [text("3", x, base, page=i) for i in range(3)], pages=3))
    out.append(case_total("section-total-in-section-style", total_row("section_total", 4, "end"), P0 + 4 * adv - 3 * adv, "iii", number_style="lower_roman"))
    out.append(mcase("dyn/pagenumber/too-many-digits-are-condensed", "layoutdyn.pagenumber", R_PN + ["PageNumber: more digits than reserved are drawn condensed with a note"],
                     doc([pages_n(12, footer=total_row("document_total", 1))]),
                     [{"diagnostic": {"contains": ""}}, {"text": {"text": "12", "page": 0, "run": True}}], pages=12))
    # The current number as an element in a wider box: alignment inside the box.
    for al, x in (("start", 0), ("center", 47), ("end", 94)):
        out.append(mcase(f"dyn/pagenumber/current-alignment-{al}", "layoutdyn.pagenumber", R_PN,
                         doc([pages_n(2, footer=N(element={"class": "PageNumber", "props": {"kind": "current", "alignment": al, "size": 10, "line_spacing": 1.0}}, decorate=[("width", 100)]))]),
                         [text(str(i + 1), x, base, page=i) for i in range(2)], pages=2))
    # Style properties of the element: size, weight (bold advances 0.7 em), colour, line spacing.
    out.append(mcase("dyn/pagenumber/style-size-weight-colour", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(2, footer=ROW(item(T("of ", 10)), item(N(element={"class": "PageNumber", "props": {"kind": "document_total", "size": 14, "weight": 700, "color": "#cc0000", "reserved_digits": 3}}))))]),
                     [{"text": {"text": "2", "page": i, "run": True, "size": 14, "color": "#cc0000", "x0": P0 + 3 * 9.8 - 9.8, "font_contains": "Bold"}} for i in range(2)], pages=2))
    out.append(mcase("dyn/pagenumber/style-line-spacing", "layoutdyn.pagenumber", R_PN,
                     doc([page(COL(N(element={"class": "PageNumber", "props": {"kind": "current", "size": 10, "line_spacing": 2.0, "alignment": "start"}}), T("x", 10)), 200, 200, 0)]),
                     [{"text": {"text": "x", "page": 0, "run": True, "baseline": 28}}], pages=1))
    out.append(mcase("dyn/pagenumber/font-family", "layoutdyn.pagenumber", R_PN,
                     doc([pages_n(1, footer=N(element={"class": "PageNumber", "props": {"kind": "current", "size": 10, "font_name": "Kit Serif", "alignment": "start", "line_spacing": 1.0}}))],
                         fonts=std_fonts([{"input": "serif", "family": "Kit Serif", "weight": 400, "italic": False}])),
                     [{"text": {"text": "1", "page": 0, "run": True, "font_contains": "Serif"}}], pages=1, inputs=("mono", "mono_b", "mono_i", "mono_bi", "serif")))
    return out


def _ends_with_digit(page_idx, digits):
    """The footer line of a page ends in the given number text (a total is drawn from a form after the words)."""
    return {"text": {"page": page_idx, "contains": digits, "run": True, "baseline": 190 + 8}}


# -- PageNumberText ---------------------------------------------------------------------------------------------------

def pnt_cases():
    out = []
    base = 198
    P = lambda i, tot=3: f"{i + 1}/{tot}"  # noqa: E731
    out.append(mcase("dyn/pagenumbertext/page-and-total", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(3, footer=pnt("{page}/{total}"))]),
                     [text(P(i), 200 - 18, base, line=True, page=i) for i in range(3)], pages=3))
    for al, x in (("start", 0), ("center", 91), ("end", 182), ("left", 0), ("right", 182)):
        out.append(mcase(f"dyn/pagenumbertext/align-{al}", "layoutdyn.pagenumbertext", R_PNT,
                         doc([pages_n(2, footer=pnt("{page}/{total}", 10, 1.0, f"align_{al}"))]),
                         [text(P(i, 2), x, base, line=True, page=i) for i in range(2)], pages=2))
    out.append(mcase("dyn/pagenumbertext/rtl-mirrors-start-and-end", "layoutdyn.pagenumbertext", R_PNT + [f"{DREF}, Text: in right-to-left layouts start and end mirror while the digits keep their order"],
                     doc([pages_n(2, footer=pnt("{page}/{total}"), direction="rtl")]),
                     [text(P(i, 2), 0, base, line=True, page=i) for i in range(2)], pages=2))
    out.append(mcase("dyn/pagenumbertext/rtl-align-left-stays-left", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=pnt("{page}/{total}", 10, 1.0, "align_left"), direction="rtl")]),
                     [text("1/1", 0, base, line=True)], pages=1))
    out.append(mcase("dyn/pagenumbertext/words-around-the-placeholders", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(3, footer=pnt("Page {page} of {total}", 10, 1.0, "align_start"))]),
                     [text(f"Page {i + 1} of 3", 0, base, line=True, page=i) for i in range(3)], pages=3))
    out.append(mcase("dyn/pagenumbertext/two-digit-totals", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(12, footer=pnt("{page}/{total}", 10, 1.0, "align_start"))]),
                     [text(f"{i + 1}/12", 0, base, line=True, page=i) for i in (0, 8, 11)], pages=12))
    out.append(mcase("dyn/pagenumbertext/section-total-in-section-style", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(2, footer=pnt("{page} of {total}", 10, 1.0, "align_start")),
                          pages_n(3, footer=pnt("{page} / {sectionTotal}", 10, 1.0, "align_start"), number_style="lower_roman", start_number=1)]),
                     [text(x, 0, base, line=True, page=i) for i, x in enumerate(["1 of 5", "2 of 5", "i / iii", "ii / iii", "iii / iii"])], pages=5))
    out.append(mcase("dyn/pagenumbertext/page-uses-the-numbering-style", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(2, footer=pnt("{page}/{total}", 10, 1.0, "align_start"), number_style="upper_roman", start_number=3)]),
                     [text("III/2", 0, base, line=True, page=0), text("IV/2", 0, base, line=True, page=1)], pages=2))
    out.append(mcase("dyn/pagenumbertext/literal-braces", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(2, footer=pnt("{{{page}}} {{total}}", 10, 1.0, "align_start"))]),
                     [text("{1} {total}", 0, base, line=True, page=0), text("{2} {total}", 0, base, line=True, page=1)], pages=2))
    for bad, why in (("{pages}", "unknown placeholder"), ("{page", "unbalanced opening brace"), ("page}", "unbalanced closing brace")):
        out.append(mcase(f"dyn/pagenumbertext/refused-{why.replace(' ', '-')}", "layoutdyn.pagenumbertext", R_PNT + [f"{DREF}, Text: an unknown placeholder or an unbalanced brace throws ArgumentException at the call"],
                         doc([pages_n(1, footer=pnt(bad))]), [], status="error", extra_expect={"error_category": "other"}))
    # Style: size, weight, italic, colour, letter spacing, line height, font family.
    out.append(mcase("dyn/pagenumbertext/bold-advances", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=pnt("{page}/{total}", 10, 1.0, "align_start", "bold"))]),
                     [{"text": {"text": "1/1", "x0": 0, "x1": 21, "baseline": base, "run": True, "font_contains": "Bold"}}], pages=1))
    out.append(mcase("dyn/pagenumbertext/weight-700", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=pnt("{page}/{total}", 10, 1.0, "align_start", ("weight", 700)))]),
                     [{"text": {"text": "1/1", "x0": 0, "x1": 21, "baseline": base, "run": True, "font_contains": "Bold"}}], pages=1))
    out.append(mcase("dyn/pagenumbertext/italic-advances", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=pnt("{page}/{total}", 10, 1.0, "align_start", "italic"))]),
                     [{"text": {"text": "1/1", "x0": 0, "x1": 15, "baseline": base, "run": True, "font_contains": "Italic"}}], pages=1))
    out.append(mcase("dyn/pagenumbertext/size-and-colour", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=pnt("{page}/{total}", 8, 1.0, "align_start", ("font_color", "#cc0000")))]),
                     [{"text": {"text": "1/1", "x0": 0, "x1": 14.4, "size": 8, "color": "#cc0000", "baseline": 200 - 8 + 6.4, "run": True}}], pages=1))
    out.append(mcase("dyn/pagenumbertext/letter-spacing", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=pnt("{page}/{total}", 10, 1.0, "align_start", ("letter_spacing", 2)))]),
                     [{"glyph_x": {"run_text": "1/1", "xs": [0, 8, 16]}}], pages=1))
    out.append(mcase("dyn/pagenumbertext/line-height", "layoutdyn.pagenumbertext", R_PNT,
                     doc([page(COL(pnt("{page}/{total}", 10, 2.0, "align_start"), T("x", 10)), 200, 200, 0)]),
                     [{"text": {"text": "x", "baseline": 28, "run": True}}], pages=1))
    out.append(mcase("dyn/pagenumbertext/font-family", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=pnt("{page}/{total}", 10, 1.0, "align_start", ("font_family", "Kit Serif")))],
                         fonts=std_fonts([{"input": "serif", "family": "Kit Serif", "weight": 400, "italic": False}])),
                     [{"text": {"text": "1/1", "font_contains": "Serif", "run": True}}], pages=1, inputs=("mono", "mono_b", "mono_i", "mono_bi", "serif")))
    # No width offered (an automatic row item): each placeholder counts as ReservedDigits zeros.
    for digits, w in ((None, 9 * 6), (2, 5 * 6), (1, 3 * 6)):
        calls = [("reserved_digits", digits)] if digits else []
        out.append(mcase(f"dyn/pagenumbertext/reserved-digits-{digits or 'default'}", "layoutdyn.pagenumbertext", R_PNT,
                         doc([pages_n(2, footer=ROW(item(pnt("{page}/{total}", 10, 1.0, *calls)), item(T("|", 10))))]),
                         [text("|", w, base, page=i) for i in range(2)], pages=2))
    out.append(mcase("dyn/pagenumbertext/wider-than-the-box-is-condensed", "layoutdyn.pagenumbertext", R_PNT,
                     doc([pages_n(1, footer=ROW(item(pnt("{page}/{total}", 10, 1.0, "align_start"), 12), item(T("|", 10))))]),
                     [{"diagnostic": {"contains": ""}}, {"text": {"text": "1/1", "x0": 0, "x1": 12, "run": True}}], pages=1))
    out.append(mcase("dyn/pagenumbertext/is-an-artifact-in-a-footer", "layoutdyn.pagenumbertext", R_PNT + [f"{DREF}, Text: tagged as a paragraph with the final text, or an artifact in a header or footer"],
                     doc([page(COL(T("body", 10), pnt("{page}/{total}", 10, 1.0, "align_start")), 200, 200, 0, footer=pnt("{page}/{total}", 10, 1.0, "align_end"))]),
                     [{"text": {"text": "1/1", "x0": 182, "artifact": True, "run": True}}, {"text": {"text": "1/1", "x0": 0, "artifact": False, "run": True}}], pages=1))
    return out


# -- DynamicText ------------------------------------------------------------------------------------------------------

def dyn_cases():
    out = []
    base = 200 - 12 + 0  # unused: the line height is the descriptor's own 1.2, so rows are judged by x and text
    out.append(mcase("dyn/dynamictext/page-number-in-a-callback", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(3, footer=dyn(["P", V("page_number")], 10, "align_start"))]),
                     [{"text": {"text": f"P{i + 1}", "x0": 0, "page": i, "run": True, "size": 10}} for i in range(3)], pages=3))
    for al, x in (("start", 0), ("center", 94), ("end", 188), ("left", 0), ("right", 188)):
        out.append(mcase(f"dyn/dynamictext/align-{al}", "layoutdyn.dynamictext", R_DYN,
                         doc([pages_n(2, footer=dyn(["P", V("page_number")], 10, f"align_{al}"))]),
                         [{"text": {"text": f"P{i + 1}", "x0": x, "page": i, "run": True}} for i in range(2)], pages=2))
    out.append(mcase("dyn/dynamictext/default-alignment-is-start", "layoutdyn.dynamictext", R_DYN + [f"{DREF}, Values that depend on the page: a text in an aligned slot takes that alignment, as Text does"],
                     doc([pages_n(1, footer=dyn(["P", V("page_number")]))]),
                     [{"text": {"text": "P1", "x0": 0, "run": True}}], pages=1))
    out.append(mcase("dyn/dynamictext/takes-the-slots-alignment", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(1, footer=dyn(["P", V("page_number")], 10, decorate=[("align_right",)]))]),
                     [{"text": {"text": "P1", "x0": 188, "run": True}}], pages=1))
    out.append(mcase("dyn/dynamictext/unbounded-space-uses-the-sample", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(2, footer=ROW(item(dyn(["P", V("page_number")], 10, ("sample", "P0000"))), item(T("|", 10))))]),
                     [{"text": {"text": "|", "x0": 30, "page": i, "run": True}} for i in range(2)], pages=2))
    out.append(mcase("dyn/dynamictext/unbounded-space-default-sample-is-zero", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(1, footer=ROW(item(dyn(["P", V("page_number")], 10)), item(T("|", 10))))]),
                     [{"text": {"text": "|", "x0": 6, "run": True}}], pages=1))
    out.append(mcase("dyn/dynamictext/style-size-weight-colour", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(1, footer=dyn(["P", V("page_number")], 12, "align_start", "bold", ("font_color", "#00aa00")))]),
                     [{"text": {"text": "P1", "x0": 0, "x1": 16.8, "size": 12, "color": "#00aa00", "font_contains": "Bold", "run": True}}], pages=1))
    out.append(mcase("dyn/dynamictext/weight-700", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(1, footer=dyn(["P", V("page_number")], 10, "align_start", ("weight", 700)))]),
                     [{"text": {"text": "P1", "x0": 0, "x1": 14, "font_contains": "Bold", "run": True}}], pages=1))
    out.append(mcase("dyn/dynamictext/font-family", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(1, footer=dyn(["P", V("page_number")], 10, "align_start", ("font_family", "Kit Serif")))],
                         fonts=std_fonts([{"input": "serif", "family": "Kit Serif", "weight": 400, "italic": False}])),
                     [{"text": {"text": "P1", "font_contains": "Serif", "run": True}}], pages=1, inputs=("mono", "mono_b", "mono_i", "mono_bi", "serif")))
    out.append(mcase("dyn/dynamictext/wider-than-its-box-is-squeezed", "layoutdyn.dynamictext", R_DYN,
                     doc([pages_n(1, footer=ROW(item(dyn(["a long page text number ", V("page_number")], 10, "align_start"), 30), item(T("|", 10))))]),
                     [{"diagnostic": {"contains": ""}}, {"text": {"contains": "a long", "x0": 0, "x1": 30, "run": True}}], pages=1))
    out.append(mcase("dyn/dynamictext/header-is-an-artifact-and-body-text-is-content", "layoutdyn.dynamictext", R_DYN + [f"{DREF}, Values that depend on the page: in a header, footer, background or foreground it is an artifact; in the body it is a tagged paragraph"],
                     doc([page(COL(dyn(["body ", V("page_number")], 10, "align_start")), 200, 200, 0, header=dyn(["head ", V("page_number")], 10, "align_start"))]),
                     [{"text": {"text": "head 1", "artifact": True, "run": True}}, {"text": {"text": "body 1", "artifact": False, "run": True}}], pages=1))
    return out


# -- page values ------------------------------------------------------------------------------------------------------

def values_cases():
    out = []
    R = R_DYN + [f"{DREF}, Values that depend on the page: PageValues.PageIndex, SectionIndex, PageNumber, PageLabel"]
    head = dyn(["i=", V("page_index"), " s=", V("section_index"), " n=", V("page_number"), " l=", V("page_label")], 10, "align_start")
    out.append(mcase("dyn/pagevalues/index-section-number-label", "layoutdyn.pagevalues", R,
                     doc([pages_n(2, header=head), pages_n(2, header=head, number_style="lower_roman", start_number=7), pages_n(1, header=head, start_number=1)]),
                     [{"text": {"text": t, "x0": 0, "page": i, "run": True}} for i, t in enumerate(
                         ["i=0 s=0 n=1 l=1", "i=1 s=0 n=2 l=2", "i=2 s=1 n=7 l=vii", "i=3 s=1 n=8 l=viii", "i=4 s=2 n=1 l=1"])], pages=5))
    out.append(mcase("dyn/pagevalues/label-prefix-is-not-in-the-label", "layoutdyn.pagevalues", R + [f"{DREF}, Table of contents: a LabelPrefix of A- shows A-12; PageValues.PageLabel is the number without the prefix"],
                     doc([pages_n(2, header=head, label_prefix="A-", number_style="upper_letters")]),
                     [{"text": {"text": t, "x0": 0, "page": i, "run": True}} for i, t in enumerate(["i=0 s=0 n=1 l=A", "i=1 s=0 n=2 l=B"])], pages=2))
    return out
