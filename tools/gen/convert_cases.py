"""Cases of suite `convert`: PDF/A conversion of existing files (docs/suite-convert.md).

Inputs are built here (pdfa_common, pdfa_defects). A converted file is judged by veraPDF for the flavour named, by qpdf, and by what the
case says must be gone or present; a refused file by the clauses it lists, by veraPDF on the input, and by nothing having been written.
"""

from __future__ import annotations

from . import enc
from . import pdfa_defects as D
from .casegen import Spec
from .pdfa_common import B, icc_rgb, jpx_image, xmp_packet
from .pdfa_cases import HEX, fl
from .pdfcrypt import Crypt

OP = "pdfa_convert"
PROV = {"generator": "tools/gen/convert_cases.py (every byte of the input is chosen by the generator; the expectation follows the clauses in refs)",
        "witness": "veraPDF 1.28.2 validates every converted file for the flavour the case claims (and the input of a refusal for the clause it names); "
                   "qpdf 12.4.2 --check reads every converted file; what was removed is read from the file as qpdf writes it"}
R = "ISO 19005-2:2011 6 (requirements)"


def mk(cid, pdf, options, expect, rows, refs, *, via=None, doc_provider=None, note="", editing=None):
    args = {"options": options}
    if editing is not None:
        args["editing"] = editing
    if via:
        args["via"] = via
    if doc_provider:
        args["document_provider"] = doc_provider
    ex = {"status": "ok"}
    ex.update(expect)
    prov = dict(PROV)
    if note:
        prov["note"] = note
    return Spec(id=f"own:convert/{cid}", suite="convert", refs=refs, expect=ex, args=args, op=OP, files={"input.pdf": pdf},
                tags=[f"feature:{r}" for r in sorted(set(rows))], requires=[OP], provenance=prov)


def good(part=2, conf="B", **kw):
    e = {"verapdf": fl(part, conf), "xmp": {"part": str(part), "conformance": conf}, "header_version": "1.7"}
    e.update(kw)
    return e


def has(*kinds, **mins):
    return {"has": [{"kind": k, "min": mins.get(k, 1)} for k in kinds]}


def refused(clauses, witness=None, flavour="2b", **extra):
    e = {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "bytes_written": 0, "reports": {"0": {"violations": {"clauses": clauses}}}}
    if witness is not None:
        e["input_verapdf"] = {"flavour": flavour, "fails": witness}
    e.update(extra)
    return e


