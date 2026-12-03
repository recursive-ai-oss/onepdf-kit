"""Cases of suite `pdfa`, part two: the clauses the library's documentation lists as not checked, the 6.1.13 limits, the saves of documents with
blend modes, filled forms and attachments, level A of part 3, damaged encryption and the calls that are refused outright (docs/suite-pdfa.md).

Every input is built here (pdfa_common, pdfa_defects, pdfa_fonts2). The expectation is what ISO 19005-2/-3 requires of the output, witnessed by
veraPDF on the saved bytes. Where the library documents that it does not check a clause, the case accepts either outcome the standard allows:
the save is refused with reasons and writes nothing, or the file it writes conforms. veraPDF must fail the input on the clause the case names.
"""

from __future__ import annotations

import re

from . import pdfa_fonts2 as F
from .pdfa_cases import HEX, SPEC, mk, opts, out, save
from .pdfa_cases2 import CHK
from .pdfa_common import B, jp2, xmp_packet
from .pdfcrypt import Crypt

NOT_CHECKED = "documented: the clause is not among those CheckPdfA verifies (docs/pdfa.md, 'Not checked')"


def claimed(font="tt", part=2, conf="B", **kw):
    b = B(font, **kw)
    b.pdfa_claim(part, conf)
    return b


def either(clause, flavour="2b", header="1.7"):
    """The library does not check this clause: the save may be refused with reasons, or the file it writes must satisfy veraPDF."""
    return {"either": True, "input_verapdf": {"flavour": flavour, "fails": [clause] if isinstance(clause, str) else clause},
            "output": {"verapdf": flavour, "header_version": header}}


