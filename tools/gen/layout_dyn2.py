"""Cases of the `layout` suite for dynamic content, part two: accounts, markers, table of contents, bookmarks, links and anchors
(feature rows `layoutdyn.accounts`, `.markers`, `.toc`, `.toc.entries`, `.bookmarks`, `.links`)."""

from __future__ import annotations

from decimal import Decimal

from .layout_common import *  # noqa: F401,F403
from .layout_common import COL, N, ROW, T, doc, item, page, text
from .layout_dyn import BR, DREF, FOOT, R_ACC, R_MARK, R_NAV, R_TOC, V, dyn, mcase

PAGE_ROWS = 16        # 200 high, a header and a footer 20 high each, rows 10 high


def n2(d: Decimal) -> str:
    return f"{d:,.2f}"


def foot0(h=20):
    return T("", 10, decorate=[("height", h)])


def hdr(parts, h=20):
    return dyn(parts, 10, "align_start", decorate=[("height", h)])


def row(i, *dec):
    return T(f"R{i}", 10, decorate=list(dec))


def amt(a):
    return ("accumulate", "a", float(a))


# -- accounts ---------------------------------------------------------------------------------------------------------

def account_cases():
    out = []
    R = R_ACC + [f"{DREF_V}: Sum, Total and BroughtForward of PageValues"]
    head = hdr(["bf=", V("brought_forward", "a", "N2"), " sum=", V("sum", "a", "N2"), " tot=", V("total", "a", "N2")])
    foot = dyn(["cf=", V("total", "a", "N2")], 10, "align_start", decorate=[("height", 20)])

    def expect_pages(amounts, per_page):
        """Per page: (brought forward, sum, total) from the rows that landed on it."""
        res, run = [], Decimal(0)
        for p in range(0, len(amounts), per_page):
            s = sum((Decimal(str(a)) for a in amounts[p:p + per_page]), Decimal(0))
            res.append((run, s, run + s))
            run += s
        return res

    def checks(res):
        c = []
        for i, (bf, s, t) in enumerate(res):
            c.append({"text": {"text": f"bf={n2(bf)} sum={n2(s)} tot={n2(t)}", "x0": 0, "page": i, "run": True}})
            c.append({"text": {"text": f"cf={n2(t)}", "x0": 0, "page": i, "run": True}})
        return c

    amounts = [round(1.25 * i, 2) for i in range(1, 41)]
    out.append(mcase("dyn/accounts/running-totals-over-pages", "layoutdyn.accounts", R,
                     doc([page(COL(*[row(i + 1, amt(a)) for i, a in enumerate(amounts)]), 200, 200, 0, header=head, footer=foot)]),
                     checks(expect_pages(amounts, PAGE_ROWS)), pages=3))
    # A block that a keep rule moves to the next page takes its amount with it.
    items = [row(i, amt(1)) for i in range(1, 16)]
    block = N(column={"items": [T("k1"), T("k2")]}, decorate=[("accumulate", "a", 100.0), ("keep_together",)])
    items.append(block)
    items += [row(i, amt(1)) for i in range(17, 22)]
    out.append(mcase("dyn/accounts/a-moved-block-takes-its-amount-with-it", "layoutdyn.accounts", R + [f"{DREF_V}: a row that a keep rule or a page break moves takes its amount with it"],
                     doc([page(COL(*items), 200, 200, 0, header=head, footer=foot)]),
                     checks([(Decimal(0), Decimal(15), Decimal(15)), (Decimal(15), Decimal(105), Decimal(120))]), pages=2))
    items = [row(1, amt(5)), BR(), row(2, amt(7)), row(3, amt(0.5))]
    out.append(mcase("dyn/accounts/a-page-break-moves-what-follows", "layoutdyn.accounts", R,
                     doc([page(COL(*items), 200, 200, 0, header=head, footer=foot)]),
                     checks([(Decimal(0), Decimal(5), Decimal(5)), (Decimal(5), Decimal("7.5"), Decimal("12.5"))]), pages=2))
    # An element that splits over pages contributes where it starts.
    items = [row(i, amt(1)) for i in range(1, 15)]
    items.append(N(text={"content": "aa bb cc dd", "format": [["font_size", 10], ["line_height", 1.0]]}, decorate=[("accumulate", "a", 40.0), ("width", 12)]))
    items.append(row(16, amt(2)))
    out.append(mcase("dyn/accounts/a-split-element-counts-where-it-starts", "layoutdyn.accounts", R + [f"{DREF_V}: an element that splits over pages contributes on the page where it starts"],
                     doc([page(COL(*items), 200, 200, 0, header=head, footer=foot)]),
                     checks([(Decimal(0), Decimal(54), Decimal(54)), (Decimal(54), Decimal(2), Decimal(56))]), pages=2))
    # Two accounts, the second subtracting.
    two = hdr(["a=", V("total", "a", "N2"), " b=", V("total", "b", "N2")])
    items = [row(i, amt(2), ("accumulate", "b", -0.5)) for i in range(1, 21)]
    out.append(mcase("dyn/accounts/accounts-are-independent-and-may-be-negative", "layoutdyn.accounts", R,
                     doc([page(COL(*items), 200, 200, 0, header=two)]),
                     [{"text": {"text": "a=36.00 b=-9.00", "x0": 0, "page": 0, "run": True}}, {"text": {"text": "a=40.00 b=-10.00", "x0": 0, "page": 1, "run": True}}], pages=2))
    out.append(mcase("dyn/accounts/decimal-sums-are-exact", "layoutdyn.accounts", R + [f"{DREF_V}: sums are decimal, so money adds exactly"],
                     doc([page(COL(*[row(i, amt(0.1)) for i in range(1, 4)]), 200, 200, 0, header=hdr(["t=", V("total", "a", "N2"), " raw=", V("total", "a")]))]),
                     [{"text": {"text": "t=0.30 raw=0.3", "x0": 0, "run": True}}], pages=1))
    # Totals run across sections; BroughtForward is zero on the first page.
    s1 = page(COL(*[row(i, amt(3)) for i in range(1, 4)]), 200, 200, 0, header=head)
    s2 = page(COL(*[row(i, amt(4)) for i in range(1, 3)]), 200, 200, 0, header=head)
    out.append(mcase("dyn/accounts/totals-run-across-sections", "layoutdyn.accounts", R + [f"{DREF_V}: totals run across sections; use another account name to start again"],
                     doc([s1, s2]),
                     [{"text": {"text": "bf=0.00 sum=9.00 tot=9.00", "x0": 0, "page": 0, "run": True}},
                      {"text": {"text": "bf=9.00 sum=8.00 tot=17.00", "x0": 0, "page": 1, "run": True}}], pages=2))
    out.append(mcase("dyn/accounts/an-empty-account-name-adds-nothing", "layoutdyn.accounts", R + ["PageValues: Accumulate adds nothing when the account name is empty"],
                     doc([page(COL(row(1, ("accumulate", "", 5.0)), row(2, amt(1))), 200, 200, 0, header=hdr(["t=", V("total", "a", "N2")]))]),
                     [{"text": {"text": "t=1.00", "x0": 0, "run": True}}], pages=1))
    # Header and footer content does not contribute.
    out.append(mcase("dyn/accounts/header-and-footer-do-not-contribute", "layoutdyn.accounts", R + [f"{DREF_V}: the header, footer, background and foreground do not contribute"],
                     doc([page(COL(row(1, amt(1))), 200, 200, 0, header=N(column={"items": [dyn(["t=", V("total", "a", "N2")], 10, "align_start", decorate=[("accumulate", "a", 1000.0)])]}, decorate=[("height", 20)]),
                                footer=T("f", 10, decorate=[("accumulate", "a", 1000.0), ("height", 20)]))]),
                     [{"text": {"text": "t=1.00", "x0": 0, "run": True}}], pages=1))
    # Header rows a table repeats contribute on every page.
    cols = [{"constant": 100}, {"constant": 100}]
    hrow = {"cells": [T("H", 10), T("amount", 10, decorate=[("accumulate", "a", 1000.0)])]}
    brows = [{"cells": [T(f"r{i}", 10), T(f"{i}", 10, decorate=[("accumulate", "a", 1.0)])]} for i in range(30)]
    tbl = N(table={"columns": cols, "cell_padding": 0, "header": [hrow], "rows": brows})
    out.append(mcase("dyn/accounts/repeated-table-header-rows-contribute-on-each-page", "layoutdyn.accounts", R + [f"{DREF_V}: table header rows repeated on each page do contribute"],
                     doc([page(tbl, 200, 200, 0, header=hdr(["s=", V("sum", "a", "N2")]))]),
                     [{"text": {"text": "s=1,017.00", "x0": 0, "page": 0, "run": True}}, {"text": {"text": "s=1,013.00", "x0": 0, "page": 1, "run": True}}], pages=2))
    big = 79228162514264337593543950335.0
    out.append(mcase("dyn/accounts/a-sum-beyond-decimal-range-is-refused", "layoutdyn.accounts", R + [f"{DREF_V}: a sum beyond decimal range is a PdfLayoutException"],
                     doc([page(COL(row(1, ("accumulate", "a", 7.9e28)), row(2, ("accumulate", "a", 7.9e28))), 200, 200, 0, header=hdr(["t=", V("total", "a")]))]),
                     [], status="error", extra_expect={"error_category": "other"}))
    return out


