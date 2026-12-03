"""Cases of the `layout` suite: tables (rows `layouttable.*`).

Text is Kit Mono 10 pt on a 10 pt line: 6 per character, a line 10 high with its baseline 8 below the top. Cell
backgrounds fill the cell's box, so a background colour makes the grid visible. Rules: onepdf-csharp docs/layout.md, Tables.
"""

from __future__ import annotations

from .layout_box import BLUE, GREEN, GREY, RED
from .layout_common import N, T, fill, ink, once, text
from .layout_text import TX, tc

DOC = "onepdf-csharp docs/layout.md, Tables"
YEL = "#ffff00"
PINK = "#ff00ff"
CYAN = "#00ffff"


def C(t, *ops, **node):
    """A cell holding text; `ops` are the cell slot's calls ([name, args...])."""
    n = T(t, 10, 1.0, **node)
    if ops:
        n["cell"] = [list(o) if isinstance(o, (list, tuple)) else [o] for o in ops]
    return n


def CN(node, *ops):
    n = dict(node)
    n["cell"] = [list(o) if isinstance(o, (list, tuple)) else [o] for o in ops]
    return n


def R(*cells, **opts):
    return {"cells": list(cells), **opts}


def col(c):
    return {"constant": c} if isinstance(c, (int, float)) else ({"relative": c[1]} if isinstance(c, tuple) else "auto")


def TB(cols, rows, header=None, footer=None, deco=(), **settings):
    # The default cell padding is not documented, so every table states its own (0 unless a case says otherwise).
    t = {"columns": [col(c) for c in cols], "cell_padding": 0, "rows": rows}
    if header:
        t["header"] = header
    if footer:
        t["footer"] = footer
    t.update(settings)
    return N(table=t, decorate=list(deco))


def bg(c):
    return ("cell_background", c)


def cases():
    return columns() + rows() + spans() + cell() + borders() + striping() + rtl()


