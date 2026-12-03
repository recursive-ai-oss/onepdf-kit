"""Cases of the `layout` suite for whole documents: composing, output routes, metadata, language, direction, viewer
preferences, options (feature rows `layoutdoc.*`). Expectations are construction: the test fonts' metrics
(tools/record/layout_fonts.py), the documented page arithmetic and what the file must say by ISO 32000-2.
"""

from __future__ import annotations

from .casegen import Spec
from .layout_common import FONT_FILES, COL, N, ROW, T, doc, item, page, spans, std_fonts, text, fill

DR = "onepdf-csharp docs/layout.md"
XD = "package XML documentation of OnePdf.Layout"
PROV = {"generator": "tools/gen/layout_doc*.py: the document and every expected value are written by the generator",
        "witness": "construction from the test fonts' metrics and the documented page arithmetic; the file is read back with qpdf "
                   "(--check, --json) and the kit's own reader; PDF/A and PDF/UA by veraPDF where a case says so"}
MONO = ("mono", "mono_b", "mono_i", "mono_bi")


def dcase(path, rows, refs, document, expect, inputs=MONO, files=None, **args):
    rows = [rows] if isinstance(rows, str) else rows
    ins = {k: {"path": FONT_FILES[k]} for k in inputs}
    for k in (files or {}):
        ins[k.rsplit(".", 1)[0]] = {"file": k}
    a = {"document": document}
    a.update(args)
    return Spec(id=f"own:layout/doc/{path}", suite="layout", refs=list(refs), expect=expect, args=a, op="layout_doc",
                tags=[f"feature:{r}" for r in rows], provenance=PROV, operation_extra={"inputs": ins}, files=dict(files or {}))


def base_pdf(n=1, w=100, h=100) -> bytes:
    """A small hand-written PDF with `n` empty pages, for the routes that append to an existing document."""
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", ("<< /Type /Pages /Count %d /Kids [%s] >>" % (n, " ".join(f"{3 + i} 0 R" for i in range(n)))).encode()]
    for i in range(n):
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] /Resources << >> >>".encode())
    out = b"%PDF-1.7\n"
    offs = []
    for i, o in enumerate(objs):
        offs.append(len(out))
        out += f"{i + 1} 0 obj\n".encode() + o + b"\nendobj\n"
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for o in offs:
        out += f"{o:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()
    return out


def pg(content=None, w=200, h=200, margin=0, **kw):
    return page(content, w, h, margin, **kw)


def hello(**kw):
    return doc([pg(T("Hello", 10), 200, 100, 10)], **kw)


HELLO = [text("Hello", 10, 18, page=0)]


def cases():
    return compose_cases() + output_cases() + meta_cases()


# -- compose ------------------------------------------------------------------------------------------------------

def compose_cases():
    out = []
    r = [f"{DR}, The fluent API: LayoutDocument.Compose describes pages with a header, content and footer; {XD}: header at the top, footer at the bottom, inside the margins, their height comes off the content area"]
    out.append(dcase("compose/header-content-footer", "layoutdoc.compose", r,
                     doc([pg(T("body"), 200, 200, 10, header=T("H1"), footer=T("F1"))]),
                     {"pages": 1, "checks": [text("H1", 10, 18), text("body", 10, 28), text("F1", 10, 188)],
                      "model": {"pages": [{"header": True, "footer": True, "content": True, "width": 200, "height": 200}]},
                      "pdftotext": {"order": ["H1", "body", "F1"]}}))
    out.append(dcase("compose/header-height-comes-off-the-content-area", "layoutdoc.compose", r,
                     doc([pg(COL(*[T(f"L{i}") for i in range(1, 8)]), 100, 80, 10, header=T("H"), footer=T("F"))]),
                     {"pages": 2, "checks": [text("H", 10, 18, page=0), text("L1", 10, 28, page=0), text("L4", 10, 58, page=0), text("F", 10, 68, page=0),
                                            text("H", 10, 18, page=1), text("L5", 10, 28, page=1), text("L7", 10, 48, page=1), text("F", 10, 68, page=1)]}))
    out.append(dcase("compose/two-runs-of-pages-each-start-a-page", "layoutdoc.compose", r,
                     doc([pg(T("one"), 200, 100, 10), pg(T("two"), 100, 300, 10)]),
                     {"pages": 2, "checks": [text("one", 10, 18, page=0), text("two", 10, 18, page=1)],
                      "doc": {"boxes": {"0": {"MediaBox": [0, 0, 200, 100]}, "1": {"MediaBox": [0, 0, 100, 300]}}},
                      "model": {"pages": [{"content": True, "width": 200, "height": 100}, {"content": True, "width": 100, "height": 300}]}}))
    out.append(dcase("compose/page-without-content-is-one-blank-page", "layoutdoc.compose", r,
                     doc([pg(None, 120, 80, 10)]), {"pages": 1, "checks": [{"count": {"n": 0, "ops": ["fill", "stroke", "image"], "page": 0}}],
                                                    "model": {"pages": [{"content": False}]}}))
    out.append(dcase("compose/extracted-text-follows-reading-order", "layoutdoc.compose", r,
                     doc([pg(COL(T("alpha beta"), T("gamma")), 200, 100, 10, header=T("TOP"), footer=T("END"))]),
                     {"pages": 1, "checks": [{"order": {"tokens": ["TOP", "alpha beta", "gamma", "END"]}}], "pdftotext": {"order": ["TOP", "alpha", "beta", "gamma", "END"]}}))
    return out