DREF_V = "onepdf-csharp docs/layout.md, Values that depend on the page"


# -- markers ----------------------------------------------------------------------------------------------------------

def marker_cases():
    out = []
    head = hdr(["F=", V("first", "k", none="-"), " L=", V("last", "k", none="-"), " C=", V("current", "k", none="-"), " E=", V("entering", "k", none="-")])
    marks = {1: "Alpha", 20: "Beta", 22: "Gamma", 50: "Delta"}
    items = [row(i, ("marker", "k", marks[i])) if i in marks else row(i) for i in range(1, 65)]
    want = ["F=Alpha L=Alpha C=Alpha E=-", "F=Beta L=Gamma C=Gamma E=Alpha", "F=- L=- C=Gamma E=Gamma", "F=Delta L=Delta C=Delta E=Gamma"]
    out.append(mcase("dyn/markers/first-last-current-entering", "layoutdyn.markers", R_MARK,
                     doc([page(COL(*items), 200, 200, 0, header=head, footer=foot0())]),
                     [{"text": {"text": w, "x0": 0, "page": i, "run": True}} for i, w in enumerate(want)], pages=4))
    # Two keys are independent; a moved row takes its marker along.
    items = [row(i) for i in range(1, 16)]
    items.append(N(column={"items": [T("k1"), T("k2")]}, decorate=[("marker", "k", "Kept"), ("keep_together",)]))
    items.append(row(17, ("marker", "j", "Other")))
    out.append(mcase("dyn/markers/a-moved-block-takes-its-marker-with-it", "layoutdyn.markers", R_MARK + [f"{DREF_V}: because they ride on the content, a row that a keep rule or a page break moves takes its marker with it"],
                     doc([page(COL(*items), 200, 200, 0, header=head, footer=foot0())]),
                     [{"text": {"text": "F=- L=- C=- E=-", "x0": 0, "page": 0, "run": True}}, {"text": {"text": "F=Kept L=Kept C=Kept E=-", "x0": 0, "page": 1, "run": True}}], pages=2))
    jhead = hdr(["J=", V("last", "j", none="-"), " K=", V("last", "k", none="-")])
    out.append(mcase("dyn/markers/keys-are-independent", "layoutdyn.markers", R_MARK,
                     doc([page(COL(row(1, ("marker", "k", "One")), row(2, ("marker", "j", "Two")), row(3, ("marker", "k", "Three"))), 200, 200, 0, header=jhead)]),
                     [{"text": {"text": "J=Two K=Three", "x0": 0, "run": True}}], pages=1))
    out.append(mcase("dyn/markers/an-empty-key-records-nothing", "layoutdyn.markers", R_MARK + ["PageValues: Marker records nothing when the key is empty"],
                     doc([page(COL(row(1, ("marker", "", "Lost")), row(2, ("marker", "k", "Kept"))), 200, 200, 0, header=hdr(["K=", V("first", "k", none="-"), " E=", V("first", "", none="-")]))]),
                     [{"text": {"text": "K=Kept E=-", "x0": 0, "run": True}}], pages=1))
    # Reading order across a row's cells, then across rows.
    cols = [{"constant": 100}, {"constant": 100}]
    trows = [{"cells": [T("a", 10, decorate=[("marker", "k", "left")]), T("b", 10, decorate=[("marker", "k", "right")])]}]
    out.append(mcase("dyn/markers/reading-order-in-a-table-row", "layoutdyn.markers", R_MARK + [f"{DREF_V}: contributions are collected in reading order (columns left to right)"],
                     doc([page(N(table={"columns": cols, "rows": trows}), 200, 200, 0, header=hdr(["F=", V("first", "k"), " L=", V("last", "k")]))]),
                     [{"text": {"text": "F=left L=right", "x0": 0, "run": True}}], pages=1))
    return out


