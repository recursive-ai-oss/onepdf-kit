"""Cases of the `layout` suite that close gaps in the box and flow rows: compact rows, and the structure that omitted content leaves."""

from __future__ import annotations

from .layout_common import COL, N, T, case, doc, page, text
from .layout_table import TB, C, R, bg
from .layout_box import GREY

DOC = "onepdf-csharp docs/layout.md"


def one(path, rows, refs, content, checks, **kw):
    return case(path, rows, refs, doc([page(content, 200, 200, 0)]), checks, pages=kw.pop("pages", 1), **kw)


def cases():
    out = []
    r = [f"{DOC}, Row.Compact: when true and no item is relative, the row is only as wide as its items and gaps instead of the offered width, so a box around it can align it; ignored when an item is relative"]
    row = lambda items, **o: N(decorate=[("align_center",)], row_object={"items": items, **o})  # noqa: E731
    two = [{"text": "AB"}, {"text": "CD"}]
    out.append(one("flow/row/compact-is-as-wide-as-its-items", "layoutflow.row", r, row(two, compact=True), [text("AB", 88, 8), text("CD", 100, 8)]))
    out.append(one("flow/row/not-compact-takes-the-offered-width", "layoutflow.row", r, row(two, compact=False), [text("AB", 0, 8), text("CD", 12, 8)]))
    out.append(one("flow/row/compact-with-spacing", "layoutflow.row", r, row(two, compact=True, spacing=6), [text("AB", 85, 8), text("CD", 103, 8)]))
    out.append(one("flow/row/compact-with-constant-items", "layoutflow.row", r, row([{"text": "AB", "width": 40}, {"text": "CD", "width": 20}], compact=True), [text("AB", 70, 8), text("CD", 110, 8)]))
    out.append(one("flow/row/compact-is-ignored-with-a-relative-item", "layoutflow.row", r, row([{"text": "AB"}, {"text": "CD", "width": {"relative": 1}}], compact=True), [text("AB", 0, 8), text("CD", 12, 8)]))
    s = [f"{DOC}, Showing content once, or conditionally: omitted content takes no space, draws nothing and writes no structure elements, so a tagged file has nothing for it"]
    out.append(one("box/showif/shown-content-is-tagged", "layoutbox.showif", s, COL(T("AA"), T("BB", decorate=[("show_if", True)])), [{"struct": {"type": "P", "count": 2}}]))
    out.append(one("box/showif/omitted-content-writes-no-structure", "layoutbox.showif", s, COL(T("AA"), T("BB", decorate=[("show_if", False)])), [{"struct": {"type": "P", "count": 1}}, {"absent": {"tokens": ["BB"]}}]))
    out.append(one("box/showif/predicate-writes-structure-only-where-shown", "layoutbox.showif", s,
                   COL(T("AA"), T("BB", decorate=[("show_if", {"page": "first"})]), N(page_break={}), T("CC", decorate=[("show_if", {"page": "first"})])),
                   [{"struct": {"type": "P", "count": 2}}, {"absent": {"tokens": ["CC"]}}], pages=2))
    out.append(one("box/showonce/skipped-first-showing-writes-no-structure", "layoutbox.showonce", s, COL(T("AA"), T("BB", decorate=[("skip_once",)])), [{"struct": {"type": "P", "count": 1}}, {"absent": {"tokens": ["BB"]}}]))
    return out