# -- output routes ------------------------------------------------------------------------------------------------

def output_cases():
    out = []
    r = [f"{XD}: ToBytes lays the document out and returns the file's bytes; Save(stream) and Save(path) write the file; ToPdfDocument returns it as an editable PdfDocument; Render appends to a PdfDocument or streams into a PdfDocumentWriter and answers the page count"]
    for route in ("bytes", "stream", "path", "pdf_document"):
        out.append(dcase(f"output/route-{route.replace('_', '-')}", "layoutdoc.output.bytes", r, hello(),
                         {"pages": 1, "checks": HELLO, "page_size": [200, 100]}, output=route))
    base = base_pdf(1, 100, 100)
    out.append(dcase("output/render-appends-to-a-document", "layoutdoc.output.bytes", r, hello(),
                     {"pages": 2, "pages_returned": 1, "checks": [text("Hello", 10, 18, page=1)], "invariants": False,
                      "doc": {"boxes": {"0": {"MediaBox": [0, 0, 100, 100]}, "1": {"MediaBox": [0, 0, 200, 100]}}}},
                     files={"base.pdf": base}, output="render_document"))
    two = doc([pg(T("one"), 200, 100, 10), pg(T("two"), 200, 100, 10), pg(T("three"), 200, 100, 10)])
    out.append(dcase("output/render-into-a-writer-answers-the-page-count", "layoutdoc.output.bytes", r, two,
                     {"pages": 3, "pages_returned": 3, "checks": [text("three", 10, 18, page=2)]}, output="render_writer"))
    out.append(dcase("output/render-into-a-document-answers-the-page-count", "layoutdoc.output.bytes", r, two,
                     {"pages": 4, "pages_returned": 3, "checks": [text("one", 10, 18, page=1), text("three", 10, 18, page=3)], "invariants": False},
                     files={"base.pdf": base}, output="render_document"))
    return out


# -- metadata, language, direction, viewer preferences -----------------------------------------------------------

def meta_cases():
    return metadata_cases() + language_cases() + direction_cases() + viewer_cases()


def FB(w, h, color="#808080", *dec):
    return T("", 10, 1.0, decorate=[("width", w), ("height", h), ("background", color)] + list(dec))


def one(content=None, w=200, h=100, **kw):
    return doc([pg(content if content is not None else T("x"), w, h, 0)], **kw)


