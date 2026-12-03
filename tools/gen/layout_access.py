"""Cases of the `layout` suite for the tagging of laid-out documents (feature rows `layoutaccess.*`): the structure the element
tree becomes, headings, alternate text, artifacts and language, structure groups, the PDF/UA-1 and PDF/A level A saves judged by
veraPDF, and the round trip (structure tree and extracted text read back against the element tree).

Expectations come from the tagging table of the library's public layout documentation, ISO 32000-2 14.7 and 14.8 (structure
types, marked content, artifacts), ISO 14289-1 and ISO 19005-2/-3; the file is read with qpdf and the kit's own reader and
judged by veraPDF where a case says so.
"""

from __future__ import annotations

from .layout_common import COL, N, ROW, T, doc, text
from .layout_doc import DR, MONO, XD, dcase, pg

TAG = f"{DR}, Tagging and direction"
ISO = "ISO 32000-2 14.7 (logical structure) and 14.8 (tagged PDF)"
BR = lambda: N(page_break={})
UA = "ISO 14289-1 (PDF/UA-1)"
LIST = lambda *items, **kw: N(list={"items": [{**i} for i in items], **kw})
LI = lambda t, **kw: {**T(t, 10, 1.0), **kw}


def P(content, w=200, h=200, margin=10, **kw):
    return pg(content, w, h, margin, **kw)


def D(content, **kw):
    """A titled, English document of one page, so that it can also be saved as PDF/UA."""
    kw.setdefault("title", "Kit report")
    kw.setdefault("language", "en")
    return doc([P(content)], **kw)


def chain(*types, **props):
    return {"S": list(types), **props}


def cases():
    return (structure_cases() + heading_cases() + alt_cases() + group_cases() + pdfua_cases() + roundtrip_cases())


# -- structure -----------------------------------------------------------------------------------------------------