# -- table of contents ------------------------------------------------------------------------------------------------

def H(title, level=1, *extra, body=None):
    return [T(title, 10, decorate=[("heading", level), *extra])] + ([T(body, 10)] if body else [])


def toc_node(calls=None, style=None, level_styles=None, **kw):
    t = {"style": {"size": 10, "line_spacing": 1.0}}
    if style:
        t["style"].update(style)
    if calls:
        t["calls"] = [list(c) if isinstance(c, (list, tuple)) else [c] for c in calls]
    if level_styles:
        t["level_styles"] = level_styles
    return N(toc=t, **kw)


def chapters(titles):
    """One chapter per page; `titles` is a list of (title, level) in one page each (the first starts after the table)."""
    items = []
    for title, lvl in titles:
        items.append(BR())
        items += H(title, lvl, body="text")
    return items


def entry(title, number, level=1, line=0, indent=14.0, spacing=3.0, step=10.0, leader=".", **kw):
    d = {"title": title, "number": number, "x_title": (level - 1) * indent, "x_end": 200.0, "leader_chars": [leader] if leader else [],
         "baseline": 8.0 + line * (step + spacing), "min_gap": 6.0}
    d.update(kw)
    return d


def toc_cases():
    out = []
    ents = [("Alpha", 1), ("Beta", 1), ("Beta one", 2), ("Beta deep", 3), ("Gamma", 1)]
    body = lambda calls=None, **kw: COL(toc_node(calls, **kw), *chapters(ents))  # noqa: E731
    base = [entry("Alpha", "2", 1, 0), entry("Beta", "3", 1, 1), entry("Beta one", "4", 2, 2), entry("Beta deep", "5", 3, 3), entry("Gamma", "6", 1, 4)]

    def struct(n):
        return [{"struct_count": {"type": "TOC", "n": 1}}, {"struct_count": {"type": "TOCI", "n": n}}]

    def links(dests):
        return [{"link_to": {"page": 0, "dest_page": p, "count": 1}} for p in dests]

    out.append(mcase("dyn/toc/entries-numbers-leader-and-links", "layoutdyn.toc", R_TOC,
                     doc([page(body(), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": base, "leader_grid": True}}, {"links": {"page": 0, "n": 5}}] + links([1, 2, 3, 4, 5]) + struct(5), pages=6))
    out.append(mcase("dyn/toc/levels-first-and-last", "layoutdyn.toc", R_TOC,
                     doc([page(body([("levels", 2, 2)]), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [entry("Beta one", "4", 2, 0, x_title=None)]}}, {"links": {"page": 0, "n": 1}}] + struct(1), pages=6))
    out.append(mcase("dyn/toc/levels-one-to-one", "layoutdyn.toc", R_TOC,
                     doc([page(body([("levels", 1, 1)]), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [entry("Alpha", "2", 1, 0), entry("Beta", "3", 1, 1), entry("Gamma", "6", 1, 2)]}}] + struct(3), pages=6))
    out.append(mcase("dyn/toc/default-levels-are-one-to-three", "layoutdyn.toc", R_TOC,
                     doc([page(COL(toc_node(), *chapters(ents + [("Too deep", 4)])), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": base}}, {"links": {"page": 0, "n": 5}}] + struct(5), pages=7))
    out.append(mcase("dyn/toc/levels-reach-level-four", "layoutdyn.toc", R_TOC,
                     doc([page(COL(toc_node([("levels", 1, 4)]), *chapters(ents + [("Too deep", 4)])), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": base + [entry("Too deep", "7", 4, 5)]}}] + struct(6), pages=7))
    for lead, chars in ((None, []), ("-", ["-"]), ("", []), ("_", ["_"])):
        calls = [("leader", lead)]
        want = [dict(e, leader_chars=chars) for e in base]
        nm = {None: "none", "-": "dash", "": "empty", "_": "underscore"}[lead]
        out.append(mcase(f"dyn/toc/leader-{nm}", "layoutdyn.toc", R_TOC + ["TocDescriptor.Leader: null or empty for none"],
                         doc([page(body(calls), 200, 200, 0)]), [{"toc": {"page": 0, "entries": want}}], pages=6))
    out.append(mcase("dyn/toc/indent", "layoutdyn.toc", R_TOC,
                     doc([page(body([("indent", 30)]), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [dict(e, x_title=(lv - 1) * 30.0) for e, lv in zip(base, (1, 1, 2, 3, 1))]}}], pages=6))
    out.append(mcase("dyn/toc/indent-zero", "layoutdyn.toc", R_TOC,
                     doc([page(body([("indent", 0)]), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [dict(e, x_title=0.0) for e in base]}}], pages=6))
    wide = [("A" * 10, 1)]
    out.append(mcase("dyn/toc/gap-is-the-least-space-before-the-leader", "layoutdyn.toc", R_TOC,
                     doc([page(COL(toc_node([("gap", 40)]), *chapters(wide)), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [entry("A" * 10, "2", 1, 0, min_gap=40.0)]}}], pages=2))
    out.append(mcase("dyn/toc/gap-default-is-six", "layoutdyn.toc", R_TOC,
                     doc([page(COL(toc_node(), *chapters([("A" * 25, 1)])), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [entry("A" * 25, "2", 1, 0, min_gap=6.0)]}}], pages=2))
    for sp in (0, 10):
        out.append(mcase(f"dyn/toc/spacing-{sp}", "layoutdyn.toc", R_TOC,
                         doc([page(body([("spacing", sp)]), 200, 200, 0)]),
                         [{"toc": {"page": 0, "entries": [dict(e, baseline=8.0 + i * (10.0 + sp)) for i, e in enumerate(base)]}}], pages=6))
    out.append(mcase("dyn/toc/style-size-and-colour", "layoutdyn.toc", R_TOC,
                     doc([page(body(style={"size": 12, "color": "#aa0000", "line_spacing": 1.0}), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [dict(e, baseline=9.6 + i * 15.0) for i, e in enumerate(base)]}},
                      {"text": {"text": "Alpha", "page": 0, "size": 12, "color": "#aa0000", "run": True}}], pages=6))
    out.append(mcase("dyn/toc/style-line-spacing", "layoutdyn.toc", R_TOC,
                     doc([page(body(style={"size": 10, "line_spacing": 2.0}), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [dict(e, baseline=None) for e in base[:3]], "pitch": 23.0}}], pages=6))
    out.append(mcase("dyn/toc/style-bold-weight", "layoutdyn.toc", R_TOC,
                     doc([page(body(style={"weight": 700}), 200, 200, 0)]),
                     [{"text": {"text": "Alpha", "page": 0, "font_contains": "Bold", "run": True}}], pages=6))
    out.append(mcase("dyn/toc/style-italic", "layoutdyn.toc", R_TOC,
                     doc([page(body(style={"italic": True}), 200, 200, 0)]),
                     [{"text": {"text": "Alpha", "page": 0, "font_contains": "Italic", "run": True}}], pages=6))
    out.append(mcase("dyn/toc/level-style-per-level", "layoutdyn.toc", R_TOC + ["TocDescriptor.Level: the style of one level over the settings of Style; TocLevelStyle.SpaceBefore"],
                     doc([page(body(level_styles={"1": {"weight": 700, "space_before": 5}, "2": {"size": 8}}), 200, 200, 0)]),
                     [{"text": {"text": "Alpha", "page": 0, "font_contains": "Bold", "size": 10, "run": True}},
                      {"text": {"text": "Beta one", "page": 0, "size": 8, "run": True}},
                      {"text": {"text": "Beta deep", "page": 0, "size": 10, "run": True}},
                      {"toc": {"page": 0, "entries": [dict(base[0], baseline=8.0), dict(base[1], baseline=8.0 + 10 + 3 + 5)]}}], pages=6))
    # Labels: roman front matter and a prefix, exactly as a viewer's page-label box shows them.
    front = page(COL(toc_node(), BR(), *H("Preface", 1, body="p"), BR(), T("filler", 10), BR(), *H("Notes", 1, body="n")), 200, 200, 0, number_style="lower_roman")
    main = page(COL(*H("One", 1, body="1"), BR(), *H("Two", 1, body="2")), 200, 200, 0, number_style="arabic", start_number=1, label_prefix="A-")
    out.append(mcase("dyn/toc/entries-show-page-labels", "layoutdyn.toc", R_TOC + [f"{DREF}, Table of contents: the number is the page's label, so a roman front section shows iv and a LabelPrefix of A- shows A-12"],
                     doc([front, main]),
                     [{"toc": {"page": 0, "entries": [entry("Preface", "ii", 1, 0), entry("Notes", "iv", 1, 1), entry("One", "A-1", 1, 2), entry("Two", "A-2", 1, 3)]}}], pages=6))
    # The table's own length moves the numbers: it fills two pages and the numbers settle after it.
    many = [(f"Chapter{i:02d}", 1) for i in range(1, 31)]
    ents30 = [entry(f"Chapter{i:02d}", str(3 + i - 1), 1, (i - 1) % 15) for i in range(1, 31)]
    out.append(mcase("dyn/toc/numbers-settle-when-the-table-spans-pages", "layoutdyn.toc", R_TOC + [f"{DREF}, Pages, numbers, links: laid out until the numbers settle"],
                     doc([page(COL(toc_node(), *chapters(many)), 200, 200, 0)]),
                     [{"toc": {"page": p, "entries": ents30[15 * p:15 * p + 15]}} for p in range(2)], pages=32))
    ref = R_TOC + [f"{DREF}, Pages, numbers, links: headings and entries are collected from the placed body pages (not from table cells, repeated header rows, headers or footers)"]
    out.append(mcase("dyn/toc/headings-in-a-footer-are-not-listed", "layoutdyn.toc", ref,
                     doc([page(COL(toc_node(), BR(), *H("Real", 1, body="x")), 200, 200, 0, footer=T("In footer", 10, decorate=[("heading", 1)]))]),
                     [{"toc": {"page": 0, "entries": [entry("Real", "2", 1, 0)]}}, {"links": {"page": 0, "n": 1}}] + struct(1), pages=2))
    out.append(mcase("dyn/toc/headings-in-a-header-are-not-listed", "layoutdyn.toc", ref,
                     doc([page(COL(toc_node(), BR(), *H("Real", 1, body="x")), 200, 200, 0, header=T("In header", 10, decorate=[("heading", 1)]))]),
                     [{"toc": {"page": 0, "first_line": 1, "entries": [entry("Real", "2", 1, 0, baseline=18.0)]}}, {"links": {"page": 0, "n": 1}}] + struct(1), pages=2))
    cell = N(table={"columns": [{"constant": 100}], "rows": [{"cells": [T("In cell", 10, decorate=[("heading", 1)])]}]})
    out.append(mcase("dyn/toc/headings-in-table-cells-are-not-listed", "layoutdyn.toc", ref,
                     doc([page(COL(toc_node(), BR(), *H("Real", 1, body="x"), cell), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [entry("Real", "2", 1, 0)]}}, {"links": {"page": 0, "n": 1}}] + struct(1), pages=2))
    hcell = N(table={"columns": [{"constant": 100}], "header": [{"cells": [T("In head row", 10, decorate=[("heading", 1)])]}], "rows": [{"cells": [T("r", 10)]}]})
    out.append(mcase("dyn/toc/headings-in-repeated-table-header-rows-are-not-listed", "layoutdyn.toc", ref,
                     doc([page(COL(toc_node(), BR(), *H("Real", 1, body="x"), hcell), 200, 200, 0)]),
                     [{"toc": {"page": 0, "entries": [entry("Real", "2", 1, 0)]}}, {"links": {"page": 0, "n": 1}}] + struct(1), pages=2))
    return out


def toc_entry_cases():
    out = []
    one = lambda items, calls=None: page(COL(toc_node(calls), *items), 200, 200, 0)  # noqa: E731
    out.append(mcase("dyn/toc.entries/a-heading-left-out", "layoutdyn.toc.entries", R_TOC + ["Heading.InToc: whether a table of contents lists this heading (default true)"],
                     doc([one([BR(), *H("Kept", 1), BR(), T("Hidden", 10, decorate=[("heading", 1, False, None)]), BR(), *H("Also kept", 1)])]),
                     [{"toc": {"page": 0, "entries": [entry("Kept", "2", 1, 0), entry("Also kept", "4", 1, 1)]}}, {"links": {"page": 0, "n": 2}}], pages=4))
    out.append(mcase("dyn/toc.entries/a-heading-listed-under-another-text", "layoutdyn.toc.entries", R_TOC + ["Heading.TocTitle: the text of the entry, when it should differ from the heading's own"],
                     doc([one([BR(), T("A very long chapter title", 10, decorate=[("heading", 1, True, "Short")]), BR(), T("Plain", 10, decorate=[("heading", 1, True, "")])])]),
                     [{"toc": {"page": 0, "entries": [entry("Short", "2", 1, 0), entry("Plain", "3", 1, 1)]}}, {"text": {"text": "A very long chapter title", "page": 1, "run": True}}], pages=3))
    out.append(mcase("dyn/toc.entries/an-entry-from-wrapped-content", "layoutdyn.toc.entries", R_TOC + [f"{DREF}, Table of contents: TocEntry(title, level) wraps things that are not headings"],
                     doc([one([BR(), *H("Chapter", 1), T("Pressed in October.", 10, decorate=[("toc_entry", "A note on cider", 2)]), BR(),
                               N(column={"items": [T("one", 10), T("two", 10)]}, decorate=[("toc_entry", "A block", 1)])])]),
                     [{"toc": {"page": 0, "entries": [entry("Chapter", "2", 1, 0), entry("A note on cider", "2", 2, 1), entry("A block", "3", 1, 2)]}},
                      {"struct_count": {"type": "TOCI", "n": 3}}], pages=3))
    out.append(mcase("dyn/toc.entries/heading-levels-become-structure-types", "layoutdyn.toc.entries", R_TOC + ["Heading.Level: 1 to 6 becomes the structure type H1 to H6; values outside the range are clamped"],
                     doc([page(COL(*[T(f"h{l}", 10, decorate=[("heading", l)]) for l in (1, 2, 3, 4, 5, 6, 0, 9)]), 200, 200, 0)]),
                     [{"struct_count": {"type": "H1", "n": 2}}, {"struct_count": {"type": "H6", "n": 2}}, {"struct_count": {"type": "H3", "n": 1}}], pages=1))
    rows15 = [T(f"R{i}", 10) for i in range(1, 16)]
    out.append(mcase("dyn/toc.entries/a-heading-never-ends-a-page", "layoutdyn.toc.entries", R_TOC + ["Heading: the child stays on the same page as the start of whatever follows it"],
                     doc([page(COL(*rows15, T("Head", 10, decorate=[("heading", 1)]), T("aa bb", 10, decorate=[("width", 12)])), 200, 160, 0)]),
                     [{"text": {"text": "Head", "page": 1, "x0": 0, "baseline": 8.0, "run": True}}], pages=2))
    out.append(mcase("dyn/toc.entries/a-plain-text-at-the-page-end-stays", "layoutdyn.toc.entries", R_TOC + ["control for the heading rule: the same content with plain text"],
                     doc([page(COL(*rows15, T("Head", 10), T("aa bb", 10, decorate=[("width", 12)])), 200, 160, 0)]),
                     [{"text": {"text": "Head", "page": 0, "x0": 0, "baseline": 158.0, "run": True}}], pages=2))
    return out


# -- bookmarks --------------------------------------------------------------------------------------------------------

def bookmark_cases():
    out = []
    bm = lambda title, level, text_=None: T(text_ or title, 10, decorate=[("bookmark", title, level)])  # noqa: E731
    out.append(mcase("dyn/bookmarks/levels-and-order", "layoutdyn.bookmarks", R_NAV,
                     doc([page(COL(bm("A", 0), bm("A1", 1), bm("A1a", 2), bm("A2", 1), BR(), bm("B", 0), bm("B1", 1)), 200, 200, 0)]),
                     [{"outline": {"entries": [["A", 0, 0], ["A1", 1, 0], ["A1a", 2, 0], ["A2", 1, 0], ["B", 0, 1], ["B1", 1, 1]]}}], pages=2))
    out.append(mcase("dyn/bookmarks/a-jump-of-levels-is-lifted", "layoutdyn.bookmarks", R_NAV + [f"{DREF}, Pagination, links, structure: an entry more than one level below the previous one is lifted to one below it, with a note"],
                     doc([page(COL(bm("Top", 0), bm("Deep", 3), bm("Deeper", 4)), 200, 200, 0)]),
                     [{"outline": {"entries": [["Top", 0, 0], ["Deep", 1, 0], ["Deeper", 2, 0]]}}, {"diagnostic": {"contains": ""}}], pages=1))
    out.append(mcase("dyn/bookmarks/an-empty-title-records-nothing", "layoutdyn.bookmarks", R_NAV + ["Bookmark.Title: nothing is recorded when null or empty"],
                     doc([page(COL(bm("", 0, "x"), bm("Kept", 0)), 200, 200, 0)]),
                     [{"outline": {"entries": [["Kept", 0, 0]]}}], pages=1))
    out.append(mcase("dyn/bookmarks/the-destination-is-the-top-of-the-first-piece", "layoutdyn.bookmarks", R_NAV + ["Bookmark: an entry going to the top of the child's first piece"],
                     doc([page(COL(*[T(f"R{i}", 10) for i in range(1, 4)], N(column={"items": [T("a", 10), T("b", 10), T("c", 10), T("d", 10)]}, decorate=[("bookmark", "Split", 0)]),
                               T("tail", 10)), 200, 50, 0)]),
                     [{"outline": {"entries": [["Split", 0, 0]], "dest_y": [30.0]}}], pages=None))
    out.append(mcase("dyn/bookmarks/unicode-titles", "layoutdyn.bookmarks", R_NAV,
                     doc([page(COL(bm("Caf\u00e9 \u2013 \u65e5\u672c", 0, "x")), 200, 200, 0)]),
                     [{"outline": {"entries": [["Caf\u00e9 \u2013 \u65e5\u672c", 0, 0]]}}], pages=1))
    out.append(mcase("dyn/bookmarks/first-level-below-zero-is-clamped", "layoutdyn.bookmarks", R_NAV + ["Bookmark.Level: 0 is top level"],
                     doc([page(COL(bm("Neg", -2), bm("Child", 1)), 200, 200, 0)]),
                     [{"outline": {"entries": [["Neg", 0, 0], ["Child", 1, 0]]}}], pages=1))
    return out


# -- links and anchors ------------------------------------------------------------------------------------------------

def link_cases():
    out = []
    U = "https://example.com/a?b=1"
    out.append(mcase("dyn/links/uri-covers-the-childs-box", "layoutdyn.links", R_NAV + ["Link: a click anywhere on the child's box; the link around a paragraph covers its full width"],
                     doc([page(COL(T("go", 10, decorate=[("width", 80), ("hyperlink", U)]), T("other", 10)), 200, 200, 0)]),
                     [{"link_to": {"uri": U, "rect": [0, 0, 80, 10]}}, {"links": {"page": 0, "n": 1}}], pages=1))
    out.append(mcase("dyn/links/uri-around-padding-covers-all-of-it", "layoutdyn.links", R_NAV,
                     doc([page(COL(T("go", 10, decorate=[("width", 80), ("hyperlink", U), ("padding", 5)])), 200, 200, 0)]),
                     [{"link_to": {"uri": U, "rect": [0, 0, 80, 20]}}], pages=1))
    out.append(mcase("dyn/links/a-split-child-is-linked-in-every-piece", "layoutdyn.links", R_NAV + ["Link: when the child is split over pages, each piece is linked"],
                     doc([page(N(column={"items": [T("a", 10), T("b", 10), T("c", 10)]}, decorate=[("hyperlink", U), ("width", 50)]), 200, 20, 0)]),
                     [{"link_to": {"uri": U, "page": 0, "rect": [0, 0, 50, 20]}}, {"link_to": {"uri": U, "page": 1, "rect": [0, 0, 50, 10]}}], pages=2))
    out.append(mcase("dyn/links/non-ascii-uri-is-percent-encoded", "layoutdyn.links", R_NAV + ["Link.Uri: characters outside ASCII are percent-encoded (RFC 3986, UTF-8)"],
                     doc([page(COL(T("go", 10, decorate=[("hyperlink", "https://example.com/caf\u00e9")])), 200, 200, 0)]),
                     [{"link_to": {"uri": "https://example.com/caf%C3%A9"}}], pages=1))
    # Anchors and links to them, before and after the anchor, on the same and on another page.
    body = COL(T("to-b", 10, decorate=[("link_to_anchor", "b")]), T("first", 10, decorate=[("anchor", "a")]), BR(),
               T("second", 10, decorate=[("anchor", "b")]), T("to-a", 10, decorate=[("link_to_anchor", "a")]))
    out.append(mcase("dyn/links/links-to-anchors-before-and-after-them", "layoutdyn.links", R_NAV + ["Anchor: a named destination at the top of the child's first piece; links may precede it"],
                     doc([page(body, 200, 200, 0)]),
                     [{"link_to": {"page": 0, "dest_page": 1, "dest_y": 0.0, "rect": [0, 0, 200, 10]}}, {"link_to": {"page": 1, "dest_page": 0, "dest_y": 10.0, "rect": [0, 10, 200, 20]}}], pages=2))
    out.append(mcase("dyn/links/anchor-destination-is-the-top-left-of-its-child", "layoutdyn.links", R_NAV,
                     doc([page(COL(T("x", 10), T("pad", 10, decorate=[("anchor", "t"), ("padding_left", 7), ("padding_top", 4)]), T("go", 10, decorate=[("link_to_anchor", "t")])), 200, 200, 0)]),
                     [{"link_to": {"dest_page": 0, "dest_y": 10.0}}], pages=1))
    out.append(mcase("dyn/links/a-duplicate-anchor-is-ignored-with-a-note", "layoutdyn.links", R_NAV + ["Anchor: the name must be unique; a second use is ignored with a note"],
                     doc([page(COL(T("go", 10, decorate=[("link_to_anchor", "d")]), T("one", 10, decorate=[("anchor", "d")]), BR(), T("two", 10, decorate=[("anchor", "d")])), 200, 200, 0)]),
                     [{"link_to": {"page": 0, "dest_page": 0, "dest_y": 10.0}}, {"diagnostic": {"contains": ""}}], pages=2))
    out.append(mcase("dyn/links/an-undefined-anchor-is-noted", "layoutdyn.links", R_NAV + ["Link: undefined names are noted"],
                     doc([page(COL(T("go", 10, decorate=[("link_to_anchor", "nowhere")])), 200, 200, 0)]),
                     [{"diagnostic": {"contains": ""}}], pages=1))
    out.append(mcase("dyn/links/an-empty-anchor-id-records-nothing", "layoutdyn.links", R_NAV + ["Anchor.Id: nothing is recorded when null or empty"],
                     doc([page(COL(T("x", 10, decorate=[("anchor", "")])), 200, 200, 0)]),
                     [{"dest_names": {"count": 0}}], pages=1))
    out.append(mcase("dyn/links/anchors-are-named-destinations", "layoutdyn.links", R_NAV,
                     doc([page(COL(T("x", 10, decorate=[("anchor", "one")]), T("y", 10, decorate=[("anchor", "two")])), 200, 200, 0)]),
                     [{"dest_names": {"names": ["one", "two"]}}], pages=1))
    out.append(mcase("dyn/links/links-inside-rotate-are-not-recorded", "layoutdyn.links", R_NAV + ["Link: links and anchors inside Rotate or Scale are not recorded (a note says so)"],
                     doc([page(COL(T("go", 10, decorate=[("rotate", 90), ("hyperlink", U)])), 200, 200, 0)]),
                     [{"links": {"page": 0, "n": 0}}, {"diagnostic": {"contains": ""}}], pages=1))
    out.append(mcase("dyn/links/links-inside-scale-are-not-recorded", "layoutdyn.links", R_NAV,
                     doc([page(COL(T("go", 10, decorate=[("scale", 2), ("hyperlink", U)])), 200, 200, 0)]),
                     [{"links": {"page": 0, "n": 0}}, {"diagnostic": {"contains": ""}}], pages=1))
    return out


def cases():
    return account_cases() + marker_cases() + toc_cases() + toc_entry_cases() + bookmark_cases() + link_cases()