def metadata_cases():
    out = []
    r = [f"{XD}: Title, Author, Subject and Keywords are the information dictionary's entries; Keywords(list) joins with \", \"; in a PDF/A or PDF/UA save they are also the XMP dc:title, dc:creator, dc:description and pdf:Keywords"]
    h = lambda **kw: hello(**kw)
    out.append(dcase("metadata/composer-sets-info", "layoutdoc.metadata", r, h(title="Quarterly report", author="A. Writer", subject="Sales", keywords="sales, q3"),
                     {"pages": 1, "checks": HELLO, "doc": {"info": {"Title": "Quarterly report", "Author": "A. Writer", "Subject": "Sales", "Keywords": "sales, q3"}},
                      "model": {"document": {"title": "Quarterly report", "author": "A. Writer", "subject": "Sales", "keywords": "sales, q3"}}}))
    out.append(dcase("metadata/composer-keywords-list", "layoutdoc.metadata", r, h(keywords=[["alpha", "beta", "gamma"]]),
                     {"pages": 1, "checks": HELLO, "doc": {"info": {"Keywords": "alpha, beta, gamma"}}, "model": {"document": {"keywords": "alpha, beta, gamma"}}}))
    out.append(dcase("metadata/document-properties-after-compose", "layoutdoc.metadata", r, h(),
                     {"pages": 1, "checks": HELLO, "doc": {"info": {"Title": "Set later", "Author": "Me", "Subject": "About", "Keywords": "k1, k2"}},
                      "model": {"document": {"title": "Set later", "author": "Me", "subject": "About", "keywords": "k1, k2"}}},
                     after=[["title", "Set later"], ["author", "Me"], ["subject", "About"], ["keywords", "k1, k2"]]))
    out.append(dcase("metadata/set-keywords-from-a-list", "layoutdoc.metadata", r, h(),
                     {"pages": 1, "checks": HELLO, "doc": {"info": {"Keywords": "one, two"}}, "model": {"document": {"keywords": "one, two"}}},
                     after=[["set_keywords", ["one", "two"]]]))
    out.append(dcase("metadata/set-keywords-skips-empty-items", "layoutdoc.metadata", r, h(),
                     {"pages": 1, "checks": HELLO, "doc": {"info": {"Keywords": "one, two"}}, "model": {"document": {"keywords": "one, two"}}},
                     after=[["set_keywords", ["one", "", "two", ""]]]))
    out.append(dcase("metadata/set-keywords-empty-list-clears", "layoutdoc.metadata", r, h(keywords="was, here"),
                     {"pages": 1, "checks": HELLO, "doc": {"info_absent": ["Keywords"]}, "model": {"document": {"keywords": None}}},
                     after=[["set_keywords", []]]))
    out.append(dcase("metadata/none-set-writes-none", "layoutdoc.metadata", r, h(),
                     {"pages": 1, "checks": HELLO, "doc": {"info_absent": ["Title", "Author", "Subject", "Keywords"]}, "model": {"document": {"title": None, "author": None, "subject": None, "keywords": None}}}))
    out.append(dcase("metadata/non-ascii-values", "layoutdoc.metadata", r, h(title="Gr\u00f6\u00dfe \u2013 \u65e5\u672c", author="Zo\u00eb"),
                     {"pages": 1, "checks": HELLO, "doc": {"info": {"Title": "Gr\u00f6\u00dfe \u2013 \u65e5\u672c", "Author": "Zo\u00eb"}}}))
    pa = {"pdf_a": {"part": "part2", "conformance": "b"}}
    out.append(dcase("metadata/xmp-in-a-pdfa-save", "layoutdoc.metadata", r, h(title="Quarterly report", author="A. Writer", subject="Sales", keywords="sales, q3"),
                     {"pages": 1, "checks": HELLO, "verapdf": "2b",
                      "doc": {"info": {"Title": "Quarterly report", "Author": "A. Writer", "Subject": "Sales", "Keywords": "sales, q3"},
                              "xmp": {"dc:title": "Quarterly report", "dc:creator": "A. Writer", "dc:description": "Sales", "pdf:Keywords": "sales, q3"}}}, save=pa))
    out.append(dcase("metadata/xmp-keywords-from-a-list", "layoutdoc.metadata", r, h(title="T", keywords=[["x", "y"]]),
                     {"pages": 1, "checks": HELLO, "doc": {"xmp": {"pdf:Keywords": "x, y"}}}, save=pa))
    return out