def structure_cases():
    out = []
    r = [f"{TAG}: the structure tree is written from the element tree while the pages are drawn ({ISO})"]
    row = "layoutaccess.structure"
    out.append(dcase("access/structure/paragraph", row, r, D(T("Hello")), {"pages": 1, "checks": [text("Hello", 10, 18)], "doc": {"struct": {"chains": [chain("P", text="Hello")], "count": {"P": 1}}}}))
    two = COL(T("one"), T("two"))
    out.append(dcase("access/structure/each-text-is-a-paragraph", row, r, D(two), {"pages": 1, "doc": {"struct": {"count": {"P": 2}, "chains": [chain("P", text="one"), chain("P", text="two")]}}}))
    tbl = N(table={"columns": [{"constant": 50}, {"constant": 50}],
                   "header": [{"cells": [T("Name"), T("Qty")]}],
                   "rows": [{"cells": [T("apple"), T("3")]}, {"cells": [T("pear"), T("4")]}],
                   "footer": [{"cells": [T("sum"), T("7")]}]})
    out.append(dcase("access/structure/table", row, r, D(tbl),
                     {"pages": 1, "doc": {"struct": {"count": {"Table": 1, "THead": 1, "TBody": 1, "TFoot": 1, "TR": 4},
                                                     "chains": [chain("Table", "THead", "TR", "TH", Scope="/Column"), chain("Table", "THead", "TR", "TH", "P", text="Name"), chain("Table", "THead", "TR", "TH", "P", text="Qty"),
                                                                chain("Table", "TBody", "TR", "TD", "P", text="apple"), chain("Table", "TBody", "TR", "TD", "P", text="4"),
                                                                chain("Table", "TFoot", "TR", "TD", "P", text="sum")]}}}))
    out.append(dcase("access/structure/bulleted-list", row, r, D(LIST(LI("first"), LI("second"), bulleted=True)),
                     {"pages": 1, "doc": {"struct": {"count": {"L": 1, "LI": 2, "Lbl": 2, "LBody": 2},
                                                     "chains": [chain("L", "LI", "Lbl"), chain("L", "LI", "LBody", "P", text="first"), chain("L", "LI", "LBody", "P", text="second")]}}}))
    out.append(dcase("access/structure/numbered-list", row, r + ["ISO 32000-2 Table 380: /ListNumbering /Decimal"], D(LIST(LI("first"), LI("second"), numbered=True)),
                     {"pages": 1, "doc": {"struct": {"count": {"L": 1, "LI": 2}, "has": [{"S": "L", "ListNumbering": "/Decimal"}]}}}))
    out.append(dcase("access/structure/custom-list-marker-is-the-label", row, r, D(LIST({**T("body", 10, 1.0), "marker": "A)"}, bulleted=True)),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("L", "LI", "Lbl", text="A)"), chain("L", "LI", "LBody", "P", text="body")]}}}))
    out.append(dcase("access/structure/nested-list-sits-in-the-body", row, r,
                     D(LIST({"column": {"items": [T("outer"), LIST(LI("inner"), bulleted=True)]}}, bulleted=True)),
                     {"pages": 1, "doc": {"struct": {"count": {"L": 2}, "chains": [chain("L", "LI", "LBody", "L", "LI", "LBody", "P", text="inner")]}}}))
    out.append(dcase("access/structure/link-holds-what-it-covers", row, r, D(N(decorate=[("hyperlink", "https://example.com/")], **T("a web page"))),
                     {"pages": 1, "checks": [{"link": {"uri": "https://example.com/", "contents": "a web page"}}],
                      "doc": {"struct": {"chains": [chain("Link", text="a web page", objr=1)]}}}))
    out.append(dcase("access/structure/link-to-anchor", row, r, D(COL(N(decorate=[("anchor", "top")], **T("Top")), N(decorate=[("link_to_anchor", "top")], **T("back")))),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("Link", text="back", objr=1)]}}}))
    out.append(dcase("access/structure/picture-is-a-figure", row, r + ["an image is a Figure whose /Alt is the AltText"], D(N(picture={"input": "red"}, decorate=[("alt_text", "A red square")])),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("Figure", Alt="A red square")]}}}, inputs=MONO + ("red",)))
    out.append(dcase("access/structure/picture-without-alt-is-noted", row, r + ["an image without AltText that is not an artifact is a LayoutDiagnostic, once per element"], D(N(picture={"input": "red"})),
                     {"pages": 1, "diagnostics": {"expect": [{"message_contains": "AltText"}]}}, inputs=MONO + ("red",)))
    # Artifacts: header, footer, background, foreground, boxes, borders, backgrounds and the debug overlay stay out of the structure tree.
    GREY, RED = "#808080", "#ff0000"
    art = lambda **kw: doc([pg(T("body"), 200, 100, 10, **kw)], title="Kit report", language="en")
    out.append(dcase("access/structure/header-and-footer-are-artifacts", row, r + ["Header, footer, background and foreground are pagination artifacts"],
                     art(header=T("H"), footer=T("F")),
                     {"pages": 1, "checks": [text("H", 10, 18, artifact=True), text("F", 10, 88, artifact=True), text("body", 10, 28, artifact=False)],
                      "doc": {"struct": {"count": {"P": 1}, "chains": [chain("P", text="body")]}, "all_marked": True}}))
    out.append(dcase("access/structure/background-and-foreground-are-artifacts", row, r,
                     art(background=N(box={}, decorate=[("width", 20), ("height", 20), ("background", GREY)]), foreground=N(box={}, decorate=[("width", 10), ("height", 10), ("background", RED)])),
                     {"pages": 1, "checks": [{"fill": {"bbox": [0, 0, 20, 20], "color": GREY, "artifact": True}}, {"fill": {"bbox": [0, 0, 10, 10], "color": RED, "artifact": True}}],
                      "doc": {"struct": {"count": {"P": 1}}, "all_marked": True}, "overlap_ok": True}))
    out.append(dcase("access/structure/borders-and-backgrounds-are-artifacts", row, r,
                     D(T("boxed", 10, 1.0, decorate=[("padding", 3), ("border", 1, "#000000"), ("background", GREY)])),
                     {"pages": 1, "checks": [text("boxed", 14, 22, artifact=False), {"fill": {"color": GREY, "artifact": True}}, {"count": {"n": 0, "ops": ["fill", "stroke"], "artifact": False}}],
                      "doc": {"struct": {"count": {"P": 1}}, "all_marked": True}, "overlap_ok": True}))
    out.append(dcase("access/structure/every-mark-is-content-or-artifact", row, r + ["Nothing is ever left untagged: every painted mark is tagged content or an artifact"],
                     D(COL(T("Intro", 10, 1.0, decorate=[("heading", 1)]), T("text", 10, 1.0, decorate=[("background", GREY)]), tbl, LIST(LI("x"), bulleted=True))),
                     {"pages": 1, "doc": {"all_marked": True, "struct": {"has": [{"S": "H1"}, {"S": "Table"}, {"S": "L"}]}}, "invariants": False}))
    long = COL(*[T(f"line {i}") for i in range(1, 9)])
    para = T("aa bb cc dd ee ff gg hh", 10, 1.0, decorate=[("width", 12)])
    out.append(dcase("access/structure/split-paragraph-is-one-element", row, r + ["An element that splits over pages stays one structure element with content on each page"],
                     doc([pg(para, 40, 40, 10)], title="Kit report", language="en"),
                     {"pages": 4, "invariants": False, "doc": {"struct": {"count": {"P": 1}}}}))
    rows = [{"cells": [T(f"r{i}"), T(f"v{i}")]} for i in range(1, 9)]
    rep = N(table={"cell_padding": 0, "columns": [{"constant": 40}, {"constant": 40}], "header": [{"cells": [T("H1"), T("H2")]}], "rows": rows})
    out.append(dcase("access/structure/repeated-header-rows-are-artifacts", row, r + ["Repeated table rows: the header rows are structure on the table's first page and artifacts on the pages that repeat them"],
                     doc([pg(rep, 100, 60, 10)], title="Kit report", language="en"),
                     {"pages": 3, "invariants": False, "checks": [text("H1", 10, 18, page=0, artifact=False), text("H1", 10, 18, page=1, artifact=True), text("H1", 10, 18, page=2, artifact=True)],
                      "doc": {"struct": {"count": {"Table": 1, "THead": 1}}, "all_marked": True}}))
    out.append(dcase("access/structure/footer-rows-are-structure-on-the-last-page-only", row, r,
                     doc([pg(N(table={"cell_padding": 0, "columns": [{"constant": 40}, {"constant": 40}], "rows": rows, "footer": [{"cells": [T("F1"), T("F2")]}]}), 100, 60, 10)], title="Kit report", language="en"),
                     {"pages": 3, "invariants": False, "doc": {"struct": {"count": {"Table": 1, "TFoot": 1}}, "all_marked": True}}))
    out.append(dcase("access/structure/untagged-in-memory-render", row, r + ["A document built in memory with Render(PdfDocument) cannot write a structure tree and is untagged"],
                     D(T("x")), {"pages": 2, "invariants": False, "doc": {"struct": False}}, output="render_document", files={"base.pdf": _base()}))
    return out


