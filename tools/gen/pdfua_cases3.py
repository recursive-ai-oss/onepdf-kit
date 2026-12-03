"""`pdfua` cases, third part: encryption (ISO 14289-1 7.16), widgets, Unicode mapping of fonts, PDF/UA-2 destinations, the table of
contents reference, MathML and associated files, and where a violation is reported (object number, page index, the twenty-per-kind cut)."""

from __future__ import annotations

import re

from . import tag_encrypt as te
from .pdfua_cases import M, OK1, OP, PDFUA1, PDFUA2, S, SAVE, SAVE2, check_case, mk
from .tag_common import case, step
from .tag_extra import type0_doc
from .tagging_pdf import Name, Raw, Ref, lit

CK, SV, PR, PART2 = "pdfua.check", "pdfua.save", "pdfua.prepare", "pdfua.check.part2"
MATH = "http://www.w3.org/1998/Math/MathML"


def refuse(cid, pdf, clauses, why, rows, *, vera=None, flavour="ua1", save=SAVE, part=PDFUA1, **kw):
    ex = {"input_vera": {flavour: vera}} if vera is not None else {}
    ex["save_error"] = {"type": "PdfUAException", "clauses_include": clauses}
    return case(S, OP, cid, pdf, [], list(rows), [part, why, M], save=save, expect_extra=ex, output=None, **kw)


def object_of(pdf: bytes, pattern: bytes) -> int:
    """The number of the first object whose body matches `pattern`: how a case names the object a violation must point at."""
    m = re.search(rb"(?:^|\n)(\d+) 0 obj\n<<[^\n]*" + pattern, pdf)
    assert m, pattern
    return int(m.group(1))


