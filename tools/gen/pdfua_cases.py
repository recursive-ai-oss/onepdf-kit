"""Cases of the `pdfua` suite: PDF/UA-1 and -2 checks, the repairs that need no judgement, conformance saves and their refusals.
Each broken input breaks one named clause; veraPDF (`input_vera`) must name that clause on the input, so a refusal cannot pass
on a file that was never broken. Every output that claims conformance goes through veraPDF."""

from __future__ import annotations

from .tag_common import PDFUA1, PDFUA2, case, step
from .tagging_docs import N, tree
from .tagging_pdf import Name, Raw, Ref, TaggedDoc, lit, untagged

S = "pdfua"
OP = "ua_work"
M = "Matterhorn Protocol 1.1"
SAVE = {"mode": "full", "options": {"pdfua": {}}}
SAVE2 = {"mode": "full", "options": {"pdfua": {"part": 2}}}
OK1 = {"ua1": True}


def mk(**kw):
    """A conforming PDF/UA-1 document unless a flaw is asked for: H1 and a paragraph."""
    d = TaggedDoc(**kw)
    p = d.page()
    r = d.root_elem
    p.line("Harbor report", r.add("H1"))
    p.gap()
    p.line("Body text", r.add("P"))
    return d, p, r


def table(r, p, rows, scope=None, header_row=True, ids=False):
    t = r.add("Table")
    for i, row in enumerate(rows):
        tr = t.add("TR")
        cells = []
        for j, text in enumerate(row):
            if i == 0 and header_row:
                props = {"attrs": {"O": Name("Table"), "Scope": Name(scope)}} if scope else {}
                cells.append(tr.add("TH", **props))
            else:
                cells.append(tr.add("TD"))
        p.cells(row, cells)
    return t


def check_case(cid, d, clauses, why, *, rows=("pdfua.check",), vera=None, part=None, flavour="ua1", exact=False, empty=False, editing=False, also=None):
    st = {"do": "check_ua"}
    if part:
        st["part"] = part
    exp = {"empty": True} if empty else ({"clauses": clauses} if exact else {"clauses_include": clauses})
    ex = {"input_vera": {flavour: vera}} if vera is not None else None
    return case(S, OP, cid, d.finish(), [st], list(rows), [PDFUA2 if part == 2 else PDFUA1, why, M], steps_expect=[exp], save={"mode": "none"}, open_={"editing": editing}, output=None, expect_extra=ex)