def _base():
    from .layout_doc import base_pdf
    return base_pdf(1, 100, 100)


# -- headings ------------------------------------------------------------------------------------------------------

def heading_cases():
    out = []
    row = "layoutaccess.headings"
    r = [f"{XD}: Slot.Heading makes the content a heading of level 1 to 6, the structure type H1 to H6, and keeps it with what follows; {TAG}"]
    hs = COL(*[T(f"head{n}", 10, 1.0, decorate=[("heading", n)]) for n in range(1, 7)])
    out.append(dcase("access/headings/levels-one-to-six", row, r, D(hs), {"pages": 1, "doc": {"struct": {"flat": ["Document"] + [f"H{n}" for n in range(1, 7)],
                                                                                              "chains": [chain(f"H{n}", text=f"head{n}") for n in range(1, 7)]}}}))
    out.append(dcase("access/headings/keep-with-next", row, r, doc([pg(COL(T("l1"), T("l2"), T("l3"), T("Head", 10, 1.0, decorate=[("heading", 1)]), T("para")), 100, 60, 10)], title="t", language="en"),
                     {"pages": 2, "checks": [text("l3", 10, 38, page=0), text("Head", 10, 18, page=1), text("para", 10, 28, page=1)], "invariants": False}))
    out.append(dcase("access/headings/without-following-content-stays", row, r, doc([pg(COL(T("l1"), T("l2"), T("l3"), T("Head", 10, 1.0, decorate=[("heading", 1)])), 100, 60, 10)], title="t", language="en"),
                     {"pages": 1, "checks": [text("Head", 10, 48, page=0)], "invariants": False}))
    rt = [f"{XD}: Slot.Heading(level, inToc, tocTitle): a heading a table of contents lists under another text or leaves out"]
    toc = lambda *heads: D(COL(T("Contents"), N(toc_doc={}), BR(), *heads))
    h = lambda t, **kw: T(t, 10, 1.0, decorate=[("heading", 1, *kw.get("args", []))])
    out.append(dcase("access/headings/in-the-contents-by-default", row, rt, toc(h("Alpha"), BR(), h("Beta")),
                     {"pages": 3, "invariants": False, "doc": {"tokens": {"Alpha": 2, "Beta": 2}}}))
    out.append(dcase("access/headings/left-out-of-the-contents", row, rt, toc(h("Alpha", args=[False]), BR(), h("Beta")),
                     {"pages": 3, "invariants": False, "doc": {"tokens": {"Alpha": 1, "Beta": 2}}}))
    out.append(dcase("access/headings/listed-under-another-text", row, rt, toc(h("Alpha", args=[True, "Short"]), BR(), h("Beta")),
                     {"pages": 3, "invariants": False, "doc": {"tokens": {"Alpha": 1, "Short": 1, "Beta": 2}, "struct": {"chains": [chain("H1", text="Alpha")]}}}))
    out.append(dcase("access/headings/title", row, r + [f"{XD}: Slot.Title marks the content as a title (structure type Title, PDF 2.0)"], D(T("Cover", 10, 1.0, decorate=[("title",)])),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("Title", text="Cover")]}}}))
    return out


