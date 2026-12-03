"""Cases of suite `annotate`, part one: text markup annotations (docs/suite-annotate.md)."""

from __future__ import annotations

from pathlib import Path

from .annot_common import AnnotDoc, line
from .edit_common import make_case
from .editpdf import size_of

DOC = "docs/markup-annotations.md"
S1210 = "ISO 32000-2 12.5.6.10 (text markup annotations)"
S1211 = "ISO 32000-2 12.5.6.11 (caret annotations)"
S1214 = "ISO 32000-2 12.5.6.14 (pop-up annotations)"
T181 = "ISO 32000-2 12.5.2 Table 168 and 12.5.6.10 Table 181 (the keys of annotations and text markup annotations)"
ORDER = ("/QuadPoints are written upper left, upper right, lower left, lower right, the order viewers produce and read "
         "(ISO 32000-2 Table 181 describes counterclockwise order, files contain this one)")
DATA = Path(__file__).resolve().parent / "data"
Q = [20, 358, 110, 372]
QP = [20, 372, 110, 372, 20, 358, 110, 358]
FILL = r"\b(f|f\*|B|B\*)\b"
STROKE = r"\bS\b"


def base(pages: int = 1) -> AnnotDoc:
    return AnnotDoc(pages=pages, content=[line(20, 360, "Plain page text")] + [line(20, 360, f"Second page {i}") for i in range(1, pages)])


def mk(kind="highlight", **kw) -> dict:
    d = {"do": "add_markup", "page": 0, "kind": kind}
    d.update(kw)
    return d