def columns():
    out = []
    r = [f"{DOC}: Widths. Constant columns keep their width; automatic columns take the widest content of their cells when there is room; relative columns share what the automatic ones leave by weight, never below their narrowest content"]
    row = "layouttable.columns"
    out.append(tc("table/columns/constant", row, r, TB([50, 30], [R(C("AB", bg(GREY)), C("CD", bg(RED)))]),
                  [fill((0, 0, 50, 10), GREY), fill((50, 0, 80, 10), RED), text("AB", 0, 8), text("CD", 50, 8)]))
    out.append(tc("table/columns/constant-text-wraps-inside-the-column", row, r, TB([30, 30], [R(C("aa bb cc", bg(GREY)), C("x", bg(RED)))]),
                  [fill((0, 0, 30, 20), GREY), fill((30, 0, 60, 20), RED), text("aa bb", 0, 8), text("cc", 0, 18)]))
    out.append(tc("table/columns/relative-share-by-weight", row, r, TB([("r", 1), ("r", 3)], [R(C("A", bg(GREY)), C("B", bg(RED)))], deco=[("width", 100)]),
                  [fill((0, 0, 25, 10), GREY), fill((25, 0, 100, 10), RED)]))
    out.append(tc("table/columns/constant-then-relative", row, r, TB([40, ("r", 1), ("r", 1)], [R(C("A", bg(GREY)), C("B", bg(RED)), C("C", bg(GREEN)))], deco=[("width", 100)]),
                  [fill((0, 0, 40, 10), GREY), fill((40, 0, 70, 10), RED), fill((70, 0, 100, 10), GREEN)]))
    out.append(tc("table/columns/relative-never-below-the-narrowest-content", row, r, TB([("r", 1), ("r", 1)], [R(C("aaaaaaaa", bg(GREY)), C("b", bg(RED)))], deco=[("width", 60)]),
                  [fill((0, 0, 48, 10), GREY), fill((48, 0, 60, 10), RED)]))
    out.append(tc("table/columns/automatic-takes-the-widest-content", row, r, TB(["auto", "auto"], [R(C("AB", bg(GREY)), C("CDEF", bg(RED))), R(C("ABCD", bg(GREY)), C("C", bg(RED)))]),
                  [fill((0, 0, 24, 10), GREY), fill((24, 0, 48, 10), RED), fill((0, 10, 24, 20), GREY), fill((24, 10, 48, 20), RED)]))
    out.append(tc("table/columns/automatic-uses-the-longest-unwrapped-line", row, r, TB(["auto", 20], [R(C("aa bb", bg(GREY)), C("x", bg(RED)))]),
                  [fill((0, 0, 30, 10), GREY), fill((30, 0, 50, 10), RED)]))
    out.append(tc("table/columns/automatic-shrinks-to-the-narrowest-content", row, r + ["narrowest content is the longest word"],
                  TB(["auto", "auto"], [R(C("aaaa bbbb", bg(GREY)), C("cc dd", bg(RED)))], deco=[("width", 36)]),
                  [fill((0, 0, 24, 20), GREY), fill((24, 0, 36, 20), RED), text("aaaa", 0, 8), text("bbbb", 0, 18), text("cc", 24, 8), text("dd", 24, 18)]))
    out.append(tc("table/columns/automatic-and-relative-share", row, r, TB(["auto", ("r", 1), ("r", 1)], [R(C("ABCD", bg(GREY)), C("x", bg(RED)), C("y", bg(GREEN)))], deco=[("width", 100)]),
                  [fill((0, 0, 24, 10), GREY), fill((24, 0, 62, 10), RED), fill((62, 0, 100, 10), GREEN)]))
    out.append(tc("table/columns/spanning-cell-asks-the-columns-for-room", row, r + ["a cell over several columns that needs more than they have asks the rest of the columns that can still grow, evenly"],
                  TB(["auto", "auto"], [R(C("ab", bg(GREY)), C("cd", bg(RED))), R(C("abcdefghijkl", bg(GREEN), ("span", 2, 1)))]),
                  [fill((0, 0, 36, 10), GREY), fill((36, 0, 72, 10), RED), fill((0, 10, 72, 20), GREEN)]))
    m = [f"{DOC}: MeasuredRows overrides how many body rows size the automatic columns (any automatic column makes every body row count by default)"]
    rows_ = [R(C("ab", bg(GREY))), R(C("ab cd ef gh", bg(RED)))]
    out.append(tc("table/columns/automatic-measures-every-row-by-default", "layouttable.measured", m, TB(["auto"], rows_), [fill((0, 0, 66, 10), GREY), fill((0, 10, 66, 20), RED)]))
    out.append(tc("table/columns/measured-rows-limits-the-measuring", "layouttable.measured", m, TB(["auto"], rows_, measured_rows=1),
                  [fill((0, 0, 12, 10), GREY), fill((0, 10, 12, 50), RED), text("ab", 0, 18), text("gh", 0, 48)]))
    out.append(tc("table/columns/measured-rows-covers-the-first-n", "layouttable.measured", m, TB(["auto"], rows_ + [R(C("abcdefghijklmnopqr", bg(GREEN)))], measured_rows=2),
                  [fill((0, 0, 66, 10), GREY), fill((0, 10, 66, 20), RED)]))
    return out