def cases() -> list:
    o: list = []
    add = o.append
    # -- check, part 1 -----------------------------------------------------------------------------------------------
    d, p, r = mk()
    add(check_case("check/a-conforming-document", d, [], "a document that meets every rule the check makes", empty=True, vera=True))
    d, p, r = mk()
    p.gap(); table(r, p, [["Name", "Age"], ["Bob", "42"]], scope="Column")
    li = r.add("L", attrs={"O": Name("List"), "ListNumbering": Name("Decimal")}).add("LI"); p.gap(); p.line("1.", li.add("Lbl")); p.line("Item", li.add("LBody"))
    p.gap(60); p.rect(100, 100, 40, 40, r.add("Figure", Alt="A grey box"))
    lk = r.add("P"); p.line("Visit the site", lk); p.link((72, 480, 150, 495), "https://example.org", lk.add("Link"), contents="The site")
    add(check_case("check/a-rich-conforming-document-with-table-list-figure-and-link", d, [], "table with header cells, list, figure with alt, link with /Contents", empty=True, vera=True))
    u = untagged([[["Untagged text"]]], ua=1)
    add(check_case("check/an-untagged-document", u, ["7.1"], "ISO 14289-1 7.1: tagged PDF", vera=["7.1"]))
    d, p, r = mk(markinfo=False)
    add(check_case("check/mark-info-missing", d, ["7.1"], "ISO 14289-1 7.1: /MarkInfo /Marked true", vera=["6.2"]))
    d, p, r = mk(); d.catalog_extra["MarkInfo"] = {"Marked": True, "Suspects": True}
    add(check_case("check/suspects-true", d, ["7.1"], "ISO 14289-1 7.1: /Suspects shall not be true", vera=["7.1"]))
    d, p, r = mk(lang=None)
    add(check_case("check/language-missing", d, ["7.2"], "ISO 14289-1 7.2: natural language", vera=["7.2"]))
    d, p, r = mk(lang="not a tag!")
    add(check_case("check/language-that-is-not-a-tag", d, ["7.2"], "ISO 14289-1 7.2: a plausible BCP 47 tag; ISO 32000-2 14.9.2.2"))
    d, p, r = mk(title=None)
    add(check_case("check/title-missing", d, ["7.1"], "ISO 14289-1 7.1: dc:title in the XMP metadata", vera=["7.1"], rows=("pdfua.check", "pdfua.xmp")))
    d, p, r = mk(display_title=False)
    add(check_case("check/display-doc-title-missing", d, ["7.1"], "ISO 14289-1 7.1: /DisplayDocTitle true", vera=["7.1"]))
    d, p, r = mk(ua=0)
    add(check_case("check/xmp-identification-missing", d, ["7.1"], "ISO 14289-1 5, 7.1: pdfuaid:part in the XMP metadata", vera=["7.1"], rows=("pdfua.check", "pdfua.xmp")))
    d, p, r = mk(); p.gap(); p.rect(100, 500, 50, 50, r.add("Figure"))
    add(check_case("check/figure-without-alt", d, ["7.3"], "ISO 14289-1 7.3: figures need alternate text", vera=["7.3"]))
    d, p, r = mk(); p.gap(); p.line("Level three", r.add("H3"))
    add(check_case("check/heading-levels-skipped", d, ["7.4"], "ISO 14289-1 7.4.2: no skipped heading level", vera=["7.4.2"]))
    d, p, r = mk(); p.gap(); t = r.add("Table"); tr = t.add("TR"); p.cells(["a", "b"], [tr.add("TD"), tr.add("TD")])
    add(check_case("check/table-without-header-cells", d, ["7.5"], "ISO 14289-1 7.5: tables need header cells", rows=("pdfua.check", "pdfua.headers")))
    d, p, r = mk(); p.gap(); t = r.add("Table"); p.cells(["a", "b"], [t.add("TD"), t.add("TD")])
    add(check_case("check/a-cell-outside-a-row", d, ["7.5"], "ISO 14289-1 7.5: cells belong in rows"))
    d, p, r = mk(); p.gap(); t = r.add("Table"); a = t.add("TR"); p.cells(["a", "b"], [a.add("TH", attrs={"O": Name("Table"), "Scope": Name("Column")}), a.add("TH", attrs={"O": Name("Table"), "Scope": Name("Column")})])
    b = t.add("TR"); p.line("c", b.add("TD"))
    add(check_case("check/rows-of-different-widths", d, ["7.5"], "ISO 14289-1 7.5: a regular grid"))
    d, p, r = mk(); p.gap(); l = r.add("L"); p.line("direct item text", l.add("P"))
    add(check_case("check/a-list-with-something-other-than-items", d, ["7.6"], "ISO 14289-1 7.6: L contains LI"))
    d, p, r = mk(); p.gap(); p.link((72, 480, 150, 495), "https://example.org", None, contents="Site")
    add(check_case("check/link-outside-a-link-element", d, ["7.18"], "ISO 14289-1 7.18.5: a link annotation is in a Link element", vera=["7.18"]))
    d, p, r = mk(); p.gap(); lk = r.add("P"); p.line("Visit", lk); p.link((72, 480, 150, 495), "https://example.org", lk.add("Link"))
    add(check_case("check/link-without-contents", d, ["7.18.5"], "ISO 14289-1 7.18.5: /Contents or /Alt on the Link element", vera=["7.18.5"]))
    d, p, r = mk(embed_font=False)
    add(check_case("check/font-not-embedded", d, ["7.21.4.1"], "ISO 14289-1 7.21.4.1: all fonts embedded", vera=["7.21.4.1"]))
    d, p, r = mk(); p.line("Painted outside any sequence")
    add(check_case("check/content-neither-tagged-nor-an-artifact", d, ["7.1"], "ISO 14289-1 7.1: real content tagged, everything else an artifact", vera=["7.1"]))
    d, p, r = mk(); p.line("x", r.add("Weird"))
    add(check_case("check/custom-type-without-a-role-map-entry", d, ["7.1"], "ISO 14289-1 7.1: structure types are standard or mapped to one", vera=["7.1"]))
    d, p, r = mk(role_map={"Wa": "Wb", "Wb": "Wa"}); p.line("x", r.add("Wa"))
    add(check_case("check/circular-role-map", d, ["7.1"], "ISO 14289-1 7.1: no circular mapping", vera=["7.1"]))
    d, p, r = mk(role_map={"P": "Div"})
    add(check_case("check/standard-type-remapped", d, ["7.1"], "ISO 14289-1 7.1: a standard type shall not be remapped", vera=["7.1"]))
    d, p, r = mk(); p.raw("/Artifact BMC\n/P <</MCID 99>> BDC\nBT /F1 12 Tf 72 300 Td (Nested) Tj ET\nEMC\nEMC")
    add(check_case("check/tagged-content-inside-an-artifact", d, ["7.1"], "ISO 14289-1 7.1: tagged content is not nested in an artifact"))
    d, p, r = mk(); p.raw("/P <</MCID 40>> BDC\nBT /F1 12 Tf 72 300 Td (Orphan) Tj ET\nEMC")
    add(check_case("check/an-mcid-the-tree-never-references", d, ["7.1"], "ISO 14289-1 7.1: every sequence with an /MCID is in the structure tree", vera=["7.1"]))
    d, p, r = mk(no_tabs=True); p.gap(); lk = r.add("P"); p.line("Visit", lk); p.link((72, 480, 150, 495), "https://example.org", lk.add("Link"), contents="Site")
    add(check_case("check/annotations-without-tab-order", d, ["7.18.3"], "ISO 14289-1 7.18.3: /Tabs /S on pages with annotations", vera=["7.18.3"]))
    d, p, r = mk(); n = d.pdf.add({"Type": Name("OCG"), "Name": Raw(lit("Layer"))})
    d.catalog_extra["OCProperties"] = {"OCGs": [Ref(n)], "D": {"Order": [Ref(n)]}}
    add(check_case("check/optional-content-configuration-without-a-name", d, ["7.10"], "ISO 14289-1 7.10: each configuration has a /Name", vera=["7.10"]))
    d, p, r = mk(lang=None, embed_font=False); p.gap(); p.rect(100, 500, 50, 50, r.add("Figure")); p.gap(); p.line("h", r.add("H3"))
    add(check_case("check/every-finding-is-listed", d, ["7.2", "7.3", "7.4.2", "7.21.4.1"], "structure doc / pdfua doc: CheckPdfUA lists every violation as the document stands", exact=True))
    d, p, r = mk()
    add(case(S, OP, "check/checking-changes-nothing-and-works-on-read-only-documents", d.finish(), [step("check_ua"), step("check_ua"), step("check_ua", part=1)], ["pdfua.check"], [PDFUA1, "pdfua doc: CheckPdfUA changes nothing"],
             steps_expect=[{"empty": True}] * 3, open_={"editing": False}, save={"mode": "none"}))
    # -- check, part 2 ------------------------------------------------------------------------------------------------
    P2 = "pdfua.check.part2"
    mk2 = lambda **kw: mk(ua=2, **kw)
    d, p, r = mk2()
    add(check_case("check2/a-conforming-document", d, [], "a PDF 2.0 document that meets every rule", rows=(P2,), part=2, flavour="ua2", vera=True, empty=True))
    d, p, r = mk2(ns=False)
    add(check_case("check2/elements-without-a-namespace", d, ["8.2.4"], "ISO 14289-2 8.2.4: each element names its namespace", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.2"]))
    d, p, r = mk2(version="1.7")
    add(check_case("check2/a-file-that-is-not-pdf-2-0", d, ["-"], "ISO 14289-2: the file is a PDF 2.0 file; pdfua doc: a part-2 check of any other file says so", rows=(P2,), part=2))
    d, p, r = mk2(); p.gap(); p.line("h", r.add("H"))
    add(check_case("check2/unnumbered-heading", d, ["8.2.5.12"], "ISO 14289-2 8.2.5.12: H is not allowed, use H1 to H6", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.12"]))
    d, p, r = mk2(); p.gap(); l = r.add("L"); li = l.add("LI"); p.line("1.", li.add("Lbl")); p.line("body", li.add("LBody"))
    add(check_case("check2/a-list-with-labels-that-names-no-numbering", d, ["8.2.5.25"], "ISO 14289-2 8.2.5.25: ListNumbering", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.25"]))
    d, p, r = mk2(); p.gap(); t = r.add("Table"); tr = t.add("TR"); p.cells(["a", "b"], [tr.add("TD"), tr.add("TD")]); tr2 = t.add("TR"); p.line("c", tr2.add("TD"))
    add(check_case("check2/an-irregular-table", d, ["8.2.5.26"], "ISO 14289-2 8.2.5.26: regular tables", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.26"]))
    d, p, r = mk2(); p.gap(); p.rect(100, 500, 50, 50, r.add("Figure"))
    add(check_case("check2/figure-without-alt", d, ["8.2.5.28.2"], "ISO 14289-2 8.2.5.28.2", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.28.2"]))
    d, p, r = mk2(title=None)
    add(check_case("check2/title-missing", d, ["8.11.1"], "ISO 14289-2 8.11.1: dc:title", rows=(P2, "pdfua.xmp"), part=2, flavour="ua2", vera=["8.11.1"]))
    d, p, r = mk2(); p.gap(); p.link((72, 480, 150, 495), "https://example.org", None, contents="x")
    add(check_case("check2/link-outside-a-link-element", d, ["8.9"], "ISO 14289-2 8.2.5.20: a link annotation is in a Link element", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.20"]))
    d, p, r = mk2(); p.gap(); p.line("m", r.add("P")); p.line("c", r.add("Caption")); p.line("z", r.add("P"))
    add(check_case("check2/caption-neither-first-nor-last", d, ["8.2.5.27"], "ISO 14289-2 8.2.5.27", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.27"]))
    d, p, r = mk2(); p.gap(); ru = r.add("Ruby"); p.line("rb", ru.add("RB"))
    add(check_case("check2/ruby-without-its-text", d, ["8.2.5.23"], "ISO 14289-2 8.2.5.23: Ruby has RB and RT", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.23"]))
    d, p, r = mk2(); p.gap(); w = r.add("Warichu"); p.line("wp", w.add("WP"))
    add(check_case("check2/warichu-without-its-parts", d, ["8.2.5.24"], "ISO 14289-2 8.2.5.24: Warichu has WP, WT, WP", rows=(P2,), part=2, flavour="ua2", vera=["8.2.5.24"]))
    d, p, r = mk(ua=1)
    add(check_case("check2/a-part-1-document-fails-the-part-2-check", d, ["8.2.4", "5"], "ISO 14289-2 5: pdfuaid:part 2", rows=(P2, "pdfua.xmp"), part=2, flavour="ua2", vera=["5"]))
    add(case(S, OP, "check2/the-same-file-is-judged-by-the-part-asked-for", mk2()[0].finish(), [step("check_ua", part=2)], [P2], [PDFUA2], steps_expect=[{"empty": True}], save={"mode": "none"}, open_={"editing": False}))
    return o + _more()


def _more() -> list:
    from . import pdfua_cases2, pdfua_cases3
    return pdfua_cases2.cases() + pdfua_cases3.cases()