def language_cases():
    out = []
    r = [f"{XD}: Language is a BCP 47 tag, the catalog's /Lang and the language every structure element inherits; elements override it with Language ({DR}: /Lang is written where it differs from the surrounding content)"]
    para = lambda t, *dec: T(t, 10, 1.0, decorate=list(dec))
    out.append(dcase("language/catalog-lang", "layoutdoc.language", r, one(language="en-GB"), {"pages": 1, "doc": {"catalog": {"Lang": "en-GB"}}, "model": {"document": {"language": "en-GB"}}}))
    out.append(dcase("language/set-after-compose", "layoutdoc.language", r, one(), {"pages": 1, "doc": {"catalog": {"Lang": "de"}}, "model": {"document": {"language": "de"}}}, after=[["language", "de"]]))
    out.append(dcase("language/none-writes-no-lang", "layoutdoc.language", r, one(), {"pages": 1, "doc": {"catalog_absent": ["Lang"]}, "model": {"document": {"language": None}}}))
    out.append(dcase("language/element-override", "layoutdoc.language", r,
                     doc([pg(COL(para("plain"), para("bonjour", ("language", "fr"))), 200, 100, 0)], language="en"),
                     {"pages": 1, "doc": {"catalog": {"Lang": "en"}, "struct": {"has": [{"S": "P", "text": "bonjour", "eff_lang": "fr"}, {"S": "P", "text": "plain", "eff_lang": "en"}]}}}))
    out.append(dcase("language/same-as-document-writes-no-element-lang", "layoutdoc.language", r,
                     doc([pg(para("same", ("language", "en")), 200, 100, 0)], language="en"),
                     {"pages": 1, "doc": {"struct": {"has": [{"S": "P", "text": "same", "Lang": None}]}}}))
    out.append(dcase("language/nested-inheritance", "layoutdoc.language", r,
                     doc([pg(COL(COL(para("inner"), decorate=[("language", "es")]), para("outer")), 200, 100, 0)], language="en"),
                     {"pages": 1, "doc": {"struct": {"has": [{"S": "P", "text": "inner", "eff_lang": "es"}, {"S": "P", "text": "outer", "eff_lang": "en"}]}}}))
    return out