# -- alternate text, artifacts, language -----------------------------------------------------------------------------------

def alt_cases():
    out = []
    row = "layoutaccess.alt"
    GREY = "#808080"
    r = [f"{XD}: Slot.AltText describes the content, which becomes one figure with that description; Slot.Artifact keeps content out of the structure tree; Slot.Language sets a BCP 47 language; {TAG}"]
    out.append(dcase("access/alt/text-becomes-one-figure", row, r, D(N(decorate=[("alt_text", "A chart of sales")], column={"items": [T("axis"), T("bars")]})),
                     {"pages": 1, "doc": {"struct": {"count": {"Figure": 1, "P": 0}, "chains": [chain("Figure", Alt="A chart of sales")]}, "all_marked": True}}))
    out.append(dcase("access/alt/figure-content-is-in-the-tree-once", row, r, D(COL(T("before"), N(decorate=[("alt_text", "Logo")], **T("brand")), T("after"))),
                     {"pages": 1, "doc": {"struct": {"count": {"Figure": 1, "P": 2}, "chains": [chain("Figure", Alt="Logo"), chain("P", text="before"), chain("P", text="after")]}}}))
    out.append(dcase("access/alt/artifact-stays-out-of-the-tree", row, r, D(COL(T("kept"), N(decorate=[("artifact",)], **T("ornament")))),
                     {"pages": 1, "checks": [text("kept", 10, 18, artifact=False), text("ornament", 10, 28, artifact=True)], "doc": {"struct": {"count": {"P": 1}}, "all_marked": True}}))
    out.append(dcase("access/alt/artifact-covers-everything-inside", row, r, D(COL(T("kept"), N(decorate=[("artifact",)], column={"items": [T("a"), T("b")]}))),
                     {"pages": 1, "checks": [text("a", 10, 28, artifact=True), text("b", 10, 38, artifact=True)], "doc": {"struct": {"count": {"P": 1}}, "all_marked": True}}))
    out.append(dcase("access/alt/artifact-box-paints-as-an-artifact", row, r, D(COL(T("kept"), N(box={}, decorate=[("artifact",), ("width", 20), ("height", 10), ("background", GREY)]))),
                     {"pages": 1, "checks": [{"fill": {"color": GREY, "artifact": True}}], "doc": {"struct": {"count": {"P": 1}}, "all_marked": True}, "overlap_ok": True}))
    out.append(dcase("access/alt/language-of-an-element", row, r, D(COL(T("hello"), N(decorate=[("language", "de-CH")], **T("gruezi")))),
                     {"pages": 1, "doc": {"catalog": {"Lang": "en"}, "struct": {"chains": [chain("P", text="hello", eff_lang="en"), chain("P", text="gruezi", Lang="de-CH", eff_lang="de-CH")]}}}))
    out.append(dcase("access/alt/language-is-written-where-it-differs", row, r + ["/Lang is written where it differs from the surrounding content"], D(COL(T("hello"), N(decorate=[("language", "en")], **T("same")))),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("P", text="same", eff_lang="en")], "no_lang_on": ["same"]}}}))
    out.append(dcase("access/alt/language-covers-the-elements-inside", row, r, D(N(decorate=[("language", "fr")], column={"items": [T("un"), T("deux")]})),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("P", text="un", eff_lang="fr"), chain("P", text="deux", eff_lang="fr")]}}}))
    out.append(dcase("access/alt/language-of-a-heading", row, r, D(T("Titre", 10, 1.0, decorate=[("heading", 1), ("language", "fr")])),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("H1", text="Titre", eff_lang="fr")]}}}))
    out.append(dcase("access/alt/language-outside-a-heading", row, r, D(N(decorate=[("language", "fr"), ("heading", 1)], **T("Titre"))),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("H1", text="Titre", eff_lang="fr")]}}}))
    out.append(dcase("access/alt/alt-text-and-language-on-one-element", row, r, D(N(decorate=[("alt_text", "Logo de la marque"), ("language", "fr")], **T("marque"))),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("Figure", Alt="Logo de la marque", eff_lang="fr")]}}}))
    # The save refuses what the document itself must provide, and the clean version passes veraPDF.
    fig = lambda alt: D(COL(T("Intro", 10, 1.0, decorate=[("heading", 1)]), N(picture={"input": "red"}, decorate=[("width", 40)] + ([("alt_text", alt)] if alt else []))))
    out.append(dcase("access/alt/figure-with-alt-text-passes-pdfua", row, r + [UA + " 7.3: a figure has alternate text"], fig("A red square"),
                     {"pages": 1, "invariants": False, "verapdf": "ua1"}, inputs=MONO + ("red",), save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/alt/figure-without-alt-text-is-refused", row, r + [UA + " 7.3: a figure has alternate text"], fig(None),
                     {"refused": {"kind": "pdf", "message_contains": ["7.3"]}}, inputs=MONO + ("red",), save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/alt/artifact-image-needs-no-alt-text", row, r + [UA + " 7.3: decoration is an artifact"], D(COL(T("Intro", 10, 1.0, decorate=[("heading", 1)]), N(picture={"input": "red"}, decorate=[("width", 40), ("artifact",)]))),
                     {"pages": 1, "invariants": False, "verapdf": "ua1"}, inputs=MONO + ("red",), save={"pdf_ua": {"part": "part1"}}))
    return out