def rows():
    out = []
    r = [f"{DOC}: Pages. Header and footer rows are laid out again on each page the table occupies and their height comes off every page; they never split; a page always holds at least the start of a body row besides them"]
    row = "layouttable.rows"
    body = lambda n, f=0: [R(C(f"r{i}", bg(GREY))) for i in range(f + 1, f + n + 1)]  # noqa: E731
    out.append(tc("table/rows/header-body-footer-order", row, r, TB([60], body(2), header=[R(C("H", bg(RED)))], footer=[R(C("F", bg(GREEN)))]),
                  [fill((0, 0, 60, 10), RED), fill((0, 10, 60, 20), GREY), fill((0, 20, 60, 30), GREY), fill((0, 30, 60, 40), GREEN),
                   text("H", 0, 8), text("r1", 0, 18), text("r2", 0, 28), text("F", 0, 38)], h=50))
    out.append(tc("table/rows/several-header-and-footer-rows", row, r, TB([60], body(1), header=[R(C("H1")), R(C("H2"))], footer=[R(C("F1")), R(C("F2"))]),
                  [text("H1", 0, 8), text("H2", 0, 18), text("r1", 0, 28), text("F1", 0, 38), text("F2", 0, 48)], h=100))
    out.append(tc("table/rows/header-repeats-on-every-page", row, r, TB([60], body(10), header=[R(C("H"))]),
                  [text("H", 0, 8, page=0), text("H", 0, 8, page=1), text("H", 0, 8, page=2), text("r1", 0, 18, page=0), text("r4", 0, 48, page=0), text("r5", 0, 18, page=1), text("r8", 0, 48, page=1),
                   text("r9", 0, 18, page=2), text("r10", 0, 28, page=2), {"once": {"tokens": ["r2", "r5", "r9", "r10"]}}], h=50, pages=3, extra_expect={"overlap_ok": False}))
    out.append(tc("table/rows/footer-repeats-on-every-page", row, r, TB([60], body(7), footer=[R(C("F"))]),
                  [text("r1", 0, 8, page=0), text("r4", 0, 38, page=0), text("F", 0, 48, page=0), text("r5", 0, 8, page=1), text("r7", 0, 28, page=1), text("F", 0, 38, page=1)], h=50, pages=2))
    out.append(tc("table/rows/header-and-footer-both-repeat", row, r, TB([60], body(7), header=[R(C("H"))], footer=[R(C("F"))]),
                  [text("H", 0, 8, page=0), text("r1", 0, 18, page=0), text("r3", 0, 38, page=0), text("F", 0, 48, page=0), text("H", 0, 8, page=1), text("r4", 0, 18, page=1), text("r6", 0, 38, page=1), text("F", 0, 48, page=1),
                   text("H", 0, 8, page=2), text("r7", 0, 18, page=2), text("F", 0, 28, page=2)], h=50, pages=3))
    out.append(tc("table/rows/header-never-splits", row, r, TB([30], body(3), header=[R(C("aa bb cc", bg(RED)))]),
                  [text("aa bb", 0, 8, page=0), text("cc", 0, 18, page=0), text("r1", 0, 28, page=0), text("r2", 0, 38, page=0),
                   text("aa bb", 0, 8, page=1), text("cc", 0, 18, page=1), text("r3", 0, 28, page=1)], h=40, pages=2))
    out.append(tc("table/rows/a-page-holds-the-start-of-a-body-row", row, r, TB([30], [R(C("aa bb cc"))], header=[R(C("H"))], footer=[R(C("F"))]),
                  [text("H", 0, 8, page=0), text("aa bb", 0, 18, page=0), text("F", 0, 28, page=0), text("cc", 0, 18, page=1)], h=30, pages=2))
    out.append(tc("table/rows/header-cell-shown-once-then-repeated", "layoutbox.showonce", [f"{DOC}: header and footer rows of a table: the piece that starts the table is the first showing, the pieces that continue it are repeats"],
                  TB([60], body(8), header=[R(N(column={"items": [T("Item", 10, 1.0), N(decorate=[("show_once",)], **T("note", 10, 1.0))]}))]),
                  [once("note"), text("note", 0, 18, page=0), {"page_of": {"tokens": {"note": 0}}}], h=60, pages=2))
    out.append(tc("table/rows/skip-once-header-cell-is-the-repeat-only", "layoutbox.showonce", [f"{DOC}: SkipOnce hides content in the first showing and shows it in repeats"],
                  TB([60], body(8), header=[R(N(column={"items": [T("Item", 10, 1.0), N(decorate=[("skip_once",)], **T("cont", 10, 1.0))]}))]),
                  [text("cont", 0, 18, page=1), {"page_of": {"tokens": {"cont": 1}}}], h=60, pages=2))
    # Splitting.
    s = [f"{DOC}: body rows split between lines of their cells; TableRow.KeepTogether moves a row instead"]
    four = "aa bb cc dd ee ff gg hh"
    out.append(tc("table/rows/rows-split-between-lines", "layouttable.rows", s + ["a paragraph split over pages keeps two lines on each side (widows and orphans 2/2)"], TB([30], [R(C("r1")), R(C(four))]),
                  [text("r1", 0, 8, page=0), text("aa bb", 0, 18, page=0), text("cc dd", 0, 28, page=0), text("ee ff", 0, 8, page=1), text("gg hh", 0, 18, page=1)], h=45, pages=2))
    out.append(tc("table/rows/a-split-row-repeats-the-header", "layouttable.rows", s, TB([30], [R(C("aa bb cc dd ee ff"))], header=[R(C("H"))]),
                  [text("H", 0, 8, page=0), text("aa bb", 0, 18, page=0), text("cc dd", 0, 28, page=0), text("H", 0, 8, page=1), text("ee ff", 0, 18, page=1)], h=35, pages=2))
    out.append(tc("table/rows/cells-of-one-row-split-together", "layouttable.rows", s,
                  TB([30, 30], [R(C("aa bb cc dd ee ff", bg(GREY)), C("x\ny", bg(RED)))]),
                  [text("aa bb", 0, 8, page=0), text("cc dd", 0, 18, page=0), text("x", 30, 8, page=0), text("y", 30, 18, page=0), text("ee ff", 0, 8, page=1)], h=25, pages=2))
    k = [f"{DOC}: TableRow.KeepTogether moves a row instead of splitting it (a row taller than a page splits with a note)"]
    four = "aa bb cc dd ee ff gg hh"
    out.append(tc("table/rows/keep-together-moves-the-row", "layouttable.keeprow", k, TB([30], [R(C("r1")), R(C(four), keep_together=True)]),
                  [text("r1", 0, 8, page=0), text("aa bb", 0, 8, page=1), text("gg hh", 0, 38, page=1)], h=45, pages=2))
    out.append(tc("table/rows/without-keep-together-the-same-row-splits", "layouttable.keeprow", k, TB([30], [R(C("r1")), R(C(four))]),
                  [text("r1", 0, 8, page=0), text("aa bb", 0, 18, page=0), text("cc dd", 0, 28, page=0), text("ee ff", 0, 8, page=1)], h=45, pages=2))
    out.append(tc("table/rows/keep-together-taller-than-a-page-splits-with-a-note", "layouttable.keeprow", k, TB([30], [R(C("aa bb cc dd ee"), keep_together=True)]),
                  [text("aa bb", 0, 8, page=0), text("cc dd", 0, 18, page=0), text("ee", 0, 8, page=1), {"diagnostic": {"contains": ""}}], h=25, pages=2))
    out.append(tc("table/rows/keep-together-row-fits-an-empty-page", "layouttable.keeprow", k, TB([30], [R(C("r1")), R(C("r2")), R(C("a b c"), keep_together=True)]),
                  [text("r1", 0, 8, page=0), text("r2", 0, 18, page=0), text("a b c", 0, 8, page=1)], h=25, pages=2))
    return out