def direction_cases():
    out = []
    rd = [f"{DR}, Tagging and direction: LayoutDocument.Direction (or a section's) mirrors everything that has a start and an end: rows run right to left, table columns, Start/End alignment, PaddingStart/End; Left and Right stay physical, and so do page margins"]
    GREY, RED = "#808080", "#ff0000"

    def row():
        return ROW(item(FB(40, 10, GREY), 40), item(FB(60, 10, RED), 60))
    ltr = [fill((0, 0, 40, 10), GREY), fill((40, 0, 100, 10), RED)]
    rtl = [fill((160, 0, 200, 10), GREY), fill((100, 0, 160, 10), RED)]
    out.append(dcase("direction/default-is-left-to-right", "layoutdoc.direction", rd, one(row()), {"pages": 1, "checks": ltr, "model": {"document": {"direction": "LeftToRight"}}}))
    out.append(dcase("direction/document-right-to-left-call", "layoutdoc.direction", rd, one(row(), direction="rtl"),
                     {"pages": 1, "checks": rtl, "model": {"document": {"direction": "RightToLeft"}}}))
    out.append(dcase("direction/document-direction-enum", "layoutdoc.direction", rd, one(row(), direction="right_to_left"),
                     {"pages": 1, "checks": rtl, "model": {"document": {"direction": "RightToLeft"}}}))
    out.append(dcase("direction/document-direction-left-to-right-enum", "layoutdoc.direction", rd, one(row(), direction="left_to_right"),
                     {"pages": 1, "checks": ltr, "model": {"document": {"direction": "LeftToRight"}}}))
    out.append(dcase("direction/document-direction-set-after-compose", "layoutdoc.direction", rd, one(row()),
                     {"pages": 1, "checks": rtl, "model": {"document": {"direction": "RightToLeft"}}}, after=[["direction", "right_to_left"]]))
    out.append(dcase("direction/page-right-to-left-in-a-left-to-right-document", "layoutdoc.direction", rd,
                     doc([pg(row(), 200, 100, 0), pg(row(), 200, 100, 0, direction="rtl")]),
                     {"pages": 2, "checks": [fill(b, c, page=0) for b, c in zip([(0, 0, 40, 10), (40, 0, 100, 10)], (GREY, RED))] + [fill(b, c, page=1) for b, c in zip([(160, 0, 200, 10), (100, 0, 160, 10)], (GREY, RED))],
                      "model": {"pages": [{"direction": None}, {"direction": "RightToLeft"}]}}))
    out.append(dcase("direction/page-direction-enum", "layoutdoc.direction", rd, doc([pg(row(), 200, 100, 0, direction="right_to_left")]),
                     {"pages": 1, "checks": rtl, "model": {"pages": [{"direction": "RightToLeft"}]}}))
    out.append(dcase("direction/page-left-to-right-in-a-right-to-left-document", "layoutdoc.direction", rd,
                     doc([pg(row(), 200, 100, 0), pg(row(), 200, 100, 0, direction="left_to_right")], direction="rtl"),
                     {"pages": 2, "checks": [fill(b, c, page=0) for b, c in zip([(160, 0, 200, 10), (100, 0, 160, 10)], (GREY, RED))] + [fill(b, c, page=1) for b, c in zip([(0, 0, 40, 10), (40, 0, 100, 10)], (GREY, RED))],
                      "model": {"pages": [{"direction": None}, {"direction": "LeftToRight"}]}}))
    ab = lambda *f: T("ab", 10, 1.0, *f)
    out.append(dcase("direction/start-alignment-follows-direction", "layoutdoc.direction", rd + [f"{XD}: Start is the left edge / the right edge"],
                     doc([pg(COL(ab(["align_start"]), ab(["align_end"])), 200, 100, 0)], direction="rtl"),
                     {"pages": 1, "checks": [text("ab", 188, 8), text("ab", 0, 18)]}))
    out.append(dcase("direction/start-alignment-left-to-right", "layoutdoc.direction", rd,
                     doc([pg(COL(ab(["align_start"]), ab(["align_end"])), 200, 100, 0)]),
                     {"pages": 1, "checks": [text("ab", 0, 8), text("ab", 188, 18)]}))
    out.append(dcase("direction/left-and-right-stay-physical", "layoutdoc.direction", rd,
                     doc([pg(COL(ab(["align_left"]), ab(["align_right"])), 200, 100, 0)], direction="rtl"),
                     {"pages": 1, "checks": [text("ab", 0, 8), text("ab", 188, 18)]}))
    out.append(dcase("direction/padding-start-flips", "layoutdoc.direction", rd,
                     doc([pg(T("ab", 10, 1.0, ["align_start"], decorate=[("padding_start", 10)]), 200, 100, 0)], direction="rtl"),
                     {"pages": 1, "checks": [text("ab", 178, 8)]}))
    out.append(dcase("direction/margin-end-flips", "layoutdoc.direction", rd,
                     doc([pg(T("ab", 10, 1.0, ["align_end"], decorate=[("margin_end", 20)]), 200, 100, 0)], direction="rtl"),
                     {"pages": 1, "checks": [text("ab", 20, 8)]}))
    out.append(dcase("direction/page-margins-stay-physical", "layoutdoc.direction", rd,
                     doc([pg(ab(["align_start"]), 200, 100, [5, 30, 5, 10])], direction="rtl"),
                     {"pages": 1, "checks": [text("ab", 158, 13)]}))
    out.append(dcase("direction/page-margins-left-to-right", "layoutdoc.direction", rd,
                     doc([pg(ab(["align_start"]), 200, 100, [5, 30, 5, 10])]),
                     {"pages": 1, "checks": [text("ab", 10, 13)]}))
    tab = lambda: N(table={"columns": [{"constant": 100}, {"constant": 100}], "cell_padding": 0, "rows": [{"cells": [T("A"), T("B")]}]})
    out.append(dcase("direction/table-columns-left-to-right", "layoutdoc.direction", rd, one(tab()), {"pages": 1, "checks": [text("A", 0, 8), text("B", 100, 8)]}))
    out.append(dcase("direction/table-columns-mirror", "layoutdoc.direction", rd, one(tab(), direction="rtl"), {"pages": 1, "checks": [text("A", 194, 8), text("B", 94, 8)]}))
    out.append(dcase("direction/element-direction-inside-a-right-to-left-document", "layoutdoc.direction", rd + [f"{DR}: an element marked LeftToRight inside a right-to-left document stays left to right"],
                     doc([pg(COL(row(), N(decorate=[("direction", "left_to_right")], row={"items": [item(FB(40, 10, GREY), 40), item(FB(60, 10, RED), 60)]})), 200, 100, 0)], direction="rtl"),
                     {"pages": 1, "checks": rtl + [fill((0, 10, 40, 20), GREY), fill((40, 10, 100, 20), RED)]}))
    return out


