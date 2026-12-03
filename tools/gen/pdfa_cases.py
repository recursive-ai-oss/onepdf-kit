"""Cases of suite `pdfa`: PDF/A checks, conformance saves and their refusals (docs/suite-pdfa.md).

Every input is built here (pdfa_common, pdfa_defects). The expectation is what ISO 19005-2/-3 requires of the output,
witnessed by veraPDF on the saved bytes (and, for a refusal, on the input: it must fail the clause the case names).
"""

from __future__ import annotations

from .casegen import Spec
from . import pdfa_defects as D
from .pdfa_common import B, icc_rgb, xmp_packet

OP = "pdfa_work"
SPEC = {
    "2": "ISO 19005-2:2011 (PDF/A-2)", "3": "ISO 19005-3:2012 (PDF/A-3)",
}
PROV = {"generator": "tools/gen/pdfa_cases.py (every byte of the input is chosen by the generator; the expectation follows the clauses in refs)",
        "witness": "veraPDF 1.28.2 validates every saved file for the flavour the case claims (and the input of a refusal for the clause it names); "
                   "qpdf 12.4.2 --check reads every saved file"}
HEX = "4B49544B49544B49544B49544B49544B"


def fl(part, conf):
    return f"{part}{conf.lower()}"


def opts(part=2, conf="B", **kw):
    o = {"part": part, "conformance": conf}
    o.update(kw)
    return o


def mk(cid, pdf, steps, expect, rows, refs, *, provider=None, open_=None, note="", files=None, inputs=None):
    args = {"steps": steps}
    if pdf is None:
        args["create"] = True
    if provider:
        args["provider"] = provider
    if open_:
        args["open"] = open_
    ex = {"status": "ok"}
    ex.update(expect)
    prov = dict(PROV)
    if note:
        prov["note"] = note
    return Spec(id=f"own:pdfa/{cid}", suite="pdfa", refs=refs, expect=ex, args=args, op=OP, operation_extra={"inputs": {k: {"file": v} for k, v in inputs.items()}} if inputs else {}, files=({"input.pdf": pdf} if pdf is not None else {}) | (files or {}),
                tags=[f"feature:{r}" for r in sorted(set(rows))], requires=[OP], provenance=prov)


def save(part=2, conf="B", **kw):
    d = {"do": "save", "options": opts(part, conf)}
    d.update(kw)
    return d


def out(part, conf, **kw):
    e = {"verapdf": fl(part, conf), "xmp": {"part": str(part), "conformance": conf}, "header_version": "1.7"}
    e.update(kw)
    return e


XMP_REF = "ISO 19005-2:2011 6.6.4 (identification in XMP)"


def made(font="Helvetica", text="Standard text"):
    """Steps that build the document with the library's own AddStandardFont (the only fonts EmbedLibraryFonts replaces)."""
    return [{"do": "set_info", "key": "Title", "value": "Quarterly report"}, {"do": "blank_page", "width": 612, "height": 792},
            {"do": "std_text", "font": font, "size": 12, "text": text, "x": 72, "y": 700}]