def spans():
    out = []
    r = [f"{DOC}: a cell can span columns and rows; cells fill the grid from the start and skip places taken by row spans above"]
    row = "layouttable.spans"
    out.append(tc("table/spans/column-span", row, r, TB([40, 40], [R(C("AB", bg(GREY), ("span", 2, 1))), R(C("C", bg(RED)), C("D", bg(GREEN)))]),
                  [fill((0, 0, 80, 10), GREY), fill((0, 10, 40, 20), RED), fill((40, 10, 80, 20), GREEN), text("D", 40, 18)]))
    out.append(tc("table/spans/row-span", row, r, TB([40, 40], [R(C("A", bg(GREY), ("span", 1, 2)), C("B", bg(RED))), R(C("C", bg(GREEN)))]),
                  [fill((0, 0, 40, 20), GREY), fill((40, 0, 80, 10), RED), fill((40, 10, 80, 20), GREEN), text("C", 40, 18)]))
    out.append(tc("table/spans/both", row, r, TB([30, 30, 30], [R(C("A", bg(GREY), ("span", 2, 2)), C("B", bg(RED))), R(C("C", bg(GREEN))), R(C("D"), C("E"), C("F"))]),
                  [fill((0, 0, 60, 20), GREY), fill((60, 0, 90, 10), RED), fill((60, 10, 90, 20), GREEN), text("D", 0, 28), text("F", 60, 28)]))
    out.append(tc("table/spans/row-span-sets-the-height-of-the-rows", row, r + ["a spanning cell taller than its rows grows the last row"],
                  TB([20, 40], [R(C("aa bb cc", bg(GREY), ("span", 1, 2)), C("B", bg(RED))), R(C("C", bg(GREEN)))]),
                  [fill((0, 0, 20, 30), GREY), fill((20, 0, 60, 10), RED), fill((20, 10, 60, 30), GREEN)]))
    out.append(tc("table/spans/column-span-in-the-header", row, r, TB([40, 40], [R(C("a"), C("b"))], header=[R(C("Head", bg(GREY), ("span", 2, 1)))]),
                  [fill((0, 0, 80, 10), GREY), text("Head", 0, 8), text("a", 0, 18)]))
    # Rows joined by row spans form one unit that moves whole.
    u = [f"{DOC}: rows joined by row spans form one unit that moves whole; a unit taller than a page raises an error"]
    pre = [R(C(f"r{i}")) for i in range(1, 5)]
    out.append(tc("table/spans/joined-rows-move-whole", row, u, TB([40, 40], pre + [R(C("A", bg(GREY), ("span", 1, 2)), C("B")), R(C("C"))]),
                  [text("r4", 0, 38, page=0), text("A", 0, 8, page=1), text("B", 40, 8, page=1), text("C", 40, 18, page=1), fill((0, 0, 40, 20), GREY, page=1)], h=50, pages=2))
    out.append(tc("table/spans/unit-taller-than-a-page-is-an-error", row, u, TB([40, 40], [R(C("A", ("span", 1, 3)), C("B")), R(C("C")), R(C("D"))]), [], h=25, status="error"))
    out.append(tc("table/spans/cell-that-cannot-fit-an-empty-page-is-an-error", row, u, TB([40], [R(CN(N(decorate=[("height", 80)], **T("x", 10, 1.0)), bg(GREY)))]), [], h=50, status="error"))
    return out


