"""`pdfua` cases: repairs, conformance saves and refusals, library and substitute fonts, `.notdef` text, header cells and the XMP identification."""

from __future__ import annotations

from .pdfua_cases import M, OK1, OP, PDFUA1, PDFUA2, S, SAVE, SAVE2, mk, table
from .tag_common import case, step
from .tagging_pdf import Name, Raw, Ref, TaggedDoc, lit, untagged

TAB = {"O": Name("Table"), "Scope": Name("Column")}


def refuse(cid, d, clauses, why, rows=("pdfua.save",), vera=None, flavour="ua1", save=SAVE, **kw):
    ex = {"input_vera": {flavour: vera}} if vera is not None else {}
    ex["save_error"] = {"type": "PdfUAException", "clauses_include": clauses}
    return case(S, OP, cid, d.finish() if hasattr(d, "finish") else d, [], list(rows), [PDFUA1, why, M], save=save, expect_extra=ex, output=None, **kw)


def cases() -> list:
    o: list = []
    add = o.append
    PR, SV = "pdfua.prepare", "pdfua.save"
    # -- the repairs ---------------------------------------------------------------------------------------------------
    d, p, r = mk(lang=None, display_title=False, markinfo=False, ua=0)
    add(case(S, OP, "prepare/clerical-repairs-leave-nothing-to-judge", d.finish(), [step("prepare_ua", options={"language": "fr"})], [PR],
             [PDFUA1, "pdfua doc: /MarkInfo, /Lang from the options, /DisplayDocTitle and the XMP packet are repaired without judgement"],
             steps_expect=[{"empty": True}], save={"mode": "full"},
             output={"catalog": {"lang": "fr", "marked": True, "display_title": True}, "xmp": {"pdfuaid_part": 1, "title": "Kit document"}, "vera": OK1, "visible": True},
             expect_extra={"input_vera": {"ua1": ["7.2"]}}))
    d, p, r = mk(lang=None)
    add(case(S, OP, "prepare/a-missing-language-stays-a-violation-without-an-option", d.finish(), [step("prepare_ua")], [PR], [PDFUA1, "pdfua doc: OnePDF never guesses a language"],
             steps_expect=[{"clauses": ["7.2"]}], save={"mode": "none"}))
    d, p, r = mk(); p.gap(); lk = r.add("P"); p.line("Visit", lk); p.link((72, 480, 150, 495), "https://example.org/harbor", lk.add("Link"))
    add(case(S, OP, "prepare/a-link-gets-contents-from-its-address", d.finish(), [step("prepare_ua")], [PR], [PDFUA1, "ISO 14289-1 7.18.5; pdfua doc: the link's address when nothing else says what it is"],
             steps_expect=[{"empty": True}], save={"mode": "full"}, output={"annots": [[{"contents": {"nonempty": True}}]], "vera": OK1}, expect_extra={"input_vera": {"ua1": ["7.18.5"]}}))
    d, p, r = mk(no_tabs=True); p.gap(); lk = r.add("P"); p.line("Visit", lk); p.link((72, 480, 150, 495), "https://example.org", lk.add("Link"), contents="Site")
    add(case(S, OP, "prepare/tab-order-is-set-on-pages-with-annotations", d.finish(), [step("prepare_ua")], [PR], [PDFUA1, "ISO 14289-1 7.18.3"], steps_expect=[{"empty": True}],
             save={"mode": "full"}, output={"pages": [{"tabs": "S"}], "vera": OK1}, expect_extra={"input_vera": {"ua1": ["7.18.3"]}}))
    d, p, r = mk(); n = d.pdf.add({"Type": Name("OCG"), "Name": Raw(lit("Layer"))})
    d.catalog_extra["OCProperties"] = {"OCGs": [Ref(n)], "D": {"Order": [Ref(n)], "AS": [{"Event": Name("View"), "OCGs": [Ref(n)], "Category": [Name("View")]}]}}
    add(case(S, OP, "prepare/an-optional-content-configuration-gets-a-name", d.finish(), [step("prepare_ua")], [PR], [PDFUA1, "ISO 14289-1 7.10: /Name; Part 1 also removes /AS"],
             steps_expect=[{"empty": True}], save={"mode": "full"}, output={"vera": OK1}, expect_extra={"input_vera": {"ua1": ["7.10"]}}))
    d, p, r = mk(ua=1)
    add(case(S, OP, "prepare/part-2-adds-namespaces-and-the-identification", d.finish(), [step("prepare_ua", options={"part": 2}), step("check_ua", part=2)], [PR, "pdfua.check.part2"],
             [PDFUA2, "pdfua doc: namespaces on the root and every element, pdfuaid:part 2 and rev 2024; the version is written by the save"],
             steps_expect=[{"empty": True}, None], save=SAVE2, output={"version": "2.0", "catalog": {"namespaces": 1}, "xmp": {"pdfuaid_part": 2, "pdfuaid_rev": 2024}, "vera": {"ua2": True}}))
    d, p, r = mk(ua=1); p.gap(); p.line("A note", r.add("Note"))
    add(case(S, OP, "prepare/part-2-turns-note-into-a-footnote-element", d.finish(), [step("prepare_ua", options={"part": 2})], [PR], [PDFUA2, "ISO 32000-2 14.8.4.4.2: Note becomes FENote"],
             save=SAVE2, output={"tree": _note_tree(), "vera": {"ua2": True}}))
    # -- header cells -------------------------------------------------------------------------------------------------
    HD = ("pdfua.headers",)
    d, p, r = mk(); p.gap(); table(r, p, [["Name", "Age"], ["Bob", "42"]], scope=None)
    add(case(S, OP, "headers/unscoped-header-cells-leave-data-cells-without-a-header", d.finish(), [step("check_ua")], list(HD), [PDFUA1, "ISO 14289-1 7.5: header cells and scope"],
             steps_expect=[{"clauses_include": ["7.5"]}], save={"mode": "none"}, open_={"editing": False}, expect_extra={"input_vera": {"ua1": ["7.5"]}}))
    d, p, r = mk(); p.gap(); table(r, p, [["Name", "Age"], ["Bob", "42"]], scope="Column")
    add(case(S, OP, "headers/scoped-header-cells-connect-the-data-cells", d.finish(), [step("check_ua")], list(HD), [PDFUA1, "ISO 14289-1 7.5"],
             steps_expect=[{"empty": True}], save={"mode": "none"}, open_={"editing": False}, expect_extra={"input_vera": OK1}))
    d, p, r = mk(); p.gap(); t = r.add("Table"); tr = t.add("TR"); p.cells(["Name", "Age"], [tr.add("TH", ID="a"), tr.add("TH", ID="b")])
    tr2 = t.add("TR"); p.cells(["Bob", "42"], [tr2.add("TD", attrs={"O": Name("Table"), "Headers": [Raw(lit("a"))]}), tr2.add("TD", attrs={"O": Name("Table"), "Headers": [Raw(lit("b"))]})])
    add(case(S, OP, "headers/data-cells-that-name-their-headers", d.finish(), [step("check_ua")], list(HD), [PDFUA1, "ISO 14289-1 7.5: /Headers"], steps_expect=[{"empty": True}], save={"mode": "none"}, open_={"editing": False}))
    d, p, r = mk(); p.gap(); t = r.add("Table"); tr = t.add("TR"); p.cells(["Name", "Age"], [tr.add("TH"), tr.add("TH")]); tr2 = t.add("TR"); p.cells(["Bob", "42"], [tr2.add("TD"), tr2.add("TD")])
    add(case(S, OP, "headers/prepare-scopes-a-row-of-header-cells-as-columns", d.finish(), [step("prepare_ua"), step("tree")], list(HD) + [PR], [PDFUA1, "pdfua doc: a row made only of TH cells gets Column"],
             steps_expect=[{"empty": True}, None], save={"mode": "full"}, output={"tree": _ttree(), "vera": OK1}))
    d, p, r = mk(); p.gap(); t = r.add("Table"); tr = t.add("TR"); p.cells(["Name", "Age", "City"], [tr.add("TH", attrs=TAB), tr.add("TH", attrs=TAB), tr.add("TH", attrs=TAB)])
    tr2 = t.add("TR"); p.cells(["Bob", "42", "Oslo"], [tr2.add("TH"), tr2.add("TD"), tr2.add("TD")])
    add(case(S, OP, "headers/prepare-scopes-the-first-cell-of-a-data-row-as-a-row-header", d.finish(), [step("prepare_ua")], list(HD) + [PR], [PDFUA1, "pdfua doc: the first cell of a row that also has TD cells gets Row"],
             steps_expect=[{"empty": True}], save={"mode": "full"}, output={"vera": OK1}))
    # -- saves ---------------------------------------------------------------------------------------------------------
    d, p, r = mk()
    add(case(S, OP, "save/a-conforming-document-is-written", d.finish(), [], [SV, "pdfua.xmp"], [PDFUA1, "pdfua doc: a full save prepares, checks and writes"], save=SAVE,
             output={"vera": OK1, "visible": True, "text_same_as_input": True, "xmp": {"pdfuaid_part": 1, "title": "Kit document"}, "catalog": {"lang": "en-US", "marked": True, "display_title": True}}))
    d, p, r = mk(lang=None, display_title=False, markinfo=False, ua=0)
    add(case(S, OP, "save/repairs-are-made-and-the-language-comes-from-the-options", d.finish(), [], [SV, PR], [PDFUA1, "pdfua doc: PdfUAOptions.Language"], save={"mode": "full", "options": {"pdfua": {"language": "fr"}}},
             output={"vera": OK1, "catalog": {"lang": "fr", "marked": True, "display_title": True}, "xmp": {"pdfuaid_part": 1}}))
    add(case(S, OP, "save/a-file-with-a-language-keeps-it-over-the-option", mk()[0].finish(), [], [SV], [PDFUA1, "pdfua doc: the language is written only when the catalog has none"],
             save={"mode": "full", "options": {"pdfua": {"language": "fr"}}}, output={"catalog": {"lang": "en-US"}, "vera": OK1}))
    d, p, r = mk(title=None, ua=0)
    add(refuse("save/refuses-a-missing-title", d, ["7.1"], "ISO 14289-1 7.1: no invented titles"))
    d, p, r = mk(); p.gap(); p.rect(100, 500, 50, 50, r.add("Figure"))
    add(refuse("save/refuses-a-figure-without-alt", d, ["7.3"], "ISO 14289-1 7.3: no invented alternate text", vera=["7.3"]))
    d, p, r = mk(); p.line("Painted outside any sequence")
    add(refuse("save/refuses-untagged-content", d, ["7.1"], "ISO 14289-1 7.1", vera=["7.1"]))
    d, p, r = mk(); p.gap(); table(r, p, [["Name", "Age"], ["Bob", "42"]], header_row=False)
    add(refuse("save/refuses-a-table-without-header-cells", d, ["7.5"], "ISO 14289-1 7.5"))
    d, p, r = mk(); p.gap(); p.line("Level three", r.add("H3"))
    add(refuse("save/refuses-skipped-heading-levels", d, ["7.4"], "ISO 14289-1 7.4.2", vera=["7.4.2"]))
    d, p, r = mk(embed_font=False)
    add(refuse("save/refuses-a-font-that-is-not-embedded", d, ["7.21.4.1"], "ISO 14289-1 7.21.4.1", vera=["7.21.4.1"]))
    add(refuse("save/refuses-an-untagged-document", untagged([[["Untagged text"]]], ua=0).finish(), ["7.1"], "pdfua doc: only tagged documents; the tagging API tags the rest", vera=["7.1"]))
    add(case(S, OP, "save/a-refused-save-lists-every-violation", mk(lang=None, embed_font=False)[0].finish(), [], [SV], [PDFUA1, "pdfua doc: PdfUAException.Violations lists them all"], save={"mode": "full", "options": {"pdfua": {}}},
             expect_extra={"save_error": {"type": "PdfUAException", "clauses": ["7.2", "7.21.4.1"]}}, output=None))
    add(case(S, OP, "save/an-incremental-save-cannot-make-a-pdf-ua-file", mk()[0].finish(), [], [SV], [PDFUA1, "pdfua doc: not available for SaveIncremental"],
             save={"mode": "incremental", "options": {"pdfua": {}}}, expect_extra={"save_error": {"type": "ArgumentException"}}, output=None))
    add(case(S, OP, "save/a-read-only-document-cannot-be-saved-as-pdf-ua", mk()[0].finish(), [], [SV], [PDFUA1, "pdfua doc: needs an editable document"], open_={"editing": False},
             save=SAVE, expect_extra={"save_error": {"type": "InvalidOperationException"}}, output=None))
    add(case(S, OP, "save/part-2-writes-a-pdf-2-0-file", mk(ua=1)[0].finish(), [], [SV, "pdfua.check.part2", "pdfua.xmp"], [PDFUA2, "pdfua doc: PdfUAOptions.Part"], save=SAVE2,
             output={"version": "2.0", "xmp": {"pdfuaid_part": 2, "pdfuaid_rev": 2024}, "vera": {"ua2": True}, "visible": True}, steps_expect=None))
    add(case(S, OP, "save/part-1-output-is-not-part-2", mk()[0].finish(), [], [SV], [PDFUA1, "pdfua doc: Part 1 is the default"], save=SAVE, output={"vera": {"ua2": ["5"]}}))
    add(case(S, OP, "save/pdf-a-2a-and-pdf-ua-1-in-one-file", mk()[0].finish(), [], [SV], [PDFUA1, "ISO 19005-2 level A; pdfua doc: PDF/A-2a and 3a together with PDF/UA-1"],
             save={"mode": "full", "options": {"pdfua": {}, "pdfa": {"part": 2, "conformance": "A"}}}, output={"vera": {"ua1": True, "2a": True}, "xmp": {"pdfuaid_part": 1, "pdfaid_part": 2, "pdfaid_conformance": "A"}}))
    add(case(S, OP, "save/pdf-a-3a-and-pdf-ua-1-in-one-file", mk()[0].finish(), [], [SV], [PDFUA1, "ISO 19005-3 level A"],
             save={"mode": "full", "options": {"pdfua": {}, "pdfa": {"part": 3, "conformance": "A"}}}, output={"vera": {"ua1": True, "3a": True}, "xmp": {"pdfaid_part": 3, "pdfaid_conformance": "A"}}))
    add(case(S, OP, "save/pdf-a-2-cannot-go-with-pdf-ua-2", mk()[0].finish(), [], [SV], [PDFUA2, "pdfua doc: PDF/A-2 and -3 are PDF 1.7 formats; PdfA with Part2 throws PdfAException"],
             save={"mode": "full", "options": {"pdfua": {"part": 2}, "pdfa": {"part": 2, "conformance": "A"}}}, expect_extra={"save_error": {"type": "PdfAException"}}, output=None))
    # -- fonts -----------------------------------------------------------------------------------------------------------
    FL, FS = "pdfua.fonts.library", "pdfua.fonts.substitute"
    ov = [step("overlay_text", page=0, text="Page footer", x=72, y=40, artifact=True)]
    d, p, r = mk()
    add(case(S, OP, "fonts-library/a-standard-font-added-is-embedded-as-a-library-face", d.finish(), ov, [FL], [PDFUA1, "ISO 14289-1 7.21.4.1; pdfua doc: EmbedLibraryFonts default true"],
             save=SAVE, args_extra={"register_fonts_package": True}, isolate=True, output={"vera": OK1, "fonts": {"all_embedded": True}}))
    add(case(S, OP, "fonts-library/embedding-can-be-turned-off-and-the-save-then-refuses", d.finish(), ov, [FL], [PDFUA1, "pdfua doc: EmbedLibraryFonts = false"],
             save={"mode": "full", "options": {"pdfua": {"embed_library_fonts": False}}}, args_extra={"register_fonts_package": True}, isolate=True,
             expect_extra={"save_error": {"type": "PdfUAException", "clauses_include": ["7.21.4.1"]}}, output=None))
    for name, base in (("Arial", "Arial"), ("TimesNewRoman", "Times New Roman"), ("CourierNew", "Courier New")):
        d, p, r = mk(embed_font=False); d.font_name = name
        add(case(S, OP, f"fonts-substitute/{name.lower()}-gets-a-library-subset-with-the-documents-widths", d.finish(), [], [FS], [PDFUA1, "ISO 14289-1 7.21.4.1, 7.21.5; pdfua doc: EmbedSubstituteFonts"],
                 save={"mode": "full", "options": {"pdfua": {"embed_substitute_fonts": True}}}, args_extra={"register_fonts_package": True}, isolate=True,
                 output={"vera": OK1, "fonts": {"all_embedded": True, "widths_of": {name: [600] * 118}}, "text_same_as_input": True},
                 expect_extra={"input_vera": {"ua1": ["7.21.4.1"]}}))
    d, p, r = mk(embed_font=False); d.font_name = "Arial"
    add(case(S, OP, "fonts-substitute/off-by-default-so-the-save-refuses", d.finish(), [], [FS], [PDFUA1, "pdfua doc: EmbedSubstituteFonts default false because letter shapes change"], save=SAVE,
             args_extra={"register_fonts_package": True}, isolate=True, expect_extra={"save_error": {"type": "PdfUAException", "clauses_include": ["7.21.4.1"]}}, output=None))
    # -- .notdef text ---------------------------------------------------------------------------------------------------
    ND = "pdfua.notdef"
    def nd_doc(visible):
        d, p, r = mk()
        p.raw("/Artifact BMC\nBT /F1 12 Tf " + ("0" if visible else "3") + " Tr 72 300 Td <80> Tj ET\nEMC")
        return d
    add(case(S, OP, "notdef/invisible-notdef-text-is-a-violation", nd_doc(False).finish(), [step("check_ua")], [ND], [PDFUA1, "ISO 14289-1 7.21.8: no .notdef glyph, shown or not"],
             steps_expect=[{"clauses_include": ["7.21.8"]}], save={"mode": "none"}, open_={"editing": False}, ))
    add(case(S, OP, "notdef/invisible-notdef-text-is-removed-on-request", nd_doc(False).finish(), [], [ND], [PDFUA1, "pdfua doc: RemoveInvisibleNotdefText removes text that is never drawn"],
             save={"mode": "full", "options": {"pdfua": {"remove_invisible_notdef": True}}}, output={"vera": OK1}))
    add(case(S, OP, "notdef/without-the-option-the-save-refuses", nd_doc(False).finish(), [], [ND], [PDFUA1, "pdfua doc: removing it changes the extracted text, so it is the caller's decision"], save=SAVE,
             expect_extra={"save_error": {"type": "PdfUAException", "clauses_include": ["7.21.8"]}}, output=None))
    add(case(S, OP, "notdef/visible-notdef-text-stays-a-violation", nd_doc(True).finish(), [], [ND], [PDFUA1, "pdfua doc: a visible .notdef is never removed"],
             save={"mode": "full", "options": {"pdfua": {"remove_invisible_notdef": True}}}, expect_extra={"save_error": {"type": "PdfUAException", "clauses_include": ["7.21.8"]}}, output=None))
    # -- the XMP identification ---------------------------------------------------------------------------------------------
    X = "pdfua.xmp"
    add(case(S, OP, "xmp/part-1-has-no-revision", mk()[0].finish(), [step("xmp")], [X], [PDFUA1, "ISO 14289-1 5"], steps_expect=[{"present": True, "pdfua_part": 1, "title": "Kit document", "well_formed": True}],
             save={"mode": "none"}, open_={"editing": False}))
    add(case(S, OP, "xmp/part-2-names-part-and-revision", mk(ua=2)[0].finish(), [step("xmp")], [X], [PDFUA2, "ISO 14289-2 5: pdfuaid:rev"], steps_expect=[{"present": True, "pdfua_part": 2, "pdfua_revision": 2024}],
             save={"mode": "none"}, open_={"editing": False}))
    add(case(S, OP, "xmp/no-packet", mk(ua=0)[0].finish(), [step("xmp")], [X], [PDFUA1], steps_expect=[{"present": False}], save={"mode": "none"}, open_={"editing": False}))
    return o


def _note_tree():
    from .tagging_docs import N, tree
    return tree(N("H1", "0|Harbor report"), N("P", "0|Body text"), N("FENote", "0|A note"))


def _ttree():
    from .tagging_docs import N, tree
    return tree(N("H1", "0|Harbor report"), N("P", "0|Body text"),
                N("Table", N("TR", N("TH", "0|Name", scope="Column"), N("TH", "0|Age", scope="Column")), N("TR", N("TD", "0|Bob"), N("TD", "0|42"))))