def cases() -> list:
    C = []
    add = C.append
    base_refs = ["ISO 19005-2:2011 6 (requirements)"]

    # ---- the document as the starting point ----------------------------------------------------------
    def plain(font="tt", **kw):
        return B(font, **kw)

    def claimed(font="tt", part=2, conf="B", **kw):
        b = B(font, **kw)
        b.pdfa_claim(part, conf)
        return b

    # -- save: repairs and parts -------------------------------------------------------------------------
    b = plain()
    add(mk("save/repair/intent-and-xmp", b.finish(), [save()], {"outputs": [out(2, "B", grep={"present": [r"/GTS_PDFA1"], "absent": [r"/Encrypt"]},
                                                                                    count={r"/OutputIntents": 1})]},
           ["pdfa.save", "pdfa.prepare", "pdfa.xmp", "pdfa.options.part", "pdfa.options.conformance"],
           ["ISO 19005-2:2011 6.2.3 (output intent)", XMP_REF, "ISO 19005-2:2011 6.6.2.1 (metadata stream)"],
           note="an embedded TrueType font and no metadata: the save adds the sRGB intent and the XMP packet"))
    b = claimed()
    add(mk("save/already-conforming/kept", b.finish(), [save()],
           {"input_verapdf": {"flavour": "2b", "compliant": True},
            "outputs": [out(2, "B", count={r"/OutputIntents": 1, r"/Type\s*/Metadata": 1})]},
           ["pdfa.save", "pdfa.xmp"], ["ISO 19005-2:2011 6.2.3", XMP_REF],
           note="a file that already conforms keeps its one intent and one metadata stream"))
    for part in (2, 3):
        for conf in ("B", "U"):
            add(mk(f"save/levels/part{part}-{conf.lower()}-standard-font", None, made() + [save(part, conf)],
                   {"outputs": [out(part, conf, grep={"present": [r"/FontFile2", r"/BaseFont\s*/[A-Z]{6}\+"]})]},
                   ["pdfa.save", "pdfa.options.part", "pdfa.options.conformance", "pdfa.options.libraryfonts", "pdfa.prepare"],
                   [SPEC[str(part)] + f" level {conf} (6.2.11.4.1 fonts embedded; 6.2.11.7 Unicode)", XMP_REF], provider="package",
                   note="the document is made with AddStandardFont; the save embeds a subset of the face behind a subset tag"))
    add(mk("save/fonts/no-face-to-embed-is-refused", None, made() + [save()],
           {"failures": [{"step": 3, "kind": "pdfa"}], "outputs": [], "reports": {"3": {"violations": {"clauses": ["6.2.11.4.1"], "named_object": True}}}},
           ["pdfa.save", "pdfa.options.libraryfonts"], ["ISO 19005-2:2011 6.2.11.4.1 (all fonts shall be embedded)"],
           note="no font provider: the save lists the clause and writes nothing"))
    add(mk("save/fonts/library-fonts-off-is-refused", None, made() + [save(options=opts(2, "B", library_fonts=False))],
           {"failures": [{"step": 3, "kind": "pdfa"}], "outputs": [], "reports": {"3": {"violations": {"clauses": ["6.2.11.4.1"]}}}},
           ["pdfa.options.libraryfonts", "pdfa.save"], ["ISO 19005-2:2011 6.2.11.4.1"], provider="package",
           note="the face is available but EmbedLibraryFonts is false"))
    b = plain("helv")
    add(mk("save/fonts/fonts-of-the-file-are-never-replaced", b.finish(), [save()],
           {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.1"]},
            "reports": {"0": {"violations": {"clauses": ["6.2.11.4.1"], "named_object": True}}}},
           ["pdfa.options.libraryfonts", "pdfa.options.substitutefonts", "pdfa.save"], ["ISO 19005-2:2011 6.2.11.4.1"], provider="package",
           note="EmbedLibraryFonts replaces only fonts the library itself added; a Helvetica that came with the file is a violation"))
    b = plain("arial")
    add(mk("save/fonts/substitute-off-leaves-the-font-out", b.finish(), [save()],
           {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.1"]},
            "reports": {"0": {"violations": {"clauses": ["6.2.11.4.1"], "named_object": True}}}},
           ["pdfa.options.substitutefonts", "pdfa.save"], ["ISO 19005-2:2011 6.2.11.4.1"], provider="package",
           note="EmbedSubstituteFonts defaults to false"))
    b = plain("arial")
    add(mk("save/fonts/substitute-on-embeds-with-the-same-name", b.finish(), [save(options=opts(2, "B", substitute_fonts=True))],
           {"outputs": [out(2, "B", grep={"present": [r"/BaseFont\s*/[A-Z]{6}\+Arial", r"/FontFile2"]})]},
           ["pdfa.options.substitutefonts", "pdfa.save"], ["ISO 32000-2 9.6.4 (subset tag)", "ISO 19005-2:2011 6.2.11.4.1"], provider="package",
           note="the subset keeps the file's own font name behind a subset tag"))
    b = plain("arial")
    add(mk("save/fonts/substitute-without-a-face-is-an-error", b.finish(), [save(options=opts(2, "B", substitute_fonts=True))],
           {"failures": [{"step": 0, "kind": "state"}], "outputs": []},
           ["pdfa.options.substitutefonts"], ["ISO 19005-2:2011 6.2.11.4.1"],
           note="a substitute was asked for and no provider exists: an invalid-operation error, nothing written"))

    # -- level U ----------------------------------------------------------------------------------------------
    b = claimed("cid")
    add(mk("save/level-u/composite-font-without-tounicode-is-refused", b.finish(), [save(2, "U")],
           {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "input_verapdf": {"flavour": "2u", "fails": ["6.2.11.7.2"]},
            "reports": {"0": {"violations": {"clauses": ["6.2.11.7"]}}}},
           ["pdfa.options.conformance", "pdfa.save"], ["ISO 19005-2:2011 6.2.11.7 (Unicode mapping, level U)"]))
    b = claimed("cid")
    add(mk("save/level-b/composite-font-without-tounicode-passes", b.finish(), [save(2, "B")],
           {"outputs": [out(2, "B")]}, ["pdfa.options.conformance", "pdfa.save"], ["ISO 19005-2:2011 6.2.11.7 applies to level U and A only"]))
    b = claimed("cid-unicode")
    add(mk("save/level-u/composite-font-with-tounicode", b.finish(), [save(2, "U")],
           {"outputs": [out(2, "U")]}, ["pdfa.options.conformance", "pdfa.save"], ["ISO 19005-2:2011 6.2.11.7.2"]))

    # -- level A -----------------------------------------------------------------------------------------------
    for part in (2, 3):
        b = plain()
        b.tag()
        add(mk(f"save/level-a/part{part}-tagged", b.finish(), [save(part, "A")],
               {"outputs": [out(part, "A", grep={"present": [r"/StructTreeRoot", r"/Lang"]})]},
               ["pdfa.level-a", "pdfa.options.conformance", "pdfa.options.part", "pdfa.save"],
               [SPEC[str(part)] + " 6.7 (logical structure), level A"]))
    b = plain()
    add(mk("save/level-a/untagged-is-refused", b.finish(), [save(2, "A")],
           {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "input_verapdf": {"flavour": "2a", "fails": ["6.7.3.3"]},
            "reports": {"0": {"violations": {"clauses": ["6.7.3"]}}}},
           ["pdfa.level-a"], ["ISO 19005-2:2011 6.7.3 (a level A file has a structure tree)"]))
    b = plain()
    b.tag()
    del b.cat["Lang"]
    add(mk("save/level-a/language-option-fills-a-missing-lang", b.finish(), [save(2, "A", options=opts(2, "A", language="de-DE"))],
           {"outputs": [out(2, "A", grep={"present": [r"/Lang\s*\(de-DE\)"]})]},
           ["pdfa.options.language", "pdfa.level-a"], ["ISO 19005-2:2011 6.7.4 (natural language)"],
           note="the document names no language; Language supplies it"))
    b = plain()
    b.tag("fr-FR")
    add(mk("save/level-a/language-option-does-not-replace-the-files", b.finish(), [save(2, "A", options=opts(2, "A", language="de-DE"))],
           {"outputs": [out(2, "A", grep={"present": [r"/Lang\s*\(fr-FR\)"], "absent": [r"de-DE"]})]},
           ["pdfa.options.language"], ["ISO 19005-2:2011 6.7.4"]))
    b = claimed(conf="A")
    b.tag()
    del b.cat["Lang"]
    add(mk("save/level-a/no-language-anywhere-is-refused", b.finish(), [save(2, "A")],
           {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "input_verapdf": {"flavour": "2a", "compliant": True}},
           ["pdfa.options.language", "pdfa.level-a"], ["ISO 19005-2:2011 6.7.4 (natural language)"],
           note="documented library rule (PdfAOptions.Language: a missing language is reported); veraPDF accepts the input, so the rule is the library's own"))
    b = plain()
    b.tag()
    add(mk("save/level-a/with-pdfua-in-one-file", b.finish(), [save(2, "A", pdfua=True)],
           {"outputs": [out(2, "A", verapdf=["2a", "ua1"], xmp={"part": "2", "conformance": "A"})]},
           ["pdfa.level-a", "pdfa.save"], ["ISO 14289-1 (PDF/UA-1) with ISO 19005-2 level A in one file"],
           note="the title in Info is what PDF/UA needs for DisplayDocTitle"))

    # -- encryption --------------------------------------------------------------------------------------------
    from .pdfcrypt import Crypt
    b = plain("helv")
    b.encrypt(Crypt(4, user=b"", owner=b"owner", file_id=bytes.fromhex(HEX)))
    pdf = b.finish()
    add(mk("save/encrypted/refused-unless-removed", pdf, [save(options=opts(2, "B", substitute_fonts=True))],
           {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "input_verapdf": {"flavour": "2b", "fails": ["6.1.3"]},
            "reports": {"0": {"violations": {"clauses": ["6.1.3"]}}}},
           ["pdfa.save"], ["ISO 19005-2:2011 6.1.3 (the trailer shall not contain Encrypt)"], provider="package"))
    add(mk("save/encrypted/removed-on-request", pdf, [save(options=opts(2, "B", substitute_fonts=True), encryption="remove")],
           {"outputs": [out(2, "B", grep={"absent": [r"/Encrypt"]})]},
           ["pdfa.save"], ["ISO 19005-2:2011 6.1.3"], provider="package"))
    add(mk("save/encrypted/new-encryption-is-an-error", pdf, [save(options=opts(2, "B", substitute_fonts=True), encryption="set")],
           {"failures": [{"step": 0, "kind": "argument"}], "outputs": []},
           ["pdfa.save"], ["ISO 19005-2:2011 6.1.3"], provider="package", note="Encryption = Set together with a PDF/A profile is an argument error"))

    # -- determinism and the header -----------------------------------------------------------------------------
    b = plain("tt", version="1.4")
    b.id_hex = "<" + "A1" * 16 + ">"
    add(mk("save/header/seven-whatever-the-source", b.finish(), [save(document_id=HEX)],
           {"outputs": [out(2, "B", header_version="1.7", grep={"present": [r"/ID\s*\[\s*<" + HEX.lower() + r">"], "absent": [r"a1a1a1a1"]})], "repeat": "fresh"},
           ["pdfa.save"], ["ISO 19005-2:2011 6.1.2 (header %PDF-1.n, n at most 7)"],
           note="a 1.4 source is written as 1.7 with a fixed document id; a second process writes the same bytes"))
    return C