def cell():
    out = []
    r = [f"{DOC}: a cell's padding, background colour or gradient, borders and vertical alignment"]
    row = "layouttable.cell"
    out.append(tc("table/cell/padding", row, r, TB([60], [R(C("AB", bg(GREY), ("cell_padding", 5)))]), [fill((0, 0, 60, 20), GREY), text("AB", 5, 13)]))
    out.append(tc("table/cell/padding-four-values", row, r, TB([60], [R(C("AB", bg(GREY), ("cell_padding", 1, 2, 3, 4)))]), [fill((0, 0, 60, 14), GREY), text("AB", 4, 9)]))
    out.append(tc("table/cell/background-colour", row, r, TB([60, 60], [R(C("A", bg(GREY)), C("B", bg(RED)))]), [fill((0, 0, 60, 10), GREY), fill((60, 0, 120, 10), RED)]))
    out.append(tc("table/cell/background-gradient", row, r, TB([60], [R(C("A", ("cell_background", {"gradient": "horizontal", "stops": [[0, "#ff0000"], [1, "#0000ff"]]})))]),
                  [{"shading": {"shading_type": 2, "clip": [0, 0, 60, 10]}}]))
    out.append(tc("table/cell/row-background-gradient", "layouttable.striping", r, TB([60], [R(C("A"), background={"gradient": "horizontal", "stops": [[0, "#ff0000"], [1, "#0000ff"]]})]),
                  [{"shading": {"shading_type": 2, "clip": [0, 0, 60, 10]}}]))
    for al, y in (("top", 8), ("middle", 23), ("bottom", 38)):
        out.append(tc(f"table/cell/vertical-alignment-{al}", row, r, TB([30, 12], [R(C("A", ("cell_align", al), bg(GREY)), C("aa bb cc dd", bg(RED)))]),
                      [fill((0, 0, 30, 40), GREY), fill((30, 0, 42, 40), RED), text("A", 0, y)]))
    out.append(tc("table/cell/vertical-alignment-default-is-top", row, r, TB([30, 12], [R(C("A", bg(GREY)), C("aa bb cc dd", bg(RED)))]), [text("A", 0, 8)]))
    d = [f"{DOC}: CellPadding and CellBorder are the defaults of the table; a cell's own setting wins"]
    out.append(tc("table/defaults/cell-padding", "layouttable.defaults", d, TB([60, 60], [R(C("A", bg(GREY)), C("B", bg(RED)))], cell_padding=4), [fill((0, 0, 60, 18), GREY), text("A", 4, 12), text("B", 64, 12)]))
    out.append(tc("table/defaults/own-padding-wins", "layouttable.defaults", d, TB([60], [R(C("A", bg(GREY), ("cell_padding", 1)))], cell_padding=4), [fill((0, 0, 60, 12), GREY), text("A", 1, 9)]))
    out.append(tc("table/defaults/cell-border", "layouttable.defaults", d, TB([60], [R(C("A"))], cell_border=[2, RED, "solid"]),
                  [ink(RED, (0, 0, 60, 2), (0, 12, 60, 14), (0, 0, 2, 14), (58, 0, 60, 14)), text("A", 2, 10)]))
    out.append(tc("table/defaults/own-border-wins", "layouttable.defaults", d, TB([60], [R(C("A", ("cell_border", 2, BLUE, "solid")))], cell_border=[2, RED, "solid"]),
                  [ink(BLUE, (0, 0, 60, 2), (0, 12, 60, 14), (0, 0, 2, 14), (58, 0, 60, 14)), ink(RED)]))
    return out