def cases() -> list:
    C = []

    def add(cid, d, steps, steps_expect, out, rows, refs, **kw):
        pdf = d.finish() if isinstance(d, AnnotDoc) else d
        C.append(make_case("annotate", "annot_edit", cid, pdf, steps, steps_expect, out, rows, refs, **kw))

    def page0(*annots, **extra):
        return {"pages": [{"annot_count": len(annots), "annots": list(annots), **extra}]}

    quad = {"rect": Q}
    # -- kinds -------------------------------------------------------------------------------------------------
    add("markup/kinds/highlight", base(), [mk("highlight", quads=[{"rect": [20, 300, 110, 312]}])], None,
        {**page0({"subtype": "Highlight", "rect_contains": [20, 300, 110, 312], "quad_points": [20, 312, 110, 312, 20, 300, 110, 300], "f": 4, "p_page": 0,
                  "ap": {"bbox_equals_rect": True, "coords_in_bbox": True, "blend": ["Multiply"], "regex": [FILL, r"1 1 0 rg"]}}),
         "pixels": [{"page": 0, "at": [60, 306], "colour": [255, 255, 0]}]},
        ["annotate.markup.kinds"], [S1210, T181, DOC + " (a Highlight draws with the Multiply blend mode; the default colour is yellow)", ORDER])
    for kind, name in (("strikeout", "StrikeOut"), ("underline", "Underline")):
        add(f"markup/kinds/{kind}", base(), [mk(kind, quads=[quad])], None,
            page0({"subtype": name, "rect_contains": Q, "quad_points": QP, "f": 4, "p_page": 0,
                   "ap": {"bbox_equals_rect": True, "coords_in_bbox": True, "blend": [], "regex": [STROKE, r"(0 0 0 RG|\b0 G\b)"]}}),
            ["annotate.markup.kinds"], [S1210, T181, DOC + " (the default colour is black)", ORDER])
    add("markup/kinds/squiggly", base(), [mk("squiggly", quads=[quad])], None,
        page0({"subtype": "Squiggly", "rect_contains": Q, "quad_points": QP, "f": 4, "ap": {"bbox_equals_rect": True, "coords_in_bbox": True,
                                                                                          "regex": [STROKE, r"(?s)(\bl\b.*){4}"]}}),
        ["annotate.markup.kinds"], [S1210, T181, DOC + " (a wavy line along the bottom edge)", ORDER])
    add("markup/kinds/caret", base(), [mk("caret", rectangle=[100, 200, 130, 230])], None,
        page0({"subtype": "Caret", "rect_contains": [100, 200, 130, 230], "quad_points": None, "sy": None, "f": 4,
               "ap": {"bbox_equals_rect": True, "coords_in_bbox": True, "regex": [FILL + "|" + STROKE]}}),
        ["annotate.markup.kinds"], [S1211, DOC + " (a Caret has no /QuadPoints)"])
    add("markup/kinds/page-index-selects-the-page", base(2), [mk("underline", page=1, quads=[quad])], None,
        {"pages": [{"annot_count": 0}, {"annot_count": 1, "annots": [{"subtype": "Underline", "p_page": 1}]}]},
        ["annotate.markup.kinds"], [S1210, DOC + " (the annotation goes on the page it is added to)"])
    add("markup/kinds/several-annotations-keep-call-order", base(), [mk("highlight", quads=[quad], name="one"), mk("underline", quads=[quad], name="two"),
                                                                    mk("strikeout", quads=[quad], name="three")], None,
        page0({"subtype": "Highlight", "nm": "one"}, {"subtype": "Underline", "nm": "two"}, {"subtype": "StrikeOut", "nm": "three"}),
        ["annotate.markup.kinds", "annotate.markup.deterministic"], [S1210, DOC + " (annotations are appended to the page in call order)"])
    pre = AnnotDoc(content=[line(20, 360, "Plain page text")])
    pre.annot(f"<< /Type /Annot /Subtype /Link /Rect [20 300 80 320] /Border [0 0 0] /A << /S /URI /URI (https://example.com/) >> /P {pre.pg()} >>")
    add("markup/kinds/existing-annotations-stay", pre, [mk("highlight", quads=[quad])], None,
        page0({"subtype": "Link", "rect": [20, 300, 80, 320]}, {"subtype": "Highlight"}), ["annotate.markup.kinds"],
        [S1210, DOC + " (the annotation is appended to the page's /Annots)"])

    # -- invalid input ---------------------------------------------------------------------------------------
    nothing = {"pages": [{"annot_count": 0}]}
    err = {"error": {"type": {"in": ["ArgumentException", "ArgumentOutOfRangeException", "ArgumentNullException"]}}}
    add("markup/errors/no-quads", base(), [mk("highlight")], [err], nothing, ["annotate.markup.quads"], [DOC + " (invalid input throws ArgumentException before anything is added)"])
    add("markup/errors/caret-with-quads", base(), [mk("caret", quads=[quad], rectangle=[100, 200, 130, 230])], [err], nothing,
        ["annotate.markup.kinds"], [S1211, DOC])
    add("markup/errors/caret-without-rectangle", base(), [mk("caret")], [err], nothing, ["annotate.markup.rectangle"], [S1211, DOC + " (Rectangle is required for a Caret)"])
    add("markup/errors/colour-out-of-range", base(), [mk("highlight", quads=[quad], color=[1.5, 0, 0])], [err], nothing, ["annotate.markup.color"],
        [S1210 + " (/C components are 0..1)", DOC])
    add("markup/errors/colour-with-two-components", base(), [mk("highlight", quads=[quad], color=[0.5, 0.5])], [err], nothing, ["annotate.markup.color"],
        ["ISO 32000-2 12.5.2 Table 168 (/C has 0, 1, 3 or 4 numbers)", DOC])
    add("markup/errors/opacity-zero", base(), [mk("highlight", quads=[quad], opacity=0)], [err], nothing, ["annotate.markup.opacity"],
        [DOC + " (opacity above 0 and at most 1)"])
    add("markup/errors/opacity-above-one", base(), [mk("highlight", quads=[quad], opacity=1.5)], [err], nothing, ["annotate.markup.opacity"], [DOC])
    add("markup/errors/empty-popup-rectangle", base(), [mk("highlight", quads=[quad], popup={"rect": [10, 10, 10, 40]})], [err], nothing,
        ["annotate.markup.popup"], [DOC + " (an empty pop-up rectangle is refused)"])
    add("markup/errors/not-editable", base(), [mk("highlight", quads=[quad])], [{"error": {"type": "InvalidOperationException"}}], nothing,
        ["annotate.markup.kinds"], [DOC + " (a document opened without AllowEditing refuses edits)"], open_={"allow_editing": False})
    add("markup/errors/later-valid-call-still-works", base(), [mk("highlight"), mk("highlight", quads=[quad])], [err, None],
        page0({"subtype": "Highlight"}), ["annotate.markup.quads"], [DOC])

    # -- quads ----------------------------------------------------------------------------------------------
    q3 = [[20, 358, 110, 372], [20, 340, 80, 354], [20, 322, 140, 336]]
    add("markup/quads/three-rectangles", base(), [mk("highlight", quads=[{"rect": r} for r in q3])], None,
        page0({"subtype": "Highlight", "rect_contains": [20, 322, 140, 372],
               "quad_points": [20, 372, 110, 372, 20, 358, 110, 358, 20, 354, 80, 354, 20, 340, 80, 340, 20, 336, 140, 336, 20, 322, 140, 322],
               "ap": {"bbox_equals_rect": True, "coords_in_bbox": True}}), ["annotate.markup.quads"], [S1210, ORDER])
    corners = [30, 380, 100, 370, 30, 368, 100, 358]
    add("markup/quads/explicit-corners", base(), [mk("underline", quads=[corners])], None,
        page0({"subtype": "Underline", "quad_points": corners, "rect_contains": [30, 358, 100, 380], "ap": {"bbox_equals_rect": True, "coords_in_bbox": True}}),
        ["annotate.markup.quads"], [S1210 + " (an arbitrary quadrilateral, not only an upright rectangle)", ORDER])
    add("markup/quads/rectangle-and-corners-mix", base(), [mk("highlight", quads=[{"rect": Q}, [20, 340, 80, 340, 20, 326, 80, 326]])], None,
        page0({"quad_points": QP + [20, 340, 80, 340, 20, 326, 80, 326]}), ["annotate.markup.quads"], [S1210, ORDER])

    # -- colour, opacity ----------------------------------------------------------------------------------------
    for name, col, rx in (("gray", [0.5], r"0?\.50* g\b"), ("rgb", [1, 0, 0], r"1(\.0+)? 0 0 rg\b"), ("cmyk", [0, 1, 1, 0], r"0 1(\.0+)? 1(\.0+)? 0 k\b")):
        add(f"markup/color/{name}", base(), [mk("highlight", quads=[quad], color=col)], None,
            page0({"c": col, "ap": {"regex": [rx]}}), ["annotate.markup.color"], [S1210 + " (/C: one, three or four numbers: gray, RGB or CMYK)", DOC])
    add("markup/color/none-leaves-it-out", base(), [mk("highlight", quads=[quad])], None, page0({"c": None}), ["annotate.markup.color"], [DOC + " (null leaves /C out)"])
    add("markup/opacity/constant-opacity", base(), [mk("highlight", quads=[{"rect": [20, 300, 110, 312]}], opacity=0.5)], None,
        {**page0({"subtype": "Highlight", "ca": 0.5, "ap": {"ca": [0.5]}}), "pixels": [{"page": 0, "at": [60, 306], "colour": [255, 255, 128]}]},
        ["annotate.markup.opacity"], [S1210 + " (/CA is the constant opacity)", "ISO 32000-2 11.6.4.4 (constant alpha)", DOC])
    add("markup/opacity/none-leaves-it-out", base(), [mk("highlight", quads=[quad])], None, page0({"ca": None}), ["annotate.markup.opacity"], [DOC])

    # -- text keys ---------------------------------------------------------------------------------------------
    add("markup/contents/unicode-text", base(), [mk("highlight", quads=[quad], contents="Prüfen ☃ (check)")], None,
        page0({"contents": "Prüfen ☃ (check)"}), ["annotate.markup.contents"], ["ISO 32000-2 12.5.2 Table 168 (/Contents is a text string)", "ISO 32000-2 7.9.2.2"])
    add("markup/contents/none-leaves-it-out", base(), [mk("highlight", quads=[quad])], None,
        page0({"contents": None, "t": None, "nm": None, "m": None}), ["annotate.markup.contents", "annotate.markup.title", "annotate.markup.name", "annotate.markup.modified"],
        [DOC + " (each of /Contents, /T, /NM and /M is left out when null)"])
    add("markup/title/author", base(), [mk("highlight", quads=[quad], title="Reviewer Ørsted")], None, page0({"t": "Reviewer Ørsted"}), ["annotate.markup.title"],
        ["ISO 32000-2 12.5.6.2 Table 170 (/T is the text label, the author)"])
    add("markup/name/unique-name", base(), [mk("highlight", quads=[quad], name="review-1")], None, page0({"nm": "review-1"}), ["annotate.markup.name"],
        ["ISO 32000-2 12.5.2 Table 168 (/NM is the annotation's unique name on its page)"])
    add("markup/modified/utc", base(), [mk("highlight", quads=[quad], modified="2026-11-04T09:30:00+00:00")], None, page0({"m": "2026-11-04T09:30:00Z"}),
        ["annotate.markup.modified"], ["ISO 32000-2 12.5.2 Table 168 (/M) and 7.9.4 (dates)", DOC + " (written as given, never from the clock)"])
    add("markup/modified/offset-is-kept-as-an-instant", base(), [mk("highlight", quads=[quad], modified="2026-11-04T09:30:00+02:00")], None,
        page0({"m": "2026-11-04T07:30:00Z"}), ["annotate.markup.modified"], ["ISO 32000-2 7.9.4 (a date carries its offset from UT)"])
    for name, flags in (("print-is-the-default", None), ("invisible-and-print", 5), ("hidden-and-print", 6), ("no-view-print", 36)):
        kw = {} if flags is None else {"flags": flags}
        add(f"markup/flags/{name}", base(), [mk("highlight", quads=[quad], **kw)], None, page0({"f": 4 if flags is None else flags}), ["annotate.markup.flags"],
            ["ISO 32000-2 12.5.3 Table 167 (annotation flags)", DOC + " (/F defaults to Print)"])

    # -- rectangle, differences, caret symbol ---------------------------------------------------------------------
    add("markup/rectangle/derived-from-the-quads", base(), [mk("highlight", quads=[{"rect": q3[0]}, {"rect": q3[2]}])], None,
        page0({"rect_contains": [20, 322, 140, 372], "ap": {"bbox_equals_rect": True}}), ["annotate.markup.rectangle"],
        [DOC + " (Rectangle defaults to the bounds of the quadrilaterals; /BBox equals /Rect)"])
    add("markup/rectangle/explicit-is-used", base(), [mk("highlight", quads=[quad], rectangle=[10, 340, 200, 380])], None,
        page0({"rect_contains": [10, 340, 200, 380], "ap": {"bbox_equals_rect": True}}), ["annotate.markup.rectangle"], [S1210, DOC + " (the written /Rect is never smaller than Rectangle)"])
    add("markup/rectdiff/caret-differences", base(), [mk("caret", rectangle=[100, 200, 140, 230], rect_diff=[2, 3, 4, 5])], None,
        page0({"subtype": "Caret", "rd": [2, 3, 4, 5]}), ["annotate.markup.rectdiff"], [S1211 + " (/RD: the differences between /Rect and the caret)", DOC])
    add("markup/rectdiff/none-writes-none", base(), [mk("caret", rectangle=[100, 200, 140, 230])], None, page0({"rd": None}), ["annotate.markup.rectdiff"], [DOC])
    add("markup/rectdiff/ignored-by-other-kinds", base(), [mk("highlight", quads=[quad], rect_diff=[2, 3, 4, 5])], None, page0({"subtype": "Highlight", "rd": None}),
        ["annotate.markup.rectdiff"], [DOC + " (ignored by the other kinds)"])
    add("markup/caret/paragraph-symbol", base(), [mk("caret", rectangle=[100, 200, 130, 230], caret_symbol="paragraph")], None, page0({"sy": "P"}),
        ["annotate.markup.caret"], [S1211 + " Table 183 (/Sy /P: a new paragraph)", DOC])
    add("markup/caret/none-writes-no-symbol", base(), [mk("caret", rectangle=[100, 200, 130, 230], caret_symbol="none")], None, page0({"sy": None}),
        ["annotate.markup.caret"], [S1211 + " (/Sy defaults to /None)", DOC + " (written only when not None)"])
    add("markup/caret/symbol-ignored-by-other-kinds", base(), [mk("highlight", quads=[quad], caret_symbol="paragraph")], None, page0({"sy": None}),
        ["annotate.markup.caret"], [S1211, DOC])

    # -- popup -------------------------------------------------------------------------------------------------
    pr = [150, 250, 290, 350]
    add("markup/popup/open", base(), [mk("highlight", quads=[quad], contents="note", popup={"rect": pr, "open": True})], None,
        page0({"subtype": "Highlight", "popup_index": 1}, {"subtype": "Popup", "rect": pr, "open": True, "parent_index": 0, "p_page": 0}),
        ["annotate.markup.popup"], [S1214, DOC + " (linked both ways, appended after the markup)"])
    add("markup/popup/closed", base(), [mk("underline", quads=[quad], popup={"rect": pr, "open": False})], None,
        page0({"popup_index": 1}, {"subtype": "Popup", "rect": pr, "open": False, "parent_index": 0}), ["annotate.markup.popup"], [S1214, DOC])
    add("markup/popup/caret", base(), [mk("caret", rectangle=[100, 200, 130, 230], popup={"rect": pr, "open": False})], None,
        page0({"subtype": "Caret", "popup_index": 1}, {"subtype": "Popup", "parent_index": 0}), ["annotate.markup.popup"], [S1214, DOC])
    add("markup/popup/none-adds-none", base(), [mk("highlight", quads=[quad])], None, page0({"popup_index": None}), ["annotate.markup.popup"], [DOC])
    add("markup/popup/two-markups-two-popups", base(), [mk("highlight", quads=[quad], popup={"rect": pr, "open": False}),
                                                      mk("strikeout", quads=[quad], popup={"rect": [150, 100, 290, 200], "open": True})], None,
        page0({"subtype": "Highlight", "popup_index": 1}, {"subtype": "Popup", "parent_index": 0}, {"subtype": "StrikeOut", "popup_index": 3},
              {"subtype": "Popup", "parent_index": 2, "open": True}), ["annotate.markup.popup"], [S1214])

    # -- determinism, object numbers, incremental ------------------------------------------------------------------
    d = base()
    pdf = d.finish()
    s = size_of(pdf)
    full = {"mode": "incremental", "document_id": "00112233445566778899aabbccddeeff"}
    two = [mk("highlight", quads=[quad], name="a", popup={"rect": pr, "open": False}), mk("underline", quads=[quad], name="b", popup={"rect": [150, 100, 290, 200], "open": False})]
    add("markup/deterministic/object-numbers-follow-call-order", pdf, two, None,
        {"prefix": True, "pages": [{"annots": [{"number": s, "ap_number": s + 1, "subtype": "Highlight"}, {"number": s + 2, "subtype": "Popup"},
                                                {"number": s + 3, "ap_number": s + 4, "subtype": "Underline"}, {"number": s + 5, "subtype": "Popup"}]}]},
        ["annotate.markup.deterministic"], [DOC + " (new objects take the next free numbers in call order: the annotation, its appearance, its pop-up)",
                                           "ISO 32000-2 7.5.6 (an incremental update appends objects)"], save={"mode": "incremental"})
    add("markup/deterministic/same-bytes-incremental", pdf, two, None, {"prefix": True, "deterministic": True}, ["annotate.markup.deterministic"],
        [DOC + " (the same input and calls give the same bytes)"], save=full)
    add("markup/deterministic/same-bytes-full", pdf, two, None, {"deterministic": True}, ["annotate.markup.deterministic"], [DOC], save={"mode": "full", "document_id": "00112233445566778899aabbccddeeff"})
    add("markup/deterministic/same-bytes-without-a-document-id", pdf, two, None, {"deterministic": True, "prefix": True}, ["annotate.markup.deterministic"],
        [DOC + " (no clock, no random source: with no DocumentId the /ID is derived from the bytes)"], save={"mode": "incremental"})
    noid = pdf.replace(b"/ID [<4B49544B49544B49544B49544B49544B> <4B49544B49544B49544B49544B49544B>] ", b"")
    add("markup/deterministic/file-without-id-gets-one", noid, two, None,
        {"deterministic": True, "objects": [{"path": "ID", "length": 2}]}, ["annotate.markup.deterministic"],
        [DOC + " (a file that has no trailer /ID gets one derived from a SHA-256 of the bytes written)", "ISO 32000-2 14.4 (file identifiers)"], save={"mode": "full"})
    add("markup/deterministic/incremental-replaces-the-second-id", pdf, two, None,
        {"prefix": True, "objects": [{"path": "ID/0", "equals": "KITKITKITKITKITK"}, {"path": "ID/1", "not_equals": "KITKITKITKITKITK"}]},
        ["annotate.markup.deterministic"], ["ISO 32000-2 14.4 (the second string changes with each revision)", DOC], save={"mode": "incremental"})
    add("markup/deterministic/prefix-of-an-incremental-save", pdf, two[:1], None, {"prefix": True, "check": True}, ["annotate.markup.deterministic"],
        ["ISO 32000-2 7.5.6 (an incremental update never changes the earlier bytes)", DOC], save={"mode": "incremental"})
    signed = (DATA / "signed-base.pdf").read_bytes()
    add("markup/deterministic/earlier-signature-stays-intact", signed, [mk("highlight", quads=[quad], contents="added after signing")], None,
        {"prefix": True, "signatures": {"count": 1}, "pages": [{"annots": [{"subtype": "Widget"}, {"subtype": "Highlight"}]}]}, ["annotate.markup.deterministic"],
        ["ISO 32000-2 12.8.1 (a signature covers the byte range it names; an incremental update leaves those bytes alone)", DOC + " (an incremental save keeps every signed byte)"],
        save={"mode": "incremental"}, note="the signature is checked by openssl cms -verify over the byte range of the saved file")
    add("markup/deterministic/full-save-works-on-signed-files", signed, [mk("highlight", quads=[quad])], None, {"pages": [{"annot_count": 2}]},
        ["annotate.markup.deterministic"], [DOC + " (a full Save rewrites the file; it drops the signature's coverage)"])
    return C