def cases() -> list:
    C = []
    add = C.append

    # -- 6.1.13: the limits the check lists (strings, names, reals, 32-bit integers, page boxes) ------------------------------------------
    def limit(cid, fn, why, refs):
        b = claimed()
        fn(b)
        add(mk(f"check/limits/{cid}", b.finish(), [CHK(), save()],
               {"input_verapdf": {"flavour": "2b", "fails": ["6.1.13"]},
                "reports": {"0": {"violations": {"clauses": ["6.1.13"]}}, "1": {"violations": {"clauses": ["6.1.13"]}}},
                "failures": [{"step": 1, "kind": "pdfa"}], "outputs": []},
               ["pdfa.check", "pdfa.save"], refs, note=why))

    L = "ISO 19005-2:2011 6.1.13 (implementation limits)"
    limit("string-over-32767-bytes", lambda b: b.cat.__setitem__("KitString", "(" + "a" * 32768 + ")"), "a string of 32768 bytes in the catalog", [L])
    limit("name-over-127-bytes", lambda b: b.cat.__setitem__("KitName", "/" + "a" * 128), "a name of 128 bytes", [L])
    limit("real-out-of-range", lambda b: b.cat.__setitem__("KitReal", "[" + "9" * 40 + ".5]"), "a real number far beyond 3.403e38", [L])
    limit("integer-below-minus-2147483648", lambda b: b.cat.__setitem__("KitInt", "-2147483649"), "a 32-bit signed integer's lower limit crossed", [L])
    limit("media-box-smaller-than-3-units", lambda b: b.page.__setitem__("MediaBox", "[0 0 2 2]"), "ISO 19005-2 6.1.13: a page boundary is at least 3 by 3 units", [L])
    limit("media-box-larger-than-14400-units", lambda b: b.page.__setitem__("MediaBox", "[0 0 14401 100]"), "a page boundary is at most 14400 units", [L])
    limit("crop-box-smaller-than-3-units", lambda b: b.page.__setitem__("CropBox", "[0 0 2 2]"), "the same limit applies to every page boundary", [L])
    for what, cid, fn, why in (("a string of exactly 32767 bytes", "string-of-32767-bytes", lambda b: b.cat.__setitem__("KitString", "(" + "a" * 32767 + ")"), "the limit itself"),
                               ("a name of exactly 127 bytes", "name-of-127-bytes", lambda b: b.cat.__setitem__("KitName", "/" + "a" * 127), "the limit itself"),
                               ("a 14400-unit page", "media-box-of-14400-units", lambda b: b.page.__setitem__("MediaBox", "[0 0 14400 3]"), "the limit itself")):
        b = claimed()
        fn(b)
        add(mk(f"check/limits/{cid}-is-allowed", b.finish(), [CHK(), save()],
               {"input_verapdf": {"flavour": "2b", "compliant": True}, "reports": {"0": {"violations": {"empty": True}}}, "outputs": [out(2, "B")]},
               ["pdfa.check", "pdfa.save"], [L], note=f"{what}: {why}, so nothing is reported and the save writes the file"))

    # -- clauses the library does not check: either outcome the standard allows -----------------------------------------------------------
    def nc(cid, b, clause, rows=("pdfa.save",), refs=(), note="", flavour="2b", provider=None):
        add(mk(f"save/unchecked/{cid}", b.finish() if hasattr(b, "finish") else b, [save()], either(clause, flavour),
               list(rows), list(refs), note=(note + "; " if note else "") + NOT_CHECKED, provider=provider))

    b = claimed()
    b.cat["KitHex"] = "<41G2>"
    nc("6-1-6-hexadecimal-string-with-a-bad-digit", b, "6.1.6", refs=["ISO 19005-2:2011 6.1.6 (hexadecimal strings: even number of digits, 0-9 A-F)"])
    b = claimed()
    b.cat["KitHex"] = "<414>"
    nc("6-1-6-hexadecimal-string-with-an-odd-number-of-digits", b, "6.1.6", refs=["ISO 19005-2:2011 6.1.6"])
    b = claimed()
    F.patch(b, r"/BaseFont /KitText", "/BaseFont /Kit#FFText")
    nc("6-1-8-name-that-is-not-utf-8", b, "6.1.8", refs=["ISO 19005-2:2011 6.1.8 (names are UTF-8)"], note="a font name made of the byte FF")

    def sigdoc(ref="", field=True):
        b = claimed()
        sig = b.add("<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached /ByteRange [0 0 0 0] /Contents <" + "00" * 64 + "> /M (D:20240102030405Z)" + ref + " >>")
        b.cat["Perms"] = f"<< /DocMDP {sig} 0 R >>"
        if field:
            w = b.annot(f"<< /Type /Annot /Subtype /Widget /FT /Sig /T (Sig1) /Rect [0 0 0 0] /F 132 /V {sig} 0 R >>")
            b.cat["AcroForm"] = f"<< /Fields [{w} 0 R] /SigFlags 3 >>"
        return b

    REF = "/Reference [<< /Type /SigRef /TransformMethod /DocMDP /TransformParams << /Type /TransformParams /P 2 /V /1.2 >> {} >>]"
    nc("6-1-12-signature-reference-with-a-digest-value", sigdoc(REF.format("/DigestValue <00112233445566778899aabbccddeeff>")), ["6.1.12"],
       refs=["ISO 19005-2:2011 6.1.12 (a signature reference has no DigestLocation, DigestMethod or DigestValue)"])
    nc("6-1-12-signature-reference-with-a-digest-method", sigdoc(REF.format("/DigestMethod /MD5")), ["6.1.12"], refs=["ISO 19005-2:2011 6.1.12"])
    nc("6-1-12-signature-reference-with-a-digest-location", sigdoc(REF.format("/DigestLocation [0 16]")), ["6.1.12"], refs=["ISO 19005-2:2011 6.1.12"])
    nc("6-4-3-signature-that-no-longer-covers-the-file", sigdoc(""), "6.4.3",
       refs=["ISO 19005-2:2011 6.4.3 (a signature is a valid PAdES or PKCS#7 signature of the file)", "ISO 32000-2 12.8.1 (ByteRange)"],
       note="a signature dictionary with an empty byte range and a zeroed value: a rewritten file cannot carry a signature it did not make")

    b = claimed()
    fs = b.p.add("<< /FunctionType 2 /Domain [0 1] /N 1 /C0 [1] /C1 [0] >>")
    fs3 = b.p.add("<< /FunctionType 2 /Domain [0 1] /N 1 /C0 [1 1 1] /C1 [0 0 0] >>")
    b.res["ColorSpace"] = f"<< /CS1 [/Separation /KitSpot /DeviceGray {fs} 0 R] /CS2 [/Separation /KitSpot /DeviceRGB {fs3} 0 R] >>"
    b.content += " /CS1 cs 1 scn 72 600 50 20 re f /CS2 cs 1 scn 72 640 50 20 re f"
    nc("6-2-4-4-separation-of-one-name-with-two-alternates", b, "6.2.4.4", refs=["ISO 19005-2:2011 6.2.4.4 (Separation colorants of one name share their alternate)"])

    def devn(n, colorants):
        b = claimed()
        names = " ".join(f"/C{i}" for i in range(n))
        fs = b.stream("/FunctionType 4 /Domain [" + " ".join(["0 1"] * n) + "] /Range [0 1 0 1 0 1]", "{" + " pop" * n + " 0 0 0 }")
        attrs = ""
        if colorants:
            attrs = " << /Colorants << " + " ".join(
                f"/C{i} [/Separation /C{i} /DeviceRGB << /FunctionType 2 /Domain [0 1] /N 1 /C0 [1 1 1] /C1 [0 0 0] >>]" for i in range(n)) + " >> >>"
        b.res["ColorSpace"] = f"<< /CS1 [/DeviceN [{names}] /DeviceRGB {fs} 0 R{attrs}] >>"
        b.content += " /CS1 cs " + " ".join(["1"] * n) + " scn 72 600 50 20 re f"
        return b

    nc("6-2-4-4-devicen-spot-colorants-without-a-colorants-entry", devn(4, False), "6.2.4.4", refs=["ISO 19005-2:2011 6.2.4.4 (DeviceN colorants are described in /Colorants)"])
    nc("6-1-13-devicen-with-more-than-32-colorants", devn(33, True), "6.1.13", refs=[L], note="33 colorants described in /Colorants: 6.1.13 allows 32")

    def jpx(data, cs="/DeviceGray"):
        b = claimed()
        n = b.p.stream("/Type /XObject /Subtype /Image /Width 4 /Height 4 /BitsPerComponent 8 " + (f"/ColorSpace {cs} " if cs else "") + "/Filter /JPXDecode", data)
        b.res["XObject"] = f"<< /Im1 {n} 0 R >>"
        b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"
        return b

    nc("6-2-8-3-jpeg-2000-in-the-ciejab-colour-space", jpx(jp2([(1, 0, 0, 19)], comps=3), None), "6.2.8.3",
       refs=["ISO 19005-2:2011 6.2.8.3 (enumerated colour spaces)", "ISO/IEC 15444-1 Table I.10 (EnumCS 19)"])
    d = bytearray(jp2([(1, 0, 0, 17)]))
    d[d.index(b"ihdr") + 14] = 255
    nc("6-2-8-3-jpeg-2000-header-with-varying-depths-and-no-bpcc-box", jpx(bytes(d)), "6.2.8.3",
       refs=["ISO 19005-2:2011 6.2.8.3", "ISO/IEC 15444-1 I.5.3.1 (BPC 255)"])
    d = bytearray(jp2([(1, 0, 0, 17)]))
    d[d.index(b"jp2h"):d.index(b"jp2h") + 4] = b"xxxx"
    nc("6-2-8-3-jpeg-2000-without-a-header-box", jpx(bytes(d)), "6.2.8.3", refs=["ISO 19005-2:2011 6.2.8.3", "ISO/IEC 15444-1 I.5.3 (the JP2 Header box)"])

    # fonts: glyph presence, widths, CIDSet and CharSet, TrueType cmap
    nc("6-2-11-4-1-glyph-the-embedded-program-lacks", claimed("tt", text="Hello @ there"), ["6.2.11.4.1"],
       refs=["ISO 19005-2:2011 6.2.11.4.1 (every glyph shown is in the embedded program)"], note="the text shows '@', which the program has no glyph for")
    b = claimed("cid")
    F.patch(b, r"/BaseFont /KitText", "/BaseFont /ABCDEF+KitText", count=5)
    F.patch(b, r"/FontName /KitText", "/FontName /ABCDEF+KitText")
    cs = b.stream("", bytes([0x00]))
    F.patch(b, r"/FontFile2", f"/CIDSet {cs} 0 R /FontFile2")
    nc("6-2-11-4-2-cidset-that-misses-glyphs", b, "6.2.11.4.2", refs=["ISO 19005-2:2011 6.2.11.4.2 (a subset's CIDSet identifies every glyph of the program)"])
    nc("6-2-11-4-2-charset-that-misses-glyphs", F.cff_doc(basefont="ABCDEF+KitCff", charset="/H"), "6.2.11.4.2",
       refs=["ISO 19005-2:2011 6.2.11.4.2 (a subset's CharSet lists the glyphs of the program)"])
    nc("6-2-11-5-truetype-widths-13-units-off", claimed("tt", width_delta=13), "6.2.11.5", refs=["ISO 19005-2:2011 6.2.11.5 (widths agree with the font program)"])
    nc("6-2-11-5-cff-widths-13-units-off", F.cff_doc(13), "6.2.11.5", refs=["ISO 19005-2:2011 6.2.11.5"])
    nc("6-2-11-5-type3-widths-30-units-off", F.type3_doc(30), "6.2.11.5", refs=["ISO 19005-2:2011 6.2.11.5", "ISO 32000-1 9.6.5 (d0)"])
    b = claimed("cid")
    for n, body in list(b.p.objs.items()):
        m = re.search(rb"/W \[(.*?)\] >>", body)
        if m and b"CIDFontType2" in body:
            s = re.sub(rb"\[(\d+)\]", lambda mm: b"[" + str(int(mm.group(1)) + 13).encode() + b"]", m.group(1))
            b.p.objs[n] = body.replace(m.group(1), s)
    nc("6-2-11-5-cid-widths-13-units-off", b, "6.2.11.5", refs=["ISO 19005-2:2011 6.2.11.5", "ISO 32000-1 9.7.4.3 (/W)"])
    nc("6-2-11-6-symbolic-truetype-with-two-cmap-subtables", F.tt_simple_doc([(3, 1), (1, 0)], True, False), "6.2.11.6",
       refs=["ISO 19005-2:2011 6.2.11.6 (a symbolic TrueType program has one cmap subtable or a (3,0) one)"])
    nc("6-2-11-6-nonsymbolic-truetype-with-only-a-3-0-cmap", F.tt_simple_doc([(3, 0)], False, True), "6.2.11.6",
       refs=["ISO 19005-2:2011 6.2.11.6 (a non-symbolic TrueType program has a (3,1) or (1,0) cmap subtable)"])
    nc("6-2-11-3-3-cmap-with-different-wmodes", F.embedded_cmap_doc(1, 0), "6.2.11.3.3", refs=["ISO 19005-2:2011 6.2.11.3.3"])
    nc("6-1-13-cmap-with-character-ids-over-65535", F.embedded_cmap_doc(0, 0, offset=70000), "6.1.13", refs=[L])

    # XMP: extension schemas and property types
    for cid, extra, why in (("property-in-a-namespace-with-no-extension-schema", '<kit:Level xmlns:kit="http://example.com/kit/1.0/">3</kit:Level>',
                             "a custom property whose schema the packet does not declare"),
                            ("date-property-that-is-not-a-date", '<xmp:CreateDate xmlns:xmp="http://ns.adobe.com/xap/1.0/">notadate</xmp:CreateDate>',
                             "a Date property holding text")):
        b = B("tt")
        b.metadata(xmp_packet(2, "B", title="Quarterly report", extra=extra))
        b.intent()
        nc(f"6-6-2-3-xmp-{cid}", b, "6.6.2.3.1", refs=["ISO 19005-2:2011 6.6.2.3 (XMP property types and extension schemas)"],
           note=f"the packet already claims PDF/A-2b: {why}")

    # optional content
    def oc(b, d, cfgs=""):
        g1, g2 = b.add("<< /Type /OCG /Name (A) >>"), b.add("<< /Type /OCG /Name (B) >>")
        sub = {"g1": f"{g1} 0 R", "g2": f"{g2} 0 R"}
        b.cat["OCProperties"] = f"<< /OCGs [{g1} 0 R {g2} 0 R] /D << {d.format(**sub)} >> {cfgs.format(**sub)} >>"
        return b

    nc("6-9-order-that-misses-a-group", oc(claimed(), "/Name (Default) /Order [{g1}]"), "6.9", refs=["ISO 19005-2:2011 6.9 (every optional content group is in /Order)"])
    nc("6-9-configurations-with-the-same-name", oc(claimed(), "/Name (Default) /Order [{g1} {g2}]", "/Configs [<< /Name (Default) /Order [{g1} {g2}] >>]"), "6.9",
       refs=["ISO 19005-2:2011 6.9 (configuration names are unique)"])

    # -- saves of documents with features the earlier cases left out ------------------------------------------------------------------
    b = claimed()
    g = b.p.add("<< /Type /ExtGState /BM /Multiply /ca 0.5 >>")
    b.res["ExtGState"] = f"<< /G1 {g} 0 R >>"
    b.page["Group"] = "<< /S /Transparency /CS /DeviceRGB /I true >>"
    b.content = "/G1 gs 1 0 0 rg 72 600 50 20 re f " + b.content
    add(mk("save/features/blend-mode-with-a-transparency-group", b.finish(), [save()],
           {"input_verapdf": {"flavour": "2b", "compliant": True}, "outputs": [out(2, "B", grep={"present": [r"/BM\s*/Multiply", r"/S\s*/Transparency"]})]},
           ["pdfa.save"], ["ISO 19005-2:2011 6.2.10 (blend modes from the list, a page group colour space with transparency)", "ISO 32000-1 11.3.5"],
           note="a standard blend mode and a page group are kept as they are"))
    b = claimed()
    a = b.p.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 100 20] /Resources << /Font << /F1 {b.tt_font()} 0 R >> >>", "BT /F1 10 Tf 2 5 Td (kit) Tj ET")
    w = b.annot(f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (Name) /V (kit) /Rect [72 600 172 620] /F 4 /AP << /N {a} 0 R >> >>")
    b.cat["AcroForm"] = f"<< /Fields [{w} 0 R] >>"
    add(mk("save/features/filled-form-field", b.finish(), [save()],
           {"input_verapdf": {"flavour": "2b", "compliant": True},
            "outputs": [out(2, "B", grep={"present": [r"/FT\s*/Tx", r"/V\s*\(kit\)", r"/T\s*\(Name\)"]})]},
           ["pdfa.save"], ["ISO 19005-2:2011 6.4 (interactive forms)", "ISO 32000-2 12.7 (forms)"], note="a filled text field keeps its value and appearance"))

    def attachment(part):
        b = claimed(part=part)
        f = b.p.stream("/Type /EmbeddedFile /Subtype /text#2Fplain /Params << /ModDate (D:20240102030405Z) >>", "kit")
        fs = b.add(f"<< /Type /Filespec /F (a.txt) /UF (a.txt) /AFRelationship /Data /EF << /F {f} 0 R /UF {f} 0 R >> >>")
        b.cat["Names"] = f"<< /EmbeddedFiles << /Names [(a.txt) {fs} 0 R] >> >>"
        b.cat["AF"] = f"[{fs} 0 R]"
        return b

    add(mk("save/features/part-3-attachment-is-kept", attachment(3).finish(), [save(3, "B")],
           {"input_verapdf": {"flavour": "3b", "compliant": True},
            "outputs": [out(3, "B", grep={"present": [r"/Type\s*/EmbeddedFile", r"/AFRelationship\s*/Data", r"/AF\s*\["]})]},
           ["pdfa.save", "pdfa.options.part"], [SPEC["3"] + " 6.8 (associated files)"],
           note="a complete attachment of a part 3 file stays, with its relationship and listing"))
    add(mk("save/features/part-2-refuses-an-attachment", attachment(2).finish(), [save(2, "B")],
           {"failures": [{"step": 0, "kind": "pdfa"}], "outputs": [], "input_verapdf": {"flavour": "2b", "fails": ["6.8"]},
            "reports": {"0": {"violations": {"clauses": ["6.8"], "named_object": True}}}},
           ["pdfa.save", "pdfa.options.part"], ["ISO 19005-2:2011 6.8 (embedded files only if they are PDF/A themselves)"],
           note="documented: OnePDF does not write or verify attachments in part 2"))
    b = claimed(part=3, conf="A")
    b.tag()
    add(mk("save/level-a/part-3", b.finish(), [save(3, "A")],
           {"input_verapdf": {"flavour": "3a", "compliant": True}, "outputs": [out(3, "A", verapdf=["3a"], xmp={"part": "3", "conformance": "A"})]},
           ["pdfa.level-a", "pdfa.save", "pdfa.options.part"], [SPEC["3"] + " level A (logical structure)"],
           note="a tagged file with a language: the save keeps the tree and claims 3a"))

    # -- calls that are refused outright ---------------------------------------------------------------------------------------------
    b = claimed()
    add(mk("save/errors/not-editable-document", b.finish(), [save()],
           {"failures": [{"step": 0, "kind": "state"}], "outputs": []},
           ["pdfa.save"], ["PdfSaveOptions.PdfA: the document must be editable (published documentation)"], open_={"editing": False},
           note="a document opened read-only cannot be saved as PDF/A: an invalid-operation error, nothing written"))
    add(mk("prepare/errors/not-editable-document", b.finish(), [{"do": "prepare", "options": opts()}],
           {"failures": [{"step": 0, "kind": "state"}], "outputs": []},
           ["pdfa.prepare"], ["PdfDocument.PreparePdfA: InvalidOperationException when the document is not editable (published documentation)"], open_={"editing": False}))
    add(mk("save/errors/incremental-save-with-a-profile", b.finish(), [save(incremental=True)],
           {"failures": [{"step": 0, "kind": "*"}], "outputs": []},
           ["pdfa.save"], ["PdfSaveOptions.PdfA: not supported with SaveIncremental, which would append to a file that may not conform (published documentation)"],
           note="the documentation names no exception type, so any refusal that writes nothing is accepted"))

    # -- damaged encryption never turns into a silent loss -------------------------------------------------------------------------------
    def encrypted_page(cut_stream=None, cut_title=None, flip=False):
        b = B("none", content="0.5 g 72 700 100 20 re f")
        b.encrypt(Crypt(4, user=b"", owner=b"owner", file_id=bytes.fromhex(HEX)))
        if cut_stream is not None or flip:
            def damaged(data):
                n = b.p.reserve()
                enc = bytearray(b.crypt.encrypt(n, 0, data))
                if flip:
                    # CBC: changing byte 15 of the first ciphertext block flips the same byte of the next plaintext block, here the last one,
                    # whose last byte is the padding length; xor 0x40 turns any length 1-16 into a value above 16 (ISO 32000-2 7.6.3 / RFC 5652 6.3)
                    enc[16 + 15] ^= 0x40
                enc = bytes(enc[:cut_stream]) if cut_stream is not None else bytes(enc)
                return b.p.set(n, f"<< /Length {len(enc)} >>\nstream\n".encode("latin-1") + enc + b"\nendstream")
            b._encrypted_stream = damaged
        pdf = b.finish()
        if cut_title is not None:
            pdf = re.sub(rb"(/Title <)([0-9a-f]+)(>)", lambda m: m.group(1) + m.group(2)[:cut_title * 2] + m.group(3), pdf, count=1)
        return pdf

    # the encrypted content stream is 16 bytes of IV, then blocks
    ok = encrypted_page()
    add(mk("nodrop/encrypted/undamaged-file-saves-with-encryption-removed", ok, [CHK(), save(encryption="remove")],
           {"reports": {"0": {"violations": {"clauses": ["6.1.3"]}}}, "outputs": [out(2, "B", grep={"absent": [r"/Encrypt"]})]},
           ["pdfa.nodrop", "pdfa.save"], ["ISO 19005-2:2011 6.1.3 (no Encrypt)"],
           note="the control: the same document with intact ciphertext is saved"))
    for cid, kw, why in (("partial-last-block", {"cut_stream": -3}, "the content stream's ciphertext ends inside a block"),
                         ("invalid-padding", {"flip": True}, "the last block of the content stream decrypts to a padding length above 16"),
                         ("missing-initialisation-vector", {"cut_stream": 7}, "the content stream is shorter than the 16-byte initialisation vector")):
        add(mk(f"nodrop/encrypted/stream-with-a-{cid}", encrypted_page(**kw), [CHK(), save(encryption="remove")],
               {"reports": {"0": {"violations": {"named_object": True}}}, "failures": [{"step": 1, "kind": "pdfa"}], "outputs": []},
               ["pdfa.nodrop", "pdfa.check", "pdfa.save"], ["ISO 32000-2 7.6.3 (AES: IV and PKCS#7 padding)", "ISO 19005-2:2011 6.1.7 and 6.2 (nothing is silently dropped)"],
               note=f"{why}: the check and the save name the object and the save writes nothing"))
    add(mk("nodrop/encrypted/string-with-a-partial-last-block", encrypted_page(cut_title=21), [CHK(), save(encryption="remove")],
           {"reports": {"0": {"violations": {"named_object": True}}}, "failures": [{"step": 1, "kind": "pdfa"}], "outputs": []},
           ["pdfa.nodrop", "pdfa.check", "pdfa.save"], ["ISO 32000-2 7.6.3", "ISO 19005-2:2011 6.1.7"],
           note="the Info title's ciphertext is cut to 21 bytes (an IV and a partial block): a string the save would write from half its text"))
    return C