def borders():
    out = []
    r = [f"{DOC}: Borders are collapsed: two cells that meet share one line centred on the grid line, half its width in each cell's inset; the wider border wins; at equal width solid beats dashed beats dotted; then the cell before wins"]
    row = "layouttable.borders.collapse"
    two = lambda a, b: TB([40, 40], [R(C("A", *a), C("B", *b))])  # noqa: E731
    out.append(tc("table/borders/outer-border-is-drawn-inside", row, r, TB([40], [R(C("A", ("cell_border", 4, RED, "solid")))]), [ink(RED, (0, 0, 40, 4), (0, 14, 40, 18), (0, 0, 4, 18), (36, 0, 40, 18))]))
    out.append(tc("table/borders/shared-line-is-centred-on-the-grid-line", row, r, two([("cell_border_end", 4, RED, "solid")], [("cell_border_start", 4, RED, "solid")]), [ink(RED, (38, 0, 42, 10))]))
    out.append(tc("table/borders/wider-wins", row, r, two([("cell_border_end", 4, RED, "solid")], [("cell_border_start", 2, BLUE, "solid")]), [ink(RED, (38, 0, 42, 10)), ink(BLUE)]))
    out.append(tc("table/borders/wider-wins-from-the-later-cell", row, r, two([("cell_border_end", 2, RED, "solid")], [("cell_border_start", 4, BLUE, "solid")]), [ink(BLUE, (38, 0, 42, 10)), ink(RED)]))
    out.append(tc("table/borders/solid-beats-dashed", row, r, two([("cell_border_end", 2, RED, "dashed")], [("cell_border_start", 2, BLUE, "solid")]),
                  [ink(BLUE, (39, 0, 41, 10)), ink(RED)]))
    out.append(tc("table/borders/solid-beats-dotted", row, r, two([("cell_border_end", 2, RED, "dotted")], [("cell_border_start", 2, BLUE, "solid")]),
                  [ink(BLUE, (39, 0, 41, 10)), ink(RED)]))
    out.append(tc("table/borders/dashed-beats-dotted", row, r, two([("cell_border_end", 2, RED, "dotted")], [("cell_border_start", 2, BLUE, "dashed")]),
                  [{"line_style": {"color": BLUE, "style": "dashed"}}, ink(RED)]))
    out.append(tc("table/borders/earlier-cell-wins-a-tie", row, r, two([("cell_border_end", 2, RED, "solid")], [("cell_border_start", 2, BLUE, "solid")]), [ink(RED, (39, 0, 41, 10)), ink(BLUE)]))
    out.append(tc("table/borders/earlier-cell-wins-a-tie-vertically", row, r,
                  TB([40], [R(C("A", ("cell_border_bottom", 2, RED, "solid"))), R(C("B", ("cell_border_top", 2, BLUE, "solid")))]), [ink(RED, (0, 10, 40, 12)), ink(BLUE)]))
    out.append(tc("table/borders/start-and-end-sides", "layouttable.cell", r, TB([40], [R(C("A", ("cell_border_start", 2, RED, "solid"), ("cell_border_end", 2, BLUE, "solid"), ("cell_border_top", 2, GREEN, "solid"), ("cell_border_bottom", 2, YEL, "solid")))]),
                  [ink(RED, (0, 0, 2, 14)), ink(BLUE, (38, 0, 40, 14)), ink(GREEN, (0, 0, 40, 2)), ink(YEL, (0, 12, 40, 14))]))
    out.append(tc("table/borders/table-default-collapses-to-one-line", row, r, TB([40, 40], [R(C("A"), C("B"))], cell_border=[2, RED, "solid"]),
                  [ink(RED, (0, 0, 80, 2), (0, 12, 80, 14), (0, 0, 2, 14), (78, 0, 80, 14), (39, 0, 41, 14))]))
    return out