def cases() -> list:
    C = []
    add = C.append
    PKG = {"provider": "package"}

    def plain(font="tt", **kw):
        return B(font, **kw)

    # -- the whole conversion ------------------------------------------------------------------------------------
    b = plain()
    add(mk("document/plain-file", b.finish(), {}, {"outputs": [good(grep={"present": [r"/GTS_PDFA1"]})], "profile": "PDF/A-2b",
                                                    "changes": has("OutputIntentAdded"), "warnings": {"empty": True}},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.3 (output intent)", "ISO 19005-2:2011 6.6.2 (metadata)"],
           note="an embedded-font file with no output intent and no metadata becomes PDF/A-2b"))
    b = plain()
    add(mk("changes/metadata-written-when-the-file-had-no-packet", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.6.2.1"]}, "outputs": [good()], "changes": has("MetadataWritten")},
           ["convert.changes"], ["PdfAChangeKind.MetadataWritten: the XMP packet was written or replaced (published documentation)"],
           note="the file has no XMP at all; the converter writes one and the change list must say so"))
    b = plain()
    b.pdfa_claim()
    add(mk("document/already-conforming-file-has-no-repairs", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "compliant": True}, "outputs": [good(count={r"/OutputIntents": 1})],
            "changes": {"lacks": ["EncryptionRemoved", "ActionsRemoved", "AnnotationsRemoved", "EmbeddedFilesRemoved", "ExternalReferencesRemoved",
                                  "StreamsRecompressed", "FontsEmbedded", "FontsRepaired", "OutputIntentAdded", "ColourSpacesAdded", "ForbiddenEntriesRemoved"]}},
           ["convert.document", "convert.changes"], [R], note="nothing but the identification is touched"))
    b = plain()
    add(mk("document/through-the-open-document", b.finish(), {}, {"outputs": [good()], "profile": "PDF/A-2b", "changes": has("OutputIntentAdded")},
           ["convert.document"], [R], via="document", note="PdfDocument.ConvertToPdfA on an open, editable document"))
    for part in (2, 3):
        for conf in ("B", "U"):
            b = plain("cid")
            add(mk(f"options/conformance/part{part}-{conf.lower()}", b.finish(), {"part": part, "conformance": conf},
                   {"outputs": [good(part, conf)], "profile": f"PDF/A-{part}{conf.lower()}"},
                   ["convert.options.conformance", "convert.document"], [f"ISO 19005-{part}:2011 level {conf}", "ISO 19005-2:2011 6.2.11.7 (Unicode mapping for level U)"],
                   note="a composite font without /ToUnicode: level U writes one from the font program"))
    b = plain()
    add(mk("options/conformance/level-a-is-an-argument-error", b.finish(), {"conformance": "A"},
           {"failures": [{"step": 0, "kind": "argument"}], "outputs": [], "bytes_written": 0},
           ["convert.options.conformance"], ["ISO 19005-2:2011 6.7 (level A needs the logical structure)"],
           note="documented: level A needs a structure the converter does not invent"))
    b = plain("cid-unicode", unicode_value=0)
    add(mk("options/conformance/level-u-tounicode-with-a-forbidden-value-is-refused", b.finish(), {"conformance": "U"},
           refused(["6.2.11.7"], ["6.2.11.7.2"], "2u"),
           ["convert.options.conformance", "convert.refuse"], ["ISO 19005-2:2011 6.2.11.7.2 (ToUnicode shall not map to U+0000, U+FEFF or U+FFFE)"],
           note="a /ToUnicode that maps a shown code to U+0000"))

    # -- encryption, passwords -------------------------------------------------------------------------------------
    b = plain("helv")
    b.encrypt(Crypt(4, user=b"secret", owner=b"owner", file_id=bytes.fromhex(HEX)))
    enc_pdf = b.finish()
    add(mk("options/password/right-password-removes-encryption", enc_pdf, {"password": "secret", **PKG},
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved", "FontsEmbedded")},
           ["convert.options.password", "convert.document", "convert.changes"], ["ISO 19005-2:2011 6.1.3 (no Encrypt)", "ISO 32000-2 7.6 (security handler)"]))
    add(mk("options/password/missing-password", enc_pdf, PKG, {"failures": [{"step": 0, "kind": "password"}], "outputs": [], "bytes_written": 0},
           ["convert.options.password", "convert.refuse"], ["ISO 32000-2 7.6.4 (the user password opens the file)"]))
    add(mk("options/password/wrong-password", enc_pdf, {"password": "nope", **PKG}, {"failures": [{"step": 0, "kind": "password"}], "outputs": [], "bytes_written": 0},
           ["convert.options.password", "convert.refuse"], ["ISO 32000-2 7.6.4"]))
    add(mk("options/password/document-already-open", enc_pdf, {"password": "secret", **PKG},
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved")},
           ["convert.options.password", "convert.document"], ["ISO 32000-2 7.6.4"], via="document", note="opened with the password, then converted"))

    # -- fonts -------------------------------------------------------------------------------------------------------
    b = plain("helv")
    add(mk("options/substitute/standard-font-is-embedded", b.finish(), PKG,
           {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.1"]},
            "outputs": [good(grep={"present": [r"/FontFile2", r"/BaseFont\s*/[A-Z]{6}\+"]})], "changes": has("FontsEmbedded")},
           ["convert.options.substitute", "convert.options.fontprovider", "convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.4.1", "ISO 32000-2 9.6.4 (subset tag)"],
           note="the Fonts package's face is embedded under a subset tag"))
    b = plain("arial")
    add(mk("options/substitute/alias-is-embedded-with-the-files-widths", b.finish(), PKG,
           {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.1"]}, "outputs": [good(grep={"present": [r"/BaseFont\s*/[A-Z]{6}\+Arial"]})], "changes": has("FontsEmbedded")},
           ["convert.options.substitute", "convert.document"], ["ISO 19005-2:2011 6.2.11.4.1"]))
    b = plain("helv")
    add(mk("options/substitute/off-refuses-the-file", b.finish(), {"substitute_fonts": False, **PKG},
           refused(["6.2.11.4.1"], ["6.2.11.4.1"]) | {"reports": {"0": {"violations": {"clauses": ["6.2.11.4.1"], "named_object": True}}}},
           ["convert.options.substitute", "convert.refuse"], ["ISO 19005-2:2011 6.2.11.4.1"], note="EmbedSubstituteFonts false: the unembedded font stays a violation"))
    b = plain("helv")
    add(mk("options/fontprovider/none-available-refuses-the-file", b.finish(), {}, refused(["6.2.11.4.1"], ["6.2.11.4.1"]),
           ["convert.options.fontprovider", "convert.refuse"], ["ISO 19005-2:2011 6.2.11.4.1"], note="no provider on the options, the document or the process"))
    b = plain("helv")
    add(mk("options/fontprovider/document-provider-is-used", b.finish(), {}, {"outputs": [good(grep={"present": [r"/FontFile2"]})], "changes": has("FontsEmbedded")},
           ["convert.options.fontprovider"], ["ISO 19005-2:2011 6.2.11.4.1"], via="document", doc_provider="package",
           note="FontProvider null on the options: the document's own provider supplies the face"))
    b = plain("unknown")
    add(mk("options/unknownfonts/default-gives-a-stand-in", b.finish(), PKG,
           {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.1"]}, "outputs": [good(grep={"present": [r"/FontFile2"]})],
            "changes": has("FontsEmbedded"), "warnings": {"match": ["KitSerifMissing"]}},
           ["convert.options.unknownfonts", "convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.4.1"],
           note="a serif, non-symbolic font the library has no face for: a serif stand-in, listed in the warnings by name"))
    b = plain("unknown")
    add(mk("options/unknownfonts/off-refuses-the-file", b.finish(), {"unknown_fonts": False, **PKG}, refused(["6.2.11.4.1"], ["6.2.11.4.1"]),
           ["convert.options.unknownfonts", "convert.refuse"], ["ISO 19005-2:2011 6.2.11.4.1"]))
    b = plain("unknown", flags=4)
    add(mk("options/unknownfonts/symbolic-fonts-are-never-replaced", b.finish(), PKG, refused(["6.2.11.4.1"], ["6.2.11.4.1"]),
           ["convert.options.unknownfonts", "convert.refuse"], ["ISO 19005-2:2011 6.2.11.4.1", "ISO 32000-2 9.8.2 (Symbolic flag)"],
           note="a symbolic font's codes do not mean letters, so no stand-in is chosen"))
    b = plain("symbol")
    add(mk("options/substitute/symbol-gets-a-math-face", b.finish(), PKG,
           {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.1"]}, "outputs": [good(grep={"present": [r"/FontFile2"]})], "changes": has("FontsEmbedded")},
           ["convert.options.substitute", "convert.document"], ["ISO 19005-2:2011 6.2.11.4.1"], note="the Fonts package covers Symbol's glyph names with a math face"))
    # widths of an embedded font: repaired up to 12 units
    for delta, ok in ((8, True), (12, True), (13, False)):
        b = plain("tt", width_delta=delta)
        if ok:
            add(mk(f"fonts/widths/differ-by-{delta}-are-corrected", b.finish(), {},
                   {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.5"]}, "outputs": [good()], "changes": has("FontsRepaired")},
                   ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.5 (widths agree with the font program)"],
                   note=f"every /Widths entry is {delta} units off the font program: corrected, at most 12 units"))
        else:
            add(mk(f"fonts/widths/differ-by-{delta}-are-refused", b.finish(), {}, refused(["6.2.11.5"], ["6.2.11.5"]),
                   ["convert.refuse", "convert.document"], ["ISO 19005-2:2011 6.2.11.5"], note="correcting a 13-unit difference would move text: the file is refused"))
    b = plain("cid", content="BT /F1 12 Tf 72 700 Td <0000> Tj ET")
    b.pdfa_claim()
    add(mk("refuse/fonts/notdef-is-drawn", b.finish(), {}, refused(["6.2.11.8"], ["6.2.11.8"]),
           ["convert.refuse"], ["ISO 19005-2:2011 6.2.11.8 (.notdef shall not be referenced)"], note="the text selects glyph 0 of an embedded font"))

    # -- forbidden features ----------------------------------------------------------------------------------------------
    def one(cid, fn, absent, kinds, clause, rows=(), refs=(), grep_present=(), note="", options=None, **mins):
        b = plain()
        b.pdfa_claim()
        fn(b)
        add(mk(f"forbidden/{cid}", b.finish(), options or {},
               {"input_verapdf": {"flavour": "2b", "fails": [clause]},
                "outputs": [good(grep={"absent": list(absent), "present": list(grep_present)})], "changes": has(*kinds, **mins)},
               ["convert.document", "convert.changes", *rows], list(refs) or [f"ISO 19005-2:2011 {clause}"], note=note))

    one("javascript-action", D.javascript, [r"/JavaScript", r"/JS"], ["ActionsRemoved"], "6.5.1", note="a link annotation whose action runs a script")
    one("launch-action", D.launch, [r"/Launch"], ["ActionsRemoved"], "6.5.1")
    one("hidden-annotation", D.hidden_annotation, [r"/Subtype\s*/Square"], ["AnnotationsRemoved"], "6.3.2", note="an annotation with the Hidden flag is dropped")
    one("lzw-stream", D.lzw_stream, [r"LZWDecode"], ["StreamsRecompressed"], "6.1.7.2", grep_present=[r"0\.8 g 72 600 50 20 re f"],
        note="the form's content is stored again with Flate and still holds the same operators")
    one("transfer-function", D.transfer, [r"/TR\b"], ["ForbiddenEntriesRemoved"], "6.2.5")
    one("halftone-program", D.halftone, [r"/HTP"], ["ForbiddenEntriesRemoved"], "6.2.5")
    one("blend-mode", D.blend, [r"/KitBlend"], ["ForbiddenEntriesRemoved"], "6.2.10", note="a blend mode outside the list is reset")
    one("interpolate", D.interpolate, [r"/Interpolate\s+true"], ["ForbiddenEntriesRemoved"], "6.2.8")
    one("image-alternates", D.bad_xobject_alternates, [r"/Alternates"], ["ForbiddenEntriesRemoved"], "6.2.8")
    one("optional-content-as", D.oc_as, [r"/AS\b"], ["ForbiddenEntriesRemoved"], "6.9")

    def external(b):
        n = b.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 612 792] /F (kit-external.bin)", "0.8 g 72 600 50 20 re f")
        b.res["XObject"] = f"<< /Fm1 {n} 0 R >>"
        b.content += " /Fm1 Do"
    one("external-stream-reference", external, [r"kit-external"], ["ExternalReferencesRemoved"], "6.1.7.1", grep_present=[r"0\.8 g 72 600 50 20 re f"],
        note="the stream keeps its own data and loses the file specification")

    def extra_metadata(b):
        n = b.p.stream("/Type /Metadata /Subtype /XML", xmp_packet(None, None, title="Other"))
        b.page["Metadata"] = f"{n} 0 R"
    b = plain()
    b.pdfa_claim()
    extra_metadata(b)
    add(mk("forbidden/metadata-on-a-page", b.finish(), {},
           {"outputs": [good(grep={"absent": [r"Other"]})], "changes": has("MetadataRemoved")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.6.2.1 (the document's metadata stream)"],
           note="documented behaviour: only the document's own packet is kept (veraPDF accepts a page packet)"))
    # two of the same kind: the count
    b = plain()
    b.pdfa_claim()
    D.hidden_annotation(b)
    D.hidden_annotation(b)
    add(mk("forbidden/hidden-annotations-are-counted", b.finish(), {},
           {"outputs": [good(grep={"absent": [r"/Subtype\s*/Square"]})], "changes": {"has": [{"kind": "AnnotationsRemoved", "min": 2}]}},
           ["convert.changes", "convert.document"], ["ISO 19005-2:2011 6.3.2"], note="Count is how many objects the change was made to"))
    # part 2 removes embedded files, part 3 completes them
    b = plain()
    b.pdfa_claim()
    D.embedded_file(b)
    add(mk("forbidden/embedded-file-is-removed-in-part-2", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.8"]}, "outputs": [good(grep={"absent": [r"/EmbeddedFile", r"/EF\b"]})], "changes": has("EmbeddedFilesRemoved")},
           ["convert.document", "convert.changes", "convert.options.conformance"], ["ISO 19005-2:2011 6.8"]))
    b = plain()
    b.pdfa_claim(3)
    D.embedded_file(b)
    add(mk("forbidden/embedded-file-is-completed-in-part-3", b.finish(), {"part": 3},
           {"input_verapdf": {"flavour": "3b", "fails": ["6.8"]},
            "outputs": [good(3, "B", grep={"present": [r"/EmbeddedFile", r"/AFRelationship\s*/", r"/AF\s*\[", r"/Params"]})], "changes": has("EmbeddedFilesCompleted")},
           ["convert.document", "convert.changes", "convert.options.conformance"], ["ISO 19005-3:2011 6.8 (associated files)"],
           note="the file stays and gains /AFRelationship, a listing in /AF, a MIME type and a date"))
    # forbidden features kept when removal is off
    for cid, fn, clause in (("javascript", D.javascript, "6.5.1"), ("hidden-annotation", D.hidden_annotation, "6.3.2"), ("embedded-file", D.embedded_file, "6.8")):
        b = plain()
        b.pdfa_claim()
        fn(b)
        add(mk(f"options/forbidden/off-refuses-{cid}", b.finish(), {"remove_forbidden": False}, refused([clause], [clause]),
               ["convert.options.forbidden", "convert.refuse"], [f"ISO 19005-2:2011 {clause}"], note="RemoveForbiddenFeatures false: what is forbidden stays a violation"))
    b = plain()
    b.pdfa_claim()
    D.no_print_flag(b)
    add(mk("options/forbidden/off-still-adds-and-fixes", b.finish(), {"remove_forbidden": False}, {"outputs": [good()]},
           ["convert.options.forbidden", "convert.document"], ["ISO 19005-2:2011 6.3.2"], note="repairs that add or fix are not removals: the print flag is still set"))

    # -- colour --------------------------------------------------------------------------------------------------------------------
    b = plain("none", content="1 0 0 rg 72 600 50 20 re f")
    add(mk("colour/device-rgb-gets-the-intent", b.finish(), {}, {"input_verapdf": {"flavour": "2b", "fails": ["6.2.4.3"]},
                                                                   "outputs": [good(grep={"present": [r"/GTS_PDFA1"]})], "changes": has("OutputIntentAdded")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.4.3 (device colour needs an intent or a default space)"]))
    b = plain("none", content="0 0 0 1 k 72 600 50 20 re f")
    add(mk("colour/device-cmyk-gets-a-cmyk-intent", b.finish(), {}, {"input_verapdf": {"flavour": "2b", "fails": ["6.2.4.3"]},
                                                                       "outputs": [good(grep={"present": [r"/GTS_PDFA1", r"/N 4"]})], "changes": has("OutputIntentAdded")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.4.3", "ISO 19005-2:2011 6.2.3 (the CMYK destination profile)"],
           note="a generated CMYK profile is chosen because the page paints in DeviceCMYK only"))
    b = plain("none", content="1 0 0 rg 72 600 50 20 re f 0 0 0 1 k 72 640 50 20 re f")
    add(mk("colour/mixed-rgb-and-cmyk-gets-default-spaces", b.finish(), {}, {"input_verapdf": {"flavour": "2b", "fails": ["6.2.4.3"]},
                                                                              "outputs": [good(grep={"present": [r"/DefaultCMYK"], "absent": [r"/DefaultRGB"]})], "changes": has("ColourSpacesAdded")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.4.3 (a Default space stands in for the intent where the intent does not cover a space)"],
           note="the sRGB intent covers the RGB painting; DefaultCMYK covers the CMYK painting"))
    b = plain("none", content="/CS1 cs 1 scn 72 600 50 20 re f /CS2 cs 1 scn 72 640 50 20 re f")
    fn = b.add("<< /FunctionType 2 /Domain [0 1] /N 1 /C0 [1] /C1 [0] >>")
    fn3 = b.add("<< /FunctionType 2 /Domain [0 1] /N 1 /C0 [1 1 1] /C1 [0 0 0] >>")
    b.res["ColorSpace"] = f"<< /CS1 [/Separation /KitSpot /DeviceGray {fn} 0 R] /CS2 [/Separation /KitSpot /DeviceRGB {fn3} 0 R] >>"
    b.pdfa_claim()
    add(mk("refuse/colour/spot-colours-of-one-name-with-different-alternates", b.finish(), {}, refused(["6.2.4.4"], ["6.2.4.4"]),
           ["convert.refuse"], ["ISO 19005-2:2011 6.2.4.4 (Separation colorants of one name share their alternate)"]))

    # -- metadata and identity -----------------------------------------------------------------------------------------------------
    b = plain("tt", info={"Producer": "Kit generator"})
    b.metadata(xmp_packet(1, "B", title="Only in the packet"))
    b.intent()
    add(mk("metadata/xmp-is-rebuilt-and-its-own-properties-move-to-info", b.finish(), {},
           {"outputs": [good(xmp={"part": "2", "conformance": "B", "title": "Only in the packet", "absent": ["<pdfaid:part>1<"]}, grep={"present": [r"/Title\s*\(Only in the packet\)"]})],
            "changes": has("MetadataWritten")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.6.2.3 (XMP and Info agree)", "ISO 19005-2:2011 6.6.4"],
           note="the old packet's claim is never trusted; what only it said is copied to Info first"))
    b = plain()
    b.id_hex = "<" + "A1" * 16 + ">"
    add(mk("options/id/fixed-id-replaces-the-files", b.finish(), {"document_id": HEX.lower()},
           {"outputs": [good(grep={"present": [r"/ID\s*\[\s*<" + HEX.lower() + r">"], "absent": [r"a1a1a1a1"]})]},
           ["convert.options.id"], ["ISO 19005-2:2011 6.1.3 (/ID)", "ISO 32000-2 14.4 (file identifiers)"], note="the input has another identifier"))
    b = plain()
    b.id_hex = None
    add(mk("options/id/fixed-id-for-a-file-without-one", b.finish(), {"document_id": HEX.lower()},
           {"outputs": [good(grep={"present": [r"/ID\s*\[\s*<" + HEX.lower() + r">"]})]},
           ["convert.options.id"], ["ISO 19005-2:2011 6.1.3 (/ID)", "ISO 32000-2 14.4 (file identifiers)"]))
    b = plain()
    b.id_hex = None
    add(mk("options/id/same-input-same-bytes", b.finish(), {"document_id": "00112233445566778899AABBCCDDEEFF"},
           {"outputs": [good()], "repeat": "fresh"}, ["convert.options.id"], ["ISO 32000-2 14.4"], note="with a document id the output is reproducible across processes"))
    b = plain()
    add(mk("options/id/existing-id-is-kept", b.finish(), {},
           {"outputs": [good(grep={"present": [r"/ID\s*\[\s*<" + HEX.lower() + r">"]})]},
           ["convert.options.id"], ["ISO 32000-2 14.4"], note="DocumentId null: the file's identifier stays"))
    b = plain()
    add(mk("options/language/fills-a-missing-lang", b.finish(), {"language": "de-DE"},
           {"outputs": [good(grep={"present": [r"/Lang\s*\(de-DE\)"]})]}, ["convert.options.language"], ["ISO 32000-2 14.9.2.2 (/Lang)"]))
    b = plain()
    b.cat["Lang"] = "(fr-FR)"
    add(mk("options/language/keeps-the-files-lang", b.finish(), {"language": "de-DE"},
           {"outputs": [good(grep={"present": [r"/Lang\s*\(fr-FR\)"], "absent": [r"de-DE"]})]}, ["convert.options.language"], ["ISO 32000-2 14.9.2.2"]))
    b = plain()
    add(mk("options/language/none-writes-none", b.finish(), {}, {"outputs": [good(grep={"absent": [r"/Lang\b"]})]}, ["convert.options.language"],
           ["ISO 19005-2:2011 6.7.4 (level B does not need a language)"]))

    # level U: a glyph name that names no character
    b = plain("altname", content="BT /F1 12 Tf 72 700 Td <01> Tj ET")
    add(mk("options/conformance/level-u-unnameable-code-maps-to-private-use", b.finish(), {"conformance": "U"},
           {"input_verapdf": {"flavour": "2u", "fails": ["6.2.11.7.2"]}, "outputs": [good(2, "U", grep={"present": [r"/ToUnicode", r"<E[0-9A-F]{3}>|<F[0-8][0-9A-F]{2}>"]})],
            "changes": has("FontsRepaired"), "warnings": {"match": ["private.use"]}},
           ["convert.options.conformance", "convert.changes", "convert.document"], ["ISO 19005-2:2011 6.2.11.7.2 (a private-use code point is allowed)", "Unicode 15 section 23.5 (private-use area U+E000..U+F8FF)"],
           note="the glyph is named kitaltone: no character can be derived, so the code gets a code point in the private use area and a warning says so"))
    b = plain("altname", content="BT /F1 12 Tf 72 700 Td <01> Tj ET")
    add(mk("options/conformance/level-b-needs-no-mapping", b.finish(), {"conformance": "B"}, {"outputs": [good(2, "B")]},
           ["convert.options.conformance"], ["ISO 19005-2:2011 6.2.11.7 (level U and A only)"]))
    # halftone dictionary
    def halftone_dict(b):
        g = b.p.add("<< /Type /ExtGState /HT << /Type /Halftone /HalftoneType 1 /HalftoneName (KitScreen) /Frequency 60 /Angle 45 /SpotFunction /Round >> >>")
        b.res["ExtGState"] = f"<< /G1 {g} 0 R >>"
        b.content = "/G1 gs " + b.content
    one("halftone-with-a-name", halftone_dict, [r"/HalftoneName"], ["ForbiddenEntriesRemoved"], "6.2.5")

    # JPEG 2000
    b = plain()
    b.pdfa_claim()
    jpx_image(b, [(1, 0, 0, 17)])
    add(mk("jpx/gray-image-converts", b.finish(), {}, {"outputs": [good(grep={"present": [r"/JPXDecode"]})]},
           ["convert.document"], ["ISO 19005-2:2011 6.2.8.3 (JPEG 2000)"], note="an image with one enumerated colour specification passes through unchanged"))
    b = plain()
    b.pdfa_claim()
    jpx_image(b, [(1, 0, 0, 19)], None)
    add(mk("jpx/ciejab-is-refused", b.finish(), {}, refused(["6.2.8.3"], ["6.2.8.3"]), ["convert.refuse"],
           ["ISO 19005-2:2011 6.2.8.3 (enumerated colour space CIEJab is not allowed)", "ISO/IEC 15444-1 Table I.10 (EnumCS 19)"]))
    b = plain()
    b.pdfa_claim()
    jpx_image(b, [(1, 0, 1, 17), (1, 0, 1, 16)])
    add(mk("jpx/two-approx-1-colour-boxes-are-refused", b.finish(), {},
           refused(["6.2.8.3"]) | {"input_verapdf": {"flavour": "2b", "compliant": True}}, ["convert.refuse"],
           ["ISO 19005-2:2011 6.2.8.3 (at most one colour specification box has APPROX 1)", "ISO/IEC 15444-1 I.5.3.3 (APPROX)"],
           note="the library is stricter than veraPDF here, as documented; the expectation follows the clause, and veraPDF's acceptance of the input is recorded"))

    # signatures
    from pathlib import Path
    signed = (Path(__file__).resolve().parent / "data" / "signed-base.pdf").read_bytes()
    add(mk("forbidden/signature-value-is-removed", signed, PKG,
           {"outputs": [good(grep={"absent": [r"/ByteRange", r"/adbe\.pkcs7"], "present": [r"/FT\s*/Sig"]})], "warnings": {"match": ["signature"]}},
           ["convert.document", "convert.changes"], ["ISO 32000-2 12.8 (a rewritten file cannot carry the signature)"],
           note="the field stays, empty, and a warning says so"))

    # -- refusals ------------------------------------------------------------------------------------------------------------------------
    def refuse(cid, b, clause, witness=None, refs=None, note="", flavour="2b", rows=()):
        add(mk(f"refuse/{cid}", b.finish() if hasattr(b, "finish") else b, {}, refused([clause], [witness or clause], flavour),
               ["convert.refuse", *rows], refs or [f"ISO 19005-2:2011 {clause}"], note=note))

    b = plain()
    b.pdfa_claim()
    D.unknown_operator(b)
    refuse("content/unknown-operator", b, "6.2.2")
    b = plain()
    b.pdfa_claim()
    D.deep_q(b)
    refuse("content/graphics-state-nesting-over-28", b, "6.1.13")
    b = plain()
    b.pdfa_claim()
    D.inline_lzw(b)
    refuse("content/inline-image-with-lzw", b, "6.1.10", note="an inline image cannot be recoded without a rewrite of the content stream")
    b = plain()
    b.pdfa_claim()
    b.content += " 2147483648 0 0 1 0 0 cm"
    refuse("content/integer-over-32-bits", b, "6.1.13")
    b = plain()
    b.pdfa_claim()
    b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"
    n = b.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode", b"\x78\x9c\x00garbage")
    b.res["XObject"] = f"<< /Im1 {n} 0 R >>"
    add(mk("refuse/streams/image-data-cannot-be-decoded", b.finish(), {}, {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "bytes_written": 0,
                                                                           "reports": {"0": {"violations": {"object_any": [n]}}}},
           ["convert.refuse"], ["ISO 19005-2:2011 6.1.7 (a stream the converter cannot read would have to be dropped)"], note="the refusal names the stream"))
    # every reason is listed
    b = plain("cid", content="BT /F1 12 Tf 72 700 Td <0000> Tj ET")
    b.pdfa_claim()
    D.unknown_operator(b)
    D.deep_q(b)
    add(mk("refuse/every-reason-is-listed", b.finish(), {}, refused(["6.2.11.8", "6.2.2", "6.1.13"], ["6.2.11.8", "6.2.2", "6.1.13"]),
           ["convert.refuse"], ["ISO 19005-2:2011 6.2.11.8, 6.2.2, 6.1.13"], note="a refusal lists every reason, with the clause of each"))
    add(mk("refuse/not-a-pdf-file", b"this is not a pdf file\n", {}, {"failures": [{"step": 0, "kind": "format"}], "outputs": [], "bytes_written": 0},
           ["convert.refuse"], ["ISO 32000-2 7.5.2 (file header)"], note="a file that cannot be opened at all is refused with a format error"))
    b = plain("helv")
    add(mk("refuse/nothing-replaces-an-existing-output-file", b.finish(), {"substitute_fonts": False, **PKG},
           refused(["6.2.11.4.1"], ["6.2.11.4.1"], existing_output_kept=True), ["convert.refuse", "convert.document"], ["ISO 19005-2:2011 6.2.11.4.1"],
           via="document_path", note="the output path holds a file; a refused conversion leaves it as it was"))
    b = plain("tt")
    add(mk("document/path-to-path", b.finish(), {}, {"outputs": [good()], "existing_output_kept": False}, ["convert.document"], [R], via="path",
           note="the path forms replace an existing output file once the conversion succeeds"))
    return C