# -- structure groups --------------------------------------------------------------------------------------------------

def group_cases():
    out = []
    row = "layoutaccess.group"
    r = [f"{XD}: Slot.Group(type) groups the content in a structure element of the type Sect, Div, Part, BlockQuote, Aside, FENote or Title; Aside, Footnote and Title are shorthands; {TAG}"]
    for typ in ("Sect", "Div", "Part", "BlockQuote", "Aside", "FENote"):
        out.append(dcase(f"access/group/{typ.lower()}", row, r, D(N(decorate=[("group", typ)], column={"items": [T("inner one"), T("inner two")]})),
                         {"pages": 1, "doc": {"struct": {"count": {typ: 1}, "chains": [chain(typ, "P", text="inner one"), chain(typ, "P", text="inner two")]}}}))
    # A title holds its text as its own content, as a heading does.
    out.append(dcase("access/group/title", row, r, D(N(decorate=[("group", "Title")], **T("Cover page"))), {"pages": 1, "doc": {"struct": {"count": {"Title": 1}, "chains": [chain("Title", text="Cover page")]}}}))
    out.append(dcase("access/group/aside-shorthand", row, r, D(COL(T("body"), N(decorate=[("aside",)], **T("side")))), {"pages": 1, "doc": {"struct": {"chains": [chain("Aside", "P", text="side")]}}}))
    out.append(dcase("access/group/footnote-shorthand", row, r, D(COL(T("body"), N(decorate=[("footnote",)], **T("note")))), {"pages": 1, "doc": {"struct": {"chains": [chain("FENote", "P", text="note")]}}}))
    out.append(dcase("access/group/title-shorthand", row, r, D(N(decorate=[("title",)], **T("Cover"))), {"pages": 1, "doc": {"struct": {"chains": [chain("Title", text="Cover")]}}}))
    out.append(dcase("access/group/nests", row, r, D(N(decorate=[("group", "Sect")], column={"items": [N(decorate=[("group", "Div")], **T("deep")), T("shallow")]})),
                     {"pages": 1, "doc": {"struct": {"chains": [chain("Sect", "Div", "P", text="deep"), chain("Sect", "P", text="shallow")]}}}))
    out.append(dcase("access/group/unknown-type-is-refused", row, r, D(N(decorate=[("group", "Article")], **T("x"))), {"refused": {"kind": "argument"}}))
    out.append(dcase("access/group/keeps-the-layout", row, r, D(COL(T("a"), N(decorate=[("group", "Sect")], column={"items": [T("b"), T("c")]}), T("d"))),
                     {"pages": 1, "checks": [text("a", 10, 18), text("b", 10, 28), text("c", 10, 38), text("d", 10, 48)]}))
    # PDF 2.0 types are written without a role map: PDF/UA-2 accepts them, PDF/UA-1 refuses them.
    for typ in ("Aside", "FENote", "Title"):
        out.append(dcase(f"access/group/{typ.lower()}-is-refused-by-pdfua-1", row, r + ["the 2.0-only types can be saved as PDF/UA-2 but not as PDF/UA-1"],
                         D(COL(T("Head", 10, 1.0, decorate=[("heading", 1)]), N(decorate=[("group", typ)], **T("grouped")))),
                         {"refused": {"kind": "pdf"}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/group/sect-passes-pdfua-1", row, r, D(COL(T("Head", 10, 1.0, decorate=[("heading", 1)]), N(decorate=[("group", "Sect")], **T("grouped")))),
                     {"pages": 1, "invariants": False, "verapdf": "ua1"}, save={"pdf_ua": {"part": "part1"}}))
    return out


# -- PDF/UA and PDF/A level A ---------------------------------------------------------------------------------------------

def report():
    tbl = N(table={"columns": [{"constant": 60}, {"constant": 60}], "header": [{"cells": [T("Region"), T("Sales")]}], "rows": [{"cells": [T("North"), T("1,204")]}, {"cells": [T("South"), T("987")]}]})
    return COL(T("Quarterly report", 10, 1.0, decorate=[("heading", 1)]), T("Sales rose in every region."), T("North", 10, 1.0, decorate=[("heading", 2)]),
               LIST(LI("one"), LI("two"), bulleted=True), tbl, N(decorate=[("hyperlink", "https://example.com/")], **T("source")))


def pdfua_cases():
    out = []
    row = "layoutaccess.pdfua"
    r = [f"{DR}, Tagging and direction, PDF/UA-1 and PDF/A level A: Save(stream, PdfSaveOptions) with PdfUA writes PDF/UA-1, with PdfA of conformance A writes PDF/A-2a (3a for part 3), both together give one file for both; {UA}, ISO 19005-2 and -3 level A, checked with veraPDF"]
    base = dict(invariants=False)
    out.append(dcase("access/pdfua/pdfua-1", row, r, D(report()), {"pages": 1, **base, "verapdf": "ua1", "doc": {"catalog": {"Lang": "en", "ViewerPreferences": {"DisplayDocTitle": True}, "MarkInfo": {"Marked": True}}}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/pdfua/pdfa-2a", row, r, D(report()), {"pages": 1, **base, "verapdf": "2a"}, save={"pdf_a": {"part": "part2", "conformance": "a"}}))
    out.append(dcase("access/pdfua/pdfa-3a", row, r, D(report()), {"pages": 1, **base, "verapdf": "3a"}, save={"pdf_a": {"part": "part3", "conformance": "a"}}))
    out.append(dcase("access/pdfua/pdfua-1-and-pdfa-2a-in-one-file", row, r, D(report()), {"pages": 1, **base, "verapdf": ["ua1", "2a"]},
                     save={"pdf_ua": {"part": "part1"}, "pdf_a": {"part": "part2", "conformance": "a"}}))
    out.append(dcase("access/pdfua/pdfua-1-and-pdfa-3a-in-one-file", row, r, D(report()), {"pages": 1, **base, "verapdf": ["ua1", "3a"]},
                     save={"pdf_ua": {"part": "part1"}, "pdf_a": {"part": "part3", "conformance": "a"}}))
    out.append(dcase("access/pdfua/pdfua-2", row, r + ["ISO 14289-2 (PDF/UA-2) on PDF 2.0"], D(report()), {"pages": 1, **base, "verapdf": "ua2"}, save={"pdf_ua": {"part": "part2"}}))
    out.append(dcase("access/pdfua/pdfua-2-accepts-the-2-0-groups", row, r, D(COL(T("Head", 10, 1.0, decorate=[("heading", 1)]), N(decorate=[("aside",)], **T("side")), N(decorate=[("footnote",)], **T("note")))),
                     {"pages": 1, **base, "verapdf": "ua2"}, save={"pdf_ua": {"part": "part2"}}))
    out.append(dcase("access/pdfua/a-wide-document", row, r, doc([P(COL(*[T(f"line {i}") for i in range(1, 30)]), 200, 120, 10)], title="Kit report", language="en"),
                     {"pages": 3, **base, "verapdf": ["ua1", "2a"]}, save={"pdf_ua": {"part": "part1"}, "pdf_a": {"part": "part2", "conformance": "a"}}))
    # What the document itself must provide: a title, a language (or the option), heading levels without gaps, tables with header cells.
    nt = doc([P(T("x"))], language="en")
    out.append(dcase("access/pdfua/missing-title-is-refused", row, r + [f"{UA} 7.1: the document has a title"], nt, {"refused": {"kind": "pdf", "message_contains": ["title"]}}, save={"pdf_ua": {"part": "part1"}}))
    nl = doc([P(T("x"))], title="Kit report")
    out.append(dcase("access/pdfua/missing-language-is-refused", row, r + [f"{UA} 7.2: the document names its language"], nl, {"refused": {"kind": "pdf", "message_contains": ["language"]}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/pdfua/language-option-supplies-the-missing-one", row, r + ["PdfUAOptions.Language is a /Lang to write when the catalog has none"], nl,
                     {"pages": 1, **base, "verapdf": "ua1", "doc": {"catalog": {"Lang": "fr"}}}, save={"pdf_ua": {"part": "part1", "language": "fr"}}))
    out.append(dcase("access/pdfua/skipped-heading-level-is-refused", row, r + [f"{UA} 7.4.2: heading levels do not skip"], D(COL(T("a", 10, 1.0, decorate=[("heading", 1)]), T("b", 10, 1.0, decorate=[("heading", 3)]))),
                     {"refused": {"kind": "pdf", "message_contains": ["7.4"]}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/pdfua/first-heading-must-be-level-one", row, r + [f"{UA} 7.4.2: the first heading is H1"], D(T("a", 10, 1.0, decorate=[("heading", 2)])),
                     {"refused": {"kind": "pdf", "message_contains": ["7.4"]}}, save={"pdf_ua": {"part": "part1"}}))
    notable = N(table={"columns": [{"constant": 50}, {"constant": 50}], "rows": [{"cells": [T("a"), T("b")]}, {"cells": [T("c"), T("d")]}]})
    out.append(dcase("access/pdfua/table-without-header-cells-is-refused", row, r + [f"{UA} 7.5: a table has header cells"], D(notable),
                     {"refused": {"kind": "pdf", "message_contains": ["7.5"]}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/pdfua/refused-save-names-every-violation", row, r, doc([P(COL(T("a", 10, 1.0, decorate=[("heading", 2)]), notable))]),
                     {"refused": {"kind": "pdf", "message_contains": ["title", "language", "7.4", "7.5"]}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/pdfua/untagged-document-is-refused", row, r + [f"{UA} 7.1: the document is tagged"], D(T("x"), tagged=False),
                     {"refused": {"kind": "pdf"}}, save={"pdf_ua": {"part": "part1"}}))
    out.append(dcase("access/pdfua/pdfa-level-a-needs-a-language", row, r, nl, {"refused": {"kind": "pdf"}}, save={"pdf_a": {"part": "part2", "conformance": "a"}}))
    return out


# -- round trip -------------------------------------------------------------------------------------------------------------

def roundtrip_cases():
    out = []
    row = "layoutaccess.roundtrip"
    r = [f"{DR}, Tagging and direction: extraction returns the text in logical order, the structure tree matches the element tree, links and outlines resolve ({ISO}); the file is read back with qpdf, pdftotext and the kit's own reader"]
    rep = D(report(), )
    out.append(dcase("access/roundtrip/structure-matches-the-element-tree", row, r, rep,
                     {"pages": 1, "invariants": False, "doc": {"struct": {"flat": ["Document", "H1", "P", "H2", "L", "LI", "Lbl", "LBody", "P", "LI", "Lbl", "LBody", "P", "Table", "THead", "TR", "TH", "P", "TH", "P", "TBody", "TR", "TD", "P", "TD", "P", "TR", "TD", "P", "TD", "P", "Link"],
                                                                         "chains": [chain("H1", text="Quarterly report"), chain("P", text="Sales rose in every region."), chain("H2", text="North"), chain("LBody", "P", text="one"), chain("LBody", "P", text="two"),
                                                                                    chain("TH", "P", text="Region"), chain("TH", "P", text="Sales"), chain("TD", "P", text="North"), chain("TD", "P", text="1,204"), chain("TD", "P", text="South"), chain("TD", "P", text="987"), chain("Link", text="source")]}}}))
    out.append(dcase("access/roundtrip/text-is-in-logical-order", row, r, rep,
                     {"pages": 1, "invariants": False, "checks": [{"order": {"tokens": ["Quarterly report", "Sales rose", "North", "one", "two", "Region", "Sales", "1,204", "987", "source"]}}],
                      "pdftotext": {"order": ["Quarterly", "report", "Sales", "rose", "one", "two", "Region"]}}))
    out.append(dcase("access/roundtrip/a-paragraph-across-pages-reads-in-order", row, r,
                     doc([pg(T("alpha beta gamma delta epsilon zeta", 10, 1.0, decorate=[("width", 40)]), 60, 40, 10)], title="t", language="en"),
                     {"pages": 3, "invariants": False, "checks": [{"order": {"tokens": ["alpha", "beta", "gamma", "delta", "epsilon", "zeta"]}}], "pdftotext": {"order": ["alpha", "beta", "gamma", "delta", "epsilon", "zeta"]},
                      "doc": {"struct": {"count": {"P": 1}}}}))
    out.append(dcase("access/roundtrip/two-pages-in-order", row, r, doc([P(T("first")), P(T("second"))], title="t", language="en"),
                     {"pages": 2, "checks": [{"order": {"tokens": ["first", "second"]}}, {"page_of": {"tokens": {"first": 0, "second": 1}}}], "doc": {"struct": {"flat": ["Document", "P", "P"]}}}))
    out.append(dcase("access/roundtrip/link-annotation-is-tied-to-its-element", row, r, D(COL(T("go"), N(decorate=[("hyperlink", "https://example.com/a")], **T("one")), N(decorate=[("hyperlink", "https://example.com/b")], **T("two")))),
                     {"pages": 1, "checks": [{"link": {"uri": "https://example.com/a", "contents": "one"}}, {"link": {"uri": "https://example.com/b", "contents": "two"}}, {"links": {"n": 2}}],
                      "doc": {"struct": {"count": {"Link": 2}, "chains": [chain("Link", text="one", objr=1), chain("Link", text="two", objr=1)]}}}))
    out.append(dcase("access/roundtrip/anchor-and-bookmark-resolve", row, r + ["internal links go to named destinations; Bookmark writes an outline entry that resolves to its page"],
                     doc([P(COL(N(decorate=[("link_to_anchor", "end")], **T("jump")), BR(), N(decorate=[("anchor", "end"), ("bookmark", "End", 1)], **T("target")))), P(T("last"))], title="t", language="en"),
                     {"pages": 3, "checks": [{"link": {"dest_page": 1, "contents": "jump"}}], "doc": {"outline": [{"title": "End", "page": 2}]}}))
    out.append(dcase("access/roundtrip/headings-in-order", row, r, D(COL(T("One", 10, 1.0, decorate=[("heading", 1)]), T("text"), T("Two", 10, 1.0, decorate=[("heading", 2)]), T("Three", 10, 1.0, decorate=[("heading", 1)]))),
                     {"pages": 1, "doc": {"struct": {"flat": ["Document", "H1", "P", "H2", "H1"], "texts": ["One", "text", "Two", "Three"]}}}))
    return out