def striping():
    out = []
    r = [f"{DOC}: RowBackground is a function of the body row index to a colour (null: none); a row's own background"]
    row = "layouttable.striping"
    body = [R(C(f"r{i}")) for i in range(4)]
    out.append(tc("table/striping/zebra-by-body-row", row, r, TB([40], body, row_background={"even": GREY, "odd": RED}),
                  [fill((0, 0, 40, 10), GREY), fill((0, 10, 40, 20), RED), fill((0, 20, 40, 30), GREY), fill((0, 30, 40, 40), RED)]))
    out.append(tc("table/striping/header-rows-are-not-counted", row, r, TB([40], body[:2], header=[R(C("H"))], row_background={"even": GREY, "odd": RED}),
                  [fill((0, 10, 40, 20), GREY), fill((0, 20, 40, 30), RED), ink(GREY, (0, 10, 40, 20))]))
    out.append(tc("table/striping/even-only", row, r, TB([40], body[:3], row_background={"even": GREY}),
                  [ink(GREY, (0, 0, 40, 10), (0, 20, 40, 30)), ink(RED)]))
    out.append(tc("table/striping/row-background", row, r, TB([40, 40], [R(C("A"), C("B"), background=RED)]), [fill((0, 0, 80, 10), RED)]))
    out.append(tc("table/striping/row-background-over-the-table-default", row, r, TB([40], [R(C("A"), background=BLUE), R(C("B"))], row_background={"even": GREY, "odd": GREY}),
                  [ink(BLUE, (0, 0, 40, 10)), ink(GREY, (0, 10, 40, 20))]))
    out.append(tc("table/striping/cell-background-over-the-row", row, r, TB([40, 40], [R(C("A", bg(GREEN)), C("B"), background=RED)]), [ink(GREEN, (0, 0, 40, 10)), ink(RED, (0, 0, 80, 10))]))
    out.append(tc("table/striping/continues-across-pages", row, r, TB([40], [R(C(f"r{i}")) for i in range(4)], row_background={"even": GREY}), [ink(GREY, (0, 0, 40, 10), (0, 20, 40, 30), page=0), ink(GREY, page=1)], h=30, pages=2))
    # Row headers: cells marked RowHeader are TH with row scope; header-row cells are TH with column scope.
    h = [f"{DOC}: a row-header cell is tagged TH with row scope; header-row cells are TH with /Scope /Column; spans become /ColSpan and /RowSpan"]
    out.append(tc("table/rowheader/row-header-cell-is-th", "layouttable.rowheader", h, TB([40, 40], [R(C("A", "row_header"), C("B")), R(C("C", "row_header"), C("D"))], header=[R(C("x"), C("y"))]),
                  [{"struct": {"type": "TH", "count": 4}}, {"struct": {"type": "TD", "count": 2}}, {"th_scope": {"scope": "Row", "count": 2}}, {"th_scope": {"scope": "Column", "count": 2}}]))
    out.append(tc("table/rowheader/without-it-the-cell-is-td", "layouttable.rowheader", h, TB([40, 40], [R(C("A"), C("B"))]), [{"struct": {"type": "TD", "count": 2}}, {"struct": {"type": "TH", "count": 0}}]))
    return out