def viewer_cases():
    out = []
    r = [f"{XD}: ViewerPreferences writes the catalog's /ViewerPreferences (ISO 32000-2 12.2, Table 147); DisplayDocTitle is still set from Title when the preferences leave it unset; print page ranges are one-based and inclusive"]
    three = lambda **kw: doc([pg(COL(T("p1"), N(page_break={}), T("p2"), N(page_break={}), T("p3")), 100, 100, 0)], **kw)
    out.append(dcase("viewerprefs/window-flags", "layoutdoc.viewerprefs", r,
                     three(viewer_preferences={"hide_toolbar": True, "hide_menubar": True, "hide_window_ui": True, "fit_window": True, "center_window": True, "display_doc_title": True}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"HideToolbar": True, "HideMenubar": True, "HideWindowUI": True, "FitWindow": True, "CenterWindow": True, "DisplayDocTitle": True}}},
                      "model": {"document": {"viewer_preferences": True}}}))
    out.append(dcase("viewerprefs/flags-false", "layoutdoc.viewerprefs", r,
                     three(viewer_preferences={"hide_toolbar": False, "fit_window": False}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"HideToolbar": False, "FitWindow": False}}}}))
    out.append(dcase("viewerprefs/print-scaling-none", "layoutdoc.viewerprefs", r, three(viewer_preferences={"print_scaling": "none"}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"PrintScaling": "/None"}}}}))
    out.append(dcase("viewerprefs/print-scaling-app-default", "layoutdoc.viewerprefs", r, three(viewer_preferences={"print_scaling": "app_default"}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"PrintScaling": "/AppDefault"}}}}))
    for d in ("simplex", "duplex_flip_short_edge", "duplex_flip_long_edge"):
        name = {"simplex": "Simplex", "duplex_flip_short_edge": "DuplexFlipShortEdge", "duplex_flip_long_edge": "DuplexFlipLongEdge"}[d]
        out.append(dcase(f"viewerprefs/duplex-{d.replace('_', '-')}", "layoutdoc.viewerprefs", r, three(viewer_preferences={"duplex": d}),
                         {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"Duplex": "/" + name}}}}))
    out.append(dcase("viewerprefs/copies-and-tray", "layoutdoc.viewerprefs", r, three(viewer_preferences={"num_copies": 3, "pick_tray_by_pdf_size": True}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"NumCopies": 3, "PickTrayByPDFSize": True}}}}))
    out.append(dcase("viewerprefs/print-page-range", "layoutdoc.viewerprefs", r, three(viewer_preferences={"print_page_range": [[1, 1], [3, 3]]}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"PrintPageRange": [1, 1, 3, 3]}}}}))
    out.append(dcase("viewerprefs/areas-and-clips", "layoutdoc.viewerprefs", r,
                     three(viewer_preferences={"print_area": "trim_box", "print_clip": "crop_box", "view_area": "bleed_box", "view_clip": "art_box"}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"PrintArea": "/TrimBox", "PrintClip": "/CropBox", "ViewArea": "/BleedBox", "ViewClip": "/ArtBox"}}}}))
    out.append(dcase("viewerprefs/set-after-compose", "layoutdoc.viewerprefs", r, three(),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"NumCopies": 2}}}, "model": {"document": {"viewer_preferences": True}}},
                     after=[["viewer_preferences", {"num_copies": 2}]]))
    out.append(dcase("viewerprefs/none-writes-none", "layoutdoc.viewerprefs", r, three(), {"pages": 3, "model": {"document": {"viewer_preferences": False}}}))
    out.append(dcase("viewerprefs/display-doc-title-follows-the-title", "layoutdoc.viewerprefs", r, three(title="A title", viewer_preferences={"num_copies": 2}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"DisplayDocTitle": True, "NumCopies": 2}}}}))
    out.append(dcase("viewerprefs/explicit-display-doc-title-wins", "layoutdoc.viewerprefs", r, three(title="A title", viewer_preferences={"display_doc_title": False}),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"DisplayDocTitle": False}}}}))
    out.append(dcase("viewerprefs/title-alone-sets-display-doc-title", "layoutdoc.viewerprefs", r, three(title="A title"),
                     {"pages": 3, "doc": {"catalog": {"ViewerPreferences": {"DisplayDocTitle": True}}}}))
    for name, vp in (("zero-copies", {"num_copies": 0}), ("range-beyond-the-pages", {"print_page_range": [[2, 4]]}), ("reversed-range", {"print_page_range": [[3, 1]]}),
                     ("overlapping-ranges", {"print_page_range": [[1, 2], [2, 3]]})):
        out.append(dcase(f"viewerprefs/refused-{name}", "layoutdoc.viewerprefs", r + ["print-preferences.md, Errors: a copy count below 1, or an empty, reversed, overlapping or out-of-range page range throws ArgumentException"],
                         three(viewer_preferences=vp), {"refused": {"kind": "argument"}}))
    return out