def cases() -> list:
    o: list = []
    add = o.append
    # -- 7.16: the accessibility permission ---------------------------------------------------------------------------
    d, p, r = mk()
    plain = d.finish()
    for kind, label in (("rc4", "rc4-128"), ("aes256", "aes-256")):
        denied, allowed = te.encrypt(plain, kind=kind, flags=0), te.encrypt(plain, kind=kind, flags=te.ACCESS)
        add(check_case(f"encryption/{label}-without-the-permission-is-a-violation", _Raw(denied), ["7.16"],
                       "ISO 14289-1 7.16: an encrypted document keeps the permission to extract content for accessibility (/P bit 10)", vera=["7.16"]))
        add(check_case(f"encryption/{label}-with-the-permission-is-clean", _Raw(allowed), [], "ISO 14289-1 7.16", empty=True, vera=True))
        add(refuse(f"encryption/{label}-kept-without-the-permission-refuses-the-save", denied, ["7.16"],
                   "pdfua doc: an encrypted document must keep the accessibility-extraction permission; the save refuses", [SV, CK], vera=["7.16"]))
        add(case(S, OP, f"encryption/{label}-kept-with-the-permission-is-written-encrypted", allowed, [], [SV], [PDFUA1, "pdfua doc: the encryption is kept when the permission is"],
                 save=SAVE, output={"vera": OK1, "contains": ["/Encrypt"], "text_same_as_input": True}, expect_extra={"input_vera": OK1}))
    add(refuse("encryption/new-encryption-without-the-permission-refuses-the-save", plain, ["7.16"],
               "pdfua doc: new encryption in the save options must keep the accessibility-extraction permission", [SV],
               save={"mode": "full", "options": {"pdfua": {}, "new_encryption": {"cipher": "aes256", "user": "", "owner": "owner", "permissions": ["Print", "CopyContent"]}}}))
    for cipher in ("aes128", "aes256"):
        add(case(S, OP, f"encryption/new-{cipher}-with-the-permission-is-written", plain, [], [SV], [PDFUA1, "pdfua doc: new encryption that keeps the permission is allowed; ISO 14289-1 6.1: a PDF 1.n file"],
                 save={"mode": "full", "options": {"pdfua": {}, "new_encryption": {"cipher": cipher, "user": "", "owner": "owner", "permissions": ["ExtractForAccessibility"]}}},
                 output={"vera": OK1, "contains": ["/Encrypt"], "text_same_as_input": True}))
    # -- widgets: /TU and the Form element -------------------------------------------------------------------------------
    def widget(tu: bool, in_form: bool = True):
        d, p, r = mk()
        p.gap()
        f = r.add("Form") if in_form else None
        extra = {"FT": Name("Tx"), "T": Raw(lit("name"))}
        if tu:
            extra["TU"] = Raw(lit("Your name"))
        n = p.link((72, 480, 220, 500), "", f, subtype="Widget", extra=extra)
        d.catalog_extra["AcroForm"] = {"Fields": [Ref(n)]}
        return d.finish(), n
    w, n = widget(False)
    add(check_case("widgets/a-widget-without-tu", _Raw(w), ["7.18"], "ISO 14289-1 7.18.1: a form field widget has a description (/TU)", vera=["7.18.1"], also=None))
    add(refuse("widgets/the-save-refuses-a-widget-without-tu", w, ["7.18"], "pdfua doc: OnePDF never invents a field description, so a widget without /TU is refused", [SV], vera=["7.18.1"]))
    add(case(S, OP, "widgets/prepare-does-not-invent-a-description", w, [step("prepare_ua")], [PR], [PDFUA1, "pdfua doc: PreparePdfUA repairs only what needs no judgement; a field's description does"],
             steps_expect=[{"clauses_include": ["7.18"]}], save={"mode": "none"}))
    w2, n2 = widget(True)
    add(check_case("widgets/a-widget-with-tu-in-a-form-element", _Raw(w2), [], "ISO 14289-1 7.18.1", empty=True, vera=True))
    add(case(S, OP, "widgets/a-widget-with-tu-is-saved", w2, [], [SV], [PDFUA1, "ISO 14289-1 7.18.1"], save=SAVE, output={"vera": OK1, "visible": True}))
    w3, n3 = widget(True, in_form=False)
    add(check_case("widgets/a-widget-outside-a-form-element", _Raw(w3), ["7.18"], "ISO 14289-1 7.18.4: a widget annotation is in a Form structure element"))
    # -- fonts: the Unicode mapping ------------------------------------------------------------------------------------------
    d, p, r = type0_doc(False)
    add(check_case("fonts/type0-identity-h-without-tounicode", _Raw(d.finish()), ["7.21.7"], "ISO 14289-1 7.21.7: every character has a Unicode mapping; Identity-H codes are glyph ids", vera=["7.21.7"], rows=(CK,)))
    d, p, r = type0_doc(False)
    add(refuse("fonts/the-save-refuses-a-font-without-a-unicode-mapping", d.finish(), ["7.21.7"], "ISO 14289-1 7.21.7", [SV], vera=["7.21.7"]))
    d, p, r = type0_doc(True)
    add(check_case("fonts/type0-identity-h-with-tounicode", _Raw(d.finish()), [], "ISO 14289-1 7.21.7", empty=True, vera=True, rows=(CK,)))
    d, p, r = type0_doc(True)
    add(case(S, OP, "fonts/type0-with-tounicode-is-saved", d.finish(), [], [SV], [PDFUA1, "ISO 14289-1 7.21.7"], save=SAVE, output={"vera": OK1, "visible": True, "text_same_as_input": True}))
    d, p, r = mk()
    d.font_dict_extra = {"Encoding": {"Type": Name("Encoding"), "BaseEncoding": Name("WinAnsiEncoding"), "Differences": [200, Name("uni0041")]}}
    add(check_case("fonts/a-differences-encoding-without-tounicode", _Raw(d.finish()), ["7.21.7"],
                   "pdfua doc: a font needs a /ToUnicode unless its encoding determines Unicode (a standard encoding without /Differences); ISO 14289-1 7.21.7",
                   vera=["7.21.6"], rows=(CK,)))
    # -- the position of a finding ------------------------------------------------------------------------------------------------
    d, p, r = mk(lang=None)
    add(case(S, OP, "positions/a-finding-about-the-catalog-has-no-object-and-no-page", d.finish(), [step("check_ua")], [CK], [PDFUA1, "PdfUAViolation.ObjectNumber and PageIndex: -1 when the finding concerns the file or the catalog as a whole", M],
             steps_expect=[{"at": [{"clause": "7.2", "object_number": -1, "page_index": -1}]}], save={"mode": "none"}, open_={"editing": False}))
    d, p, r = mk(); p.gap(); fig = r.add("Figure"); p.rect(100, 500, 50, 50, fig)
    add(case(S, OP, "positions/a-figure-without-alt-names-its-element-and-page", d.finish(), [step("check_ua")], [CK], [PDFUA1, "PdfUAViolation.ObjectNumber: the indirect object the problem was found in; PageIndex: the zero-based page", M],
             steps_expect=[{"at": [{"clause": "7.3", "object_number": fig.ref}]}], save={"mode": "none"}, open_={"editing": False}))
    d, p, r = mk(); q = d.page(); lk = r.add("P"); q.line("Second page", lk); n = q.link((72, 480, 150, 495), "https://example.org", lk.add("Link"))
    add(case(S, OP, "positions/the-page-index-counts-from-zero", d.finish(), [step("check_ua")], [CK], [PDFUA1, "PdfUAViolation.PageIndex is the zero-based page the problem was found on", M],
             steps_expect=[{"at": [{"clause": "7.18.5", "object_number": n, "page_index": 1}]}], save={"mode": "none"}, open_={"editing": False}))
    d, p, r = mk(); p.gap(); lk = r.add("P"); p.line("Visit", lk); n = p.link((72, 480, 150, 495), "https://example.org", lk.add("Link"))
    add(case(S, OP, "positions/a-link-without-contents-names-the-annotation", d.finish(), [step("check_ua")], [CK], [PDFUA1, "PdfUAViolation.ObjectNumber: the annotation object", M],
             steps_expect=[{"at": [{"clause": "7.18.5", "object_number": n, "page_index": 0}]}], save={"mode": "none"}, open_={"editing": False}))
    d, p, r = mk(embed_font=False)
    pdf = d.finish()
    add(case(S, OP, "positions/a-font-that-is-not-embedded-names-the-font", pdf, [step("check_ua")], [CK], [PDFUA1, "PdfUAViolation.ObjectNumber: the font dictionary", M],
             steps_expect=[{"at": [{"clause": "7.21.4.1", "object_number": object_of(pdf, rb"/Type /Font /Subtype /TrueType")}]}], save={"mode": "none"}, open_={"editing": False}))
    d2, p2, r2 = mk(lang=None)
    for i in range(30):
        p2.rect(100 + (i % 10) * 20, 600 - (i // 10) * 30, 10, 10, r2.add("Figure"))
    add(case(S, OP, "positions/more-than-twenty-findings-of-one-kind-are-cut-off", d2.finish(), [step("check_ua")], [CK],
             [PDFUA1, "pdfua doc: at most 2000 findings are listed; more than twenty of one kind are cut off, and other kinds are still listed", M],
             steps_expect=[{"clause_max": {"7.3": 20}, "clauses_include": ["7.3", "7.2"]}], save={"mode": "none"}, open_={"editing": False}))
    # -- PDF/UA-2: structure destinations, the table of contents ---------------------------------------------------------------
    def toc(kind: str, toci_ref: bool):
        d, p, r = mk(ua=2)
        d.ns17 = True
        p.gap()
        target = r.kids[0]
        entry = r.add("TOC").add("TOCI")
        ref = entry.add("Reference")
        p.line("Harbor report", ref)
        extra = {"page": {"Dest": lambda pr: [Ref(pr[0]), Name("Fit")]},
                 "goto-page": {"A": {"S": Name("GoTo"), "D": lambda pr: [Ref(pr[0]), Name("Fit")]}},
                 "goto-sd": {"A": {"S": Name("GoTo"), "SD": [Ref(target.ref), Name("Fit")]}},
                 "dest-sd": {"Dest": [Ref(target.ref), Name("Fit")]}}[kind]
        p.link((72, 400, 150, 415), "", ref, contents="Harbor", extra=extra)
        if toci_ref:
            entry.props["Ref"] = [Ref(target.ref)]
        return d
    SD = "ISO 14289-2 8.8: a link or GoTo action that goes inside the document is a structure destination"
    add(check_case("check2/a-goto-to-a-page-is-not-a-structure-destination", toc("goto-page", True), ["8.8"], SD, rows=(PART2,), part=2, flavour="ua2", vera=["8.8"]))
    add(check_case("check2/a-goto-to-a-structure-element-is-a-structure-destination", toc("goto-sd", True), [], SD, rows=(PART2,), part=2, flavour="ua2", vera=True, empty=True))
    add(check_case("check2/a-link-destination-that-names-an-element", toc("dest-sd", True), [], SD, rows=(PART2,), part=2, flavour="ua2", vera=True, empty=True))
    add(check_case("check2/a-link-destination-that-names-a-page", toc("page", True), ["8.8"],
                   "ISO 14289-2 8.8 as the documentation applies it to every link: a destination inside the document is a structure destination", rows=(PART2,), part=2))
    add(check_case("check2/a-toci-without-ref", toc("goto-sd", False), ["8.2.5.8"], "ISO 14289-2 8.2.5.8: a TOCI has /Ref", rows=(PART2,), part=2, flavour="ua2", vera=["8.2.5.8"]))
    add(case(S, OP, "prepare/part-2-fills-a-toci-ref-from-the-structure-destination-of-its-link", toc("goto-sd", False).finish(), [step("prepare_ua", options={"part": 2})], [PR, PART2],
             [PDFUA2, "ISO 14289-2 8.2.5.8; pdfua doc: /Ref on a TOCI is taken from the structure destination of the link inside it"], steps_expect=[{"empty": True}], save=SAVE2,
             output={"version": "2.0", "vera": {"ua2": True}, "visible": True}, expect_extra={"input_vera": {"ua2": ["8.2.5.8"]}}))
    add(case(S, OP, "prepare/part-2-cannot-fill-a-toci-ref-from-a-page-destination", toc("goto-page", False).finish(), [step("prepare_ua", options={"part": 2})], [PR, PART2],
             [PDFUA2, "pdfua doc: a TOCI whose link goes to a page has no structure destination to take /Ref from"], steps_expect=[{"clauses_include": ["8.2.5.8", "8.8"]}], save={"mode": "none"}))
    add(refuse("save/part-2-refuses-a-page-destination", toc("goto-page", True).finish(), ["8.8"], "pdfua doc: OnePDF cannot choose the element for an existing page destination, so the file is refused",
               [SV, PART2], vera=["8.8"], flavour="ua2", save=SAVE2, part=PDFUA2))
    d = toc("goto-sd", True)
    add(case(S, OP, "save/part-2-writes-a-toc-with-structure-destinations", d.finish(), [], [SV, PART2], [PDFUA2, SD], save=SAVE2, output={"version": "2.0", "vera": {"ua2": True}, "visible": True}))
    # outline items
    def outline(kind: str):
        d, p, r = mk(ua=2)
        target = r.kids[0]
        root, item = d.pdf.reserve(), d.pdf.reserve()
        d.catalog_extra["Outlines"] = Ref(root)
        def fill(ctx):
            dest = ({"A": {"S": Name("GoTo"), "SD": [Ref(target.ref), Name("Fit")]}} if kind == "sd" else {"A": {"S": Name("GoTo"), "D": [Ref(ctx.page_refs[0]), Name("Fit")]}})
            ctx.doc.pdf.set(root, {"Type": Name("Outlines"), "First": Ref(item), "Last": Ref(item), "Count": 1})
            ctx.doc.pdf.set(item, {"Title": Raw(lit("Harbor report")), "Parent": Ref(root), **dest})
        return d.finish(tweak=fill)
    add(case(S, OP, "check2/an-outline-item-to-a-page", outline("page"), [step("check_ua", part=2)], [PART2], [PDFUA2, "ISO 14289-2 8.8: an outline item that goes inside the document is a structure destination"],
             steps_expect=[{"clauses_include": ["8.8"]}], save={"mode": "none"}, open_={"editing": False}, expect_extra={"input_vera": {"ua2": ["8.8"]}}))
    add(case(S, OP, "check2/an-outline-item-to-a-structure-element", outline("sd"), [step("check_ua", part=2)], [PART2], [PDFUA2, "ISO 14289-2 8.8"],
             steps_expect=[{"empty": True}], save={"mode": "none"}, open_={"editing": False}, expect_extra={"input_vera": {"ua2": True}}))
    # -- MathML and associated files -------------------------------------------------------------------------------------------------
    def formula(kind: str):
        d, p, r = mk(ua=2)
        d.ns_extra = {"math": MATH}
        p.gap()
        if kind == "math-in-p":
            p.line("x+1", r.add("P").add("math", nskey="math"))
        elif kind == "math":
            p.line("x+1", r.add("Formula", Alt="x plus one").add("math", nskey="math"))
        else:
            f = r.add("Formula", Alt="x plus one")
            xml = b'<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>'
            st = d.pdf.stream({"Type": Name("EmbeddedFile"), "Subtype": Name("application#2Fmathml+xml")}, xml)
            fs = {"Type": Name("Filespec"), "F": Raw(lit("m.xml")), "UF": Raw(lit("m.xml"))}
            if kind != "af-no-relationship":
                fs["AFRelationship"] = Name("Supplement")
            if kind != "af-no-embedded-file":
                fs["EF"] = {"F": Ref(st), "UF": Ref(st)}
            f.props["AF"] = [Ref(d.pdf.add(fs))]
            p.line("x+1", f)
        return d
    MA = "ISO 14289-2 8.2.5.29: MathML elements occur only below a Formula; an associated file of a Formula has /AFRelationship and embeds its data (ISO 32000-2 14.13)"
    add(check_case("check2/mathml-below-a-formula", formula("math"), [], MA, rows=(PART2,), part=2, flavour="ua2", vera=True, empty=True))
    add(check_case("check2/mathml-below-a-paragraph", formula("math-in-p"), ["8.2.5.29"], MA, rows=(PART2,), part=2, flavour="ua2", vera=["8.2.5.29"]))
    add(check_case("check2/a-formula-with-an-associated-file", formula("af"), [], MA, rows=(PART2,), part=2, flavour="ua2", vera=True, empty=True))
    add(check_case("check2/an-associated-file-without-a-relationship", formula("af-no-relationship"), ["8.2.5.29"], MA, rows=(PART2,), part=2))
    add(check_case("check2/an-associated-file-without-embedded-data", formula("af-no-embedded-file"), ["8.2.5.29"], MA, rows=(PART2,), part=2))
    return o


class _Raw:
    """A prebuilt file where `check_case` expects a document with `finish()`."""

    def __init__(self, data: bytes):
        self.data = data

    def finish(self) -> bytes:
        return self.data