def rtl():
    out = []
    r = [f"{DOC}: in a right-to-left document the first column is the rightmost; cell borders are Start/End, so a right-to-left table mirrors"]
    row = "layouttable.rtl"
    RTL = {"direction": "rtl"}
    out.append(tc("table/rtl/columns-mirror", row, r, TB([50, 30], [R(C("AB", bg(GREY)), C("CD", bg(RED)))], deco=[("width", 100)]),
                  [fill((50, 0, 100, 10), GREY), fill((20, 0, 50, 10), RED), text("AB", 88, 8), text("CD", 38, 8)], docprops=RTL))
    out.append(tc("table/rtl/relative-columns-mirror", row, r, TB([("r", 1), ("r", 3)], [R(C("A", bg(GREY)), C("B", bg(RED)))], deco=[("width", 100)]),
                  [fill((75, 0, 100, 10), GREY), fill((0, 0, 75, 10), RED)], docprops=RTL))
    out.append(tc("table/rtl/column-span-starts-on-the-right", row, r, TB([40, 40], [R(C("A", bg(GREY), ("span", 1, 1)), C("B", bg(RED)))], deco=[("width", 80)]),
                  [fill((40, 0, 80, 10), GREY), fill((0, 0, 40, 10), RED)], docprops=RTL))
    out.append(tc("table/rtl/borders-mirror", row, r, TB([40, 40], [R(C("A", ("cell_border_start", 2, RED, "solid")), C("B", ("cell_border_end", 2, BLUE, "solid")))], deco=[("width", 80)]),
                  [ink(RED, (78, 0, 80, 10)), ink(BLUE, (0, 0, 2, 10))], docprops=RTL))
    out.append(tc("table/rtl/text-order-is-column-order", row, r, TB([40, 40], [R(C("AA"), C("BB"))], deco=[("width", 80)]),
                  [{"pdftotext": {"tokens": ["AA"]}}, text("AA", 68, 8), text("BB", 28, 8)], docprops=RTL))
    return out
