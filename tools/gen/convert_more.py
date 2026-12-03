"""Cases of suite `convert`, part two: the repairs and refusals the conversion documentation lists that the first set leaves out
(docs/suite-convert.md). Inputs are built by pdfa_common, pdfa_defects and pdfa_fonts2; a converted file is judged by veraPDF for the
flavour it claims and by what the case says must be gone or present; a refused file by the clause it lists, by veraPDF on the input
(it must fail the clause the case names) and by nothing having been written.
"""

from __future__ import annotations

from . import pdfa_fonts2 as F
from .convert_cases import good, has, mk, refused
from .pdfa_common import B, icc_rgb, jp2, xmp_packet
from .pdfa_cases import HEX
from .pdfcrypt import Crypt

PKG = {"provider": "package"}


def either(extra=None, flavour="2b", part=2, conf="B"):
    """A conversion that may succeed (veraPDF must accept the result) or be refused with reasons and nothing written."""
    e = {"either": True, "output": {"verapdf": flavour, "header_version": "1.7"}}
    e.update(extra or {})
    return e


def plain(font="tt", **kw):
    b = B(font, **kw)
    b.pdfa_claim()
    return b


def cases() -> list:
    C = []
    add = C.append

    # -- form fields leave with their annotations --------------------------------------------------------------------
    def widget(b, flags, extra=""):
        a = b.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 50 20]", "0.5 g 0 0 50 20 re f")
        w = b.annot(f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (KitField) /V (kit) /Rect [72 600 122 620] /F {flags} /AP << /N {a} 0 R >> {extra}>>")
        b.cat["AcroForm"] = f"<< /Fields [{w} 0 R] >>"

    b = plain()
    widget(b, 6)
    add(mk("forbidden/hidden-widget-leaves-with-its-form-field", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.3.2"]},
            "outputs": [good(grep={"absent": [r"KitField", r"/FT\s*/Tx", r"/Subtype\s*/Widget"]})], "changes": has("AnnotationsRemoved")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.3.2 (Hidden must be clear)", "ISO 32000-2 12.7.4 (a field's widget is its annotation)"],
           note="the only widget of the only field is hidden: it is removed and the field must not stay behind in /AcroForm /Fields"))
    b = plain()
    widget(b, 4, "/AA << /K << /S /JavaScript /JS (app.alert\\(1\\)) >> >> /A << /S /JavaScript /JS (app.alert\\(2\\)) >> ")
    add(mk("forbidden/widget-keeps-its-appearance-and-loses-its-actions", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.4.1"]},
            "outputs": [good(grep={"present": [r"/FT\s*/Tx", r"KitField", r"/Subtype\s*/Widget", r"/AP"], "absent": [r"/JavaScript", r"/AA\b", r"/JS\b"]})],
            "changes": has("ActionsRemoved")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.4.1 (widgets have no AA)", "ISO 19005-2:2011 6.5.1"],
           note="documented: a widget keeps its appearance when its actions go"))

    # -- remote go-to actions ----------------------------------------------------------------------------------------
    b = plain()
    f = b.stream("/Type /EmbeddedFile", "kit")
    b.annot(f"<< /Type /Annot /Subtype /Link /Rect [72 600 122 620] /F 4 /Border [0 0 0] /A << /S /GoToR /F << /Type /Filespec /F (other.pdf) /UF (other.pdf) "
            f"/EF << /F {f} 0 R >> >> /D [0 /Fit] >> >>")
    add(mk("forbidden/remote-goto-keeps-its-target-as-a-file-name", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.8"]},
            "outputs": [good(grep={"present": [r"/S\s*/GoToR", r"/F\s*\(other\.pdf\)"], "absent": [r"/EF\b", r"/EmbeddedFile"]})]},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.8 (a file specification dictionary in a remote action carries no embedded file)",
                                                      "ISO 32000-2 12.6.4.3 (remote go-to action: F is a file specification, a string is one)"],
           note="documented: remote go-to actions keep their target as a plain file name; the embedded file behind the dictionary goes"))

    # -- optional content ------------------------------------------------------------------------------------------------
    def oc(b, d, cfgs=""):
        g1, g2 = b.add("<< /Type /OCG /Name (A) >>"), b.add("<< /Type /OCG /Name (B) >>")
        sub = {"g1": f"{g1} 0 R", "g2": f"{g2} 0 R"}
        b.cat["OCProperties"] = f"<< /OCGs [{g1} 0 R {g2} 0 R] /D << {d.format(**sub)} >> {cfgs.format(**sub)} >>"

    b = plain()
    oc(b, "/Name (Default) /Order [{g1}]")
    add(mk("forbidden/optional-content-order-is-completed", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.9"]}, "outputs": [good()]},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.9 (every optional content group is in /Order of the default configuration)"],
           note="the group B is missing from /Order"))
    b = plain()
    oc(b, "/Name (Default) /Order [{g1} {g2}]", "/Configs [<< /Name (Default) /Order [{g1} {g2}] >>]")
    add(mk("forbidden/optional-content-duplicate-configuration-names", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.9"]}, "outputs": [good()]},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.9 (configuration names are unique)"],
           note="the default configuration and one of /Configs are both called Default"))
    b = plain()
    oc(b, "/Order [{g1} {g2}]")
    add(mk("forbidden/optional-content-configuration-without-a-name", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.9"]}, "outputs": [good()]},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.9 (every configuration has a Name)"]))

    # -- graphics state entries and OPI ------------------------------------------------------------------------------------
    def gs(entry):
        def fn(b):
            g = b.p.add(f"<< /Type /ExtGState {entry} >>")
            b.res["ExtGState"] = f"<< /G1 {g} 0 R >>"
            b.content = "/G1 gs " + b.content
        return fn

    def one(cid, fn, absent, clause, note="", **kw):
        b = plain()
        fn(b)
        add(mk(f"forbidden/{cid}", b.finish(), {}, {"input_verapdf": {"flavour": "2b", "fails": [clause]},
                                                    "outputs": [good(grep={"absent": list(absent)})]},
               ["convert.document", "convert.changes"], [f"ISO 19005-2:2011 {clause}"], note=note))

    one("transfer-function-2-with-a-name", gs("/TR2 /KitTransfer"), [r"/TR2\s*/KitTransfer"], "6.2.5", note="/TR2 may only be Default")
    one("transfer-function-2-with-a-function", gs("/TR2 << /FunctionType 2 /Domain [0 1] /N 1 >>"), [r"/TR2\s*<<"], "6.2.5")
    one("rendering-intent-in-a-graphics-state", gs("/RI /KitIntent"), [r"/RI\s*/KitIntent"], "6.2.6", note="not one of the four intents of ISO 32000-1 8.6.5.8")

    def opi_image(b):
        n = b.p.stream("/Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /OPI << /Version 1.3 >>", bytes([128]))
        b.res["XObject"] = f"<< /Im1 {n} 0 R >>"
        b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"

    def opi_form(b):
        n = b.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 10 10] /OPI << /Version 1.3 >>", "0 g 0 0 5 5 re f")
        b.res["XObject"] = f"<< /Fm1 {n} 0 R >>"
        b.content += " /Fm1 Do"

    one("opi-on-an-image", opi_image, [r"/OPI"], "6.2.8", note="ISO 19005-2 6.2.8: an image has no OPI")
    one("opi-on-a-form", opi_form, [r"/OPI"], "6.2.9", note="ISO 19005-2 6.2.9: a form has no OPI")

    # -- widths: CFF, Type 3 and /W, up to 12 units -------------------------------------------------------------------------
    for delta in (5, 13, 30):
        b = F.cff_doc(delta)
        add(mk(f"fonts/widths/cff-differ-by-{delta}-are-matched-to-the-file", b.finish(), {},
               {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.5"]}, "outputs": [good(grep={"present": [r"/Widths\s*\[\s*" + str(600 + delta) + r"\s"]})]},
               ["convert.document"], ["ISO 19005-2:2011 6.2.11.5 (widths agree with the font program)"],
               note=f"a bare CFF program draws every glyph 600 wide; /Widths says {600 + delta}. Documented: the program's widths are matched to the file, so text does not move and the 12-unit cap of /Widths repairs does not apply"))
    for delta, ok in ((8, True), (12, True), (13, False)):
        b = F.type3_doc(delta)
        if ok:
            add(mk(f"fonts/widths/type3-differ-by-{delta}-are-corrected", b.finish(), {},
                   {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.5"]}, "outputs": [good()], "changes": has("FontsRepaired")},
                   ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.5 (Type 3 /Widths agree with the glyph procedures)", "ISO 32000-1 9.6.5 (d0 and d1 give the advance)"],
                   note=f"the glyph procedure declares 500; /Widths says {500 + delta}"))
        else:
            add(mk(f"fonts/widths/type3-differ-by-{delta}-are-refused", b.finish(), {}, refused(["6.2.11.5"], ["6.2.11.5"]),
                   ["convert.refuse", "convert.document"], ["ISO 19005-2:2011 6.2.11.5"], note="documented: Type 3 widths more than 12 units from the glyph procedures"))
    b = F.type3_doc(30, d1=True)
    add(mk("fonts/widths/type3-with-d1-differ-by-30-are-refused", b.finish(), {}, refused(["6.2.11.5"], ["6.2.11.5"]),
           ["convert.refuse"], ["ISO 19005-2:2011 6.2.11.5", "ISO 32000-1 9.6.5 (d1)"], note="the same rule when the procedure starts with d1"))

    def w_shift(b, delta):
        import re
        for n, body in list(b.p.objs.items()):
            m = re.search(rb"/W \[(.*?)\] >>", body)
            if m and b"CIDFontType2" in body:
                s = re.sub(rb"\[(\d+)\]", lambda mm: b"[" + str(int(mm.group(1)) + delta).encode() + b"]", m.group(1))
                b.p.objs[n] = body.replace(m.group(1), s)
        return b

    for delta, ok in ((7, True), (12, True), (13, False)):
        b = w_shift(plain("cid"), delta)
        if ok:
            add(mk(f"fonts/widths/cid-w-differ-by-{delta}-are-corrected", b.finish(), {},
                   {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.5"]}, "outputs": [good()], "changes": has("FontsRepaired")},
                   ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.5", "ISO 32000-1 9.7.4.3 (/W)"],
                   note=f"every /W entry is {delta} units off the font program: corrected in /W"))
        else:
            add(mk(f"fonts/widths/cid-w-differ-by-{delta}-are-refused", b.finish(), {}, refused(["6.2.11.5"], ["6.2.11.5"]),
                   ["convert.refuse"], ["ISO 19005-2:2011 6.2.11.5"]))

    # -- subset bookkeeping: CIDSet, CharSet, CIDToGIDMap, FontFile3 subtype, names, TrueType flags -------------------------------------
    def subset_tag(b):
        F.patch(b, r"/BaseFont /KitText", "/BaseFont /ABCDEF+KitText", count=5)
        F.patch(b, r"/FontName /KitText", "/FontName /ABCDEF+KitText")

    b = plain("cid")
    subset_tag(b)
    cs = b.stream("", bytes([0x00]))
    F.patch(b, r"/FontFile2", f"/CIDSet {cs} 0 R /FontFile2")
    add(mk("fonts/repairs/cidset-that-misses-glyphs", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.2"]}, "outputs": [good()], "changes": has("FontsRepaired")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.4.2 (a subset's CIDSet identifies every glyph of the program)"],
           note="a subset-tagged composite font whose /CIDSet bitmap is empty"))
    b = plain("cid")
    F.patch(b, r"/CIDToGIDMap /Identity ", "")
    add(mk("fonts/repairs/cidtogidmap-is-missing", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.3.2"]}, "outputs": [good(grep={"present": [r"/CIDToGIDMap\s*/Identity"]})], "changes": has("FontsRepaired")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.3.2 (an embedded CIDFontType2 has a CIDToGIDMap: a stream or Identity)"],
           note="documented: the default is written"))
    b = plain("cid")
    F.patch(b, r"/CIDToGIDMap /Identity", "/CIDToGIDMap /KitMap")
    add(mk("fonts/repairs/cidtogidmap-is-a-wrong-name", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.3.2"]}, "outputs": [good(grep={"present": [r"/CIDToGIDMap\s*/Identity"], "absent": [r"KitMap"]})],
            "changes": has("FontsRepaired")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.3.2"]))
    for cid_, charset, why in (("short", "/H", "lists one glyph of eleven"), ("extra", "/H/e/l/o/space/a/r/c/h/i/v/Z", "names a glyph the program lacks")):
        b = F.cff_doc(basefont="ABCDEF+KitCff", charset=charset)
        add(mk(f"fonts/repairs/charset-that-{cid_}", b.finish(), {},
               {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.2"]}, "outputs": [good()], "changes": has("FontsRepaired")},
               ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.4.2 (a subset's CharSet lists exactly the glyphs of the program)"],
               note=f"a subset-tagged CFF font whose /CharSet {why}"))
    for sub, label in (("OpenType", "opentype"), (None, "missing"), ("CIDFontType0C", "cid-keyed")):
        b = F.cff_doc(subtype=sub)
        add(mk(f"fonts/repairs/fontfile3-subtype-{label}", b.finish(), {},
               {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.4.1"]}, "outputs": [good(grep={"present": [r"/Subtype\s*/Type1C"]})]}
               | ({"changes": has("FontsRepaired")} if sub != "CIDFontType0C" else {}),
               ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.4.1 (FontFile3 /Subtype is Type1C, CIDFontType0C or OpenType matching the program)"],
               note="a bare Type 1 CFF program whose stream says " + (sub or "nothing")))
    b = plain()
    F.patch(b, r"/BaseFont /KitText", "/BaseFont /Kit#FFText")
    add(mk("fonts/repairs/font-name-with-a-byte-that-is-not-utf-8", b.finish(), {},
           {"input_verapdf": {"flavour": "2b", "fails": ["6.1.8"]}, "outputs": [good(grep={"absent": [r"#FF"]})], "changes": has("FontsRepaired")},
           ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.1.8 (names are UTF-8)"], note="documented: non-ASCII font names are repaired"))
    for cid_, flags, enc, why in (("symbolic-flag-with-an-encoding", 4, True, "the Symbolic flag with /WinAnsiEncoding"),
                                  ("both-flags", 36, True, "Symbolic and Nonsymbolic together")):
        b = plain()
        F.patch(b, r"/Flags 32", f"/Flags {flags}")
        add(mk(f"fonts/repairs/truetype-{cid_}", b.finish(), {},
               {"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.6"]}, "outputs": [good()], "changes": has("FontsRepaired")},
               ["convert.document", "convert.changes"], ["ISO 19005-2:2011 6.2.11.6 (TrueType encodings and the Symbolic flag)", "ISO 32000-1 9.6.6.4"],
               note=f"{why}"))
    b = plain()
    F.patch(b, r"/Encoding /WinAnsiEncoding", "")
    add(mk("fonts/repairs/truetype-nonsymbolic-without-an-encoding", b.finish(), {},
           either({"input_verapdf": {"flavour": "2b", "fails": ["6.2.11.6"]}}),
           ["convert.document", "convert.refuse"], ["ISO 19005-2:2011 6.2.11.6 (a non-symbolic TrueType font names WinAnsi or MacRoman)", "ISO 32000-1 9.6.6.4"],
           note="with no /Encoding the codes' meaning is the viewer's choice, so a converter may add one or refuse; the output must conform or the file be refused with reasons"))

    # -- level U ---------------------------------------------------------------------------------------------------------------
    b = F.type3_doc(0, conf="B")
    add(mk("options/conformance/level-u-type3-with-glyph-names-from-the-glyph-list", b.finish(), {"conformance": "U"},
           {"input_verapdf": {"flavour": "2b", "compliant": True}, "outputs": [good(2, "U")]},
           ["convert.options.conformance", "convert.document"], ["ISO 19005-2:2011 6.2.11.7.2 (Type 3 names from the Adobe Glyph List need no ToUnicode)"]))
    b = F.type3_doc(0, glyph="kitglyph", conf="B")
    add(mk("options/conformance/level-u-type3-with-an-unnameable-glyph-maps-to-private-use", b.finish(), {"conformance": "U"},
           {"outputs": [good(2, "U", grep={"present": [r"/ToUnicode"]})], "warnings": {"match": ["private.use"]}, "changes": has("FontsRepaired")},
           ["convert.options.conformance", "convert.changes", "convert.document"],
           ["ISO 19005-2:2011 6.2.11.7.2", "Unicode 15 section 23.5 (private-use area)"],
           note="the glyph is named kitglyph: no character follows from the name, so a private-use code point is written and a warning says so"))
    for cmap, ordering in (("UniJIS-UCS2-H", "Japan1"), ("UniGB-UCS2-H", "GB1"), ("UniCNS-UCS2-H", "CNS1"), ("UniKS-UCS2-H", "Korea1")):
        b = F.cjk_doc(cmap, ordering, conf="B")
        add(mk(f"options/conformance/level-u-cjk-{ordering.lower()}-needs-no-mapping", b.finish(), {"conformance": "U"},
               {"input_verapdf": {"flavour": "2b", "compliant": True}, "outputs": [good(2, "U")]},
               ["convert.options.conformance", "convert.document"], ["ISO 19005-2:2011 6.2.11.7.2 (Adobe-GB1, CNS1, Japan1 and Korea1 CID fonts are exempt)"],
               note=f"a Type 0 font with {cmap} over the Adobe {ordering} collection"))
    b = F.cjk_doc("Identity-H", "Japan1", conf="B")
    add(mk("options/conformance/level-u-cjk-collection-with-identity-encoding-needs-no-mapping", b.finish(), {"conformance": "U"},
           {"input_verapdf": {"flavour": "2b", "compliant": True}, "outputs": [good(2, "U")]},
           ["convert.options.conformance", "convert.document"],
           ["ISO 19005-2:2011 6.2.11.7.2 (Adobe-Japan1 CID fonts are exempt, whatever the encoding)"],
           note="the CIDs are Adobe-Japan1 CIDs under Identity-H; veraPDF 1.28.2 accepts the file at level U without a ToUnicode"))

    # -- encrypted input ------------------------------------------------------------------------------------------------------------
    def encrypted(rev, user, owner):
        b = B("helv")
        b.encrypt(Crypt(rev, user=user, owner=owner, file_id=bytes.fromhex(HEX)))
        return b.finish()

    aes256 = encrypted(6, b"secret", b"owner")
    add(mk("options/password/aes-256-user-password", aes256, {"password": "secret", **PKG},
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved", "FontsEmbedded")},
           ["convert.options.password", "convert.document", "convert.changes"], ["ISO 32000-2 7.6.4.4 (revision 6, AES-256)", "ISO 19005-2:2011 6.1.3"]))
    add(mk("options/password/aes-256-owner-password", aes256, {"password": "owner", **PKG},
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved")},
           ["convert.options.password", "convert.document"], ["ISO 32000-2 7.6.4.3.3 (the owner password opens the file)"]))
    add(mk("options/password/aes-256-missing-password", aes256, PKG, {"failures": [{"step": 0, "kind": "password"}], "outputs": [], "bytes_written": 0},
           ["convert.options.password", "convert.refuse"], ["ISO 32000-2 7.6.4"]))
    add(mk("options/password/aes-256-through-the-open-document", aes256, {"password": "secret", **PKG},
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved")},
           ["convert.options.password", "convert.document"], ["ISO 32000-2 7.6.4"], via="document",
           note="the document is opened with the password; the option's password is not needed again"))
    owner_only = encrypted(4, b"", b"owner")
    add(mk("options/password/owner-only-opens-without-a-password", owner_only, PKG,
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved")},
           ["convert.options.password", "convert.document", "convert.changes"], ["ISO 32000-2 7.6.4.3 (an empty user password opens the file)"],
           note="only the owner password is set: the permissions are restricted and the user password is empty"))
    add(mk("options/password/owner-only-opens-with-the-owner-password", owner_only, {"password": "owner", **PKG},
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved")},
           ["convert.options.password"], ["ISO 32000-2 7.6.4.3.3"]))
    owner_only6 = encrypted(6, b"", b"owner")
    add(mk("options/password/aes-256-owner-only", owner_only6, PKG,
           {"outputs": [good(grep={"absent": [r"/Encrypt"]})], "changes": has("EncryptionRemoved")},
           ["convert.options.password"], ["ISO 32000-2 7.6.4.4", "ISO 32000-2 7.6.4.3 (an empty user password opens the file)"]))
    b = plain()
    add(mk("document/not-editable-is-an-error", b.finish(), {}, {"failures": [{"step": 0, "kind": "state"}], "outputs": [], "bytes_written": 0},
           ["convert.document", "convert.refuse"], ["PdfDocument.ConvertToPdfA: the document must have been opened with AllowEditing (published documentation)"],
           via="document", editing=False, note="a document opened read-only cannot be converted: an invalid-operation error, nothing written"))

    # -- refusals --------------------------------------------------------------------------------------------------------------------
    def refuse(cid, b, clause, witness=None, refs=None, note="", flavour="2b", rows=(), **kw):
        add(mk(f"refuse/{cid}", b.finish() if hasattr(b, "finish") else b, {}, refused([clause], [witness or clause], flavour),
               ["convert.refuse", *rows], refs or [f"ISO 19005-2:2011 {clause}"], note=note, **kw))

    b = plain()
    names = " ".join(f"/C{i}" for i in range(4))
    fs = b.stream("/FunctionType 4 /Domain [" + " ".join(["0 1"] * 4) + "] /Range [0 1 0 1 0 1]", "{" + " pop" * 4 + " 0 0 0 }")
    b.res["ColorSpace"] = f"<< /CS1 [/DeviceN [{names}] /DeviceRGB {fs} 0 R] >>"
    b.content += " /CS1 cs 1 1 1 1 scn 72 600 50 20 re f"
    refuse("colour/devicen-spot-colorants-without-a-colorants-entry", b, "6.2.4.4",
           refs=["ISO 19005-2:2011 6.2.4.4 (DeviceN colorants other than None are described in /Colorants)", "ISO 32000-1 8.6.6.5 (DeviceN attributes)"],
           note="documented: DeviceN spot colorants with no /Colorants are refused")
    good_icc = icc_rgb()

    def icc_cs(prof, n=3):
        b = plain()
        p = b.stream(f"/N {n}", prof, flate=True)
        b.res["ColorSpace"] = f"<< /CS1 [/ICCBased {p} 0 R] >>"
        b.content += " /CS1 cs 1 0 0 sc 72 600 50 20 re f"
        return b

    bad = bytearray(good_icc)
    bad[12:16] = b"zzzz"
    refuse("colour/damaged-icc-profile-with-a-wrong-class", icc_cs(bytes(bad)), "6.2.4.2",
           refs=["ISO 19005-2:2011 6.2.4.2 (ICCBased profiles are valid)", "ICC.1:2001-12 7.2.5 (profile/device class)"],
           note="the header's class field holds no profile class: the profile is damaged")
    bad = bytearray(good_icc)
    bad[16:20] = b"zzzz"
    refuse("colour/damaged-icc-profile-with-a-wrong-colour-space", icc_cs(bytes(bad)), "6.2.4.2",
           refs=["ISO 19005-2:2011 6.2.4.2", "ICC.1:2001-12 7.2.6 (data colour space)"], note="the header's colour space field holds no signature of ICC.1")
    refuse("colour/damaged-icc-profile-that-is-empty", icc_cs(b""), "6.2.4.2", refs=["ISO 19005-2:2011 6.2.4.2"], note="a zero-length profile stream")
    b = B("tt")
    b.metadata(xmp_packet(2, "B", title="Quarterly report"))
    b.intent(profile=b"")
    add(mk("colour/output-intent-profile-that-is-empty", b.finish(), {}, either({"input_verapdf": {"flavour": "2b", "fails": ["6.2.3"]}}),
           ["convert.refuse", "convert.document"], ["ISO 19005-2:2011 6.2.3 (the intent's destination profile is a valid profile)"],
           note="a damaged profile in an intent: the conversion may replace it or refuse the file, but the output must conform"))

    b = plain()
    b.cat["KitText"] = "<41G2>"
    add(mk("syntax/malformed-hexadecimal-string", b.finish(), {}, either({"input_verapdf": {"flavour": "2b", "fails": ["6.1.6"]}}),
           ["convert.refuse", "convert.document"], ["ISO 19005-2:2011 6.1.6 (hexadecimal strings have an even number of digits from 0-9, A-F)"],
           note="the conversion may write the string again in valid form or refuse the file; the output must conform"))
    b = plain()
    b.cat["KitText"] = "<414>"
    add(mk("syntax/hexadecimal-string-with-an-odd-number-of-digits", b.finish(), {}, either({"input_verapdf": {"flavour": "2b", "fails": ["6.1.6"]}}),
           ["convert.refuse", "convert.document"], ["ISO 19005-2:2011 6.1.6"]))
    b = plain()
    b.cat["KitReal"] = "[" + "9" * 40 + ".5]"
    refuse("syntax/real-number-out-of-range", b, "6.1.13", refs=["ISO 19005-2:2011 6.1.13 (a real is within the implementation limit of 3.403e38)"])
    b = plain()
    b.cat["KitName"] = "/" + "a" * 128
    refuse("syntax/name-longer-than-127-bytes", b, "6.1.13", refs=["ISO 19005-2:2011 6.1.13 (a name has at most 127 bytes)"])
    b = plain()
    b.cat["KitString"] = "(" + "a" * 32768 + ")"
    refuse("syntax/string-longer-than-32767-bytes", b, "6.1.13", refs=["ISO 19005-2:2011 6.1.13 (a string has at most 32767 bytes)"])
    def jpx_with(data, w=4, h=4):
        b = plain()
        n = b.p.stream(f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /BitsPerComponent 8 /ColorSpace /DeviceGray /Filter /JPXDecode", data)
        b.res["XObject"] = f"<< /Im1 {n} 0 R >>"
        b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"
        return b

    d = bytearray(jp2([(1, 0, 0, 17)]))
    i = d.index(b"ihdr")
    d[i + 14] = 255
    refuse("jpx/header-declares-varying-bit-depths-without-a-bpcc-box", jpx_with(bytes(d)), "6.2.8.3",
           refs=["ISO 19005-2:2011 6.2.8.3 (the JPEG 2000 header is consistent)", "ISO/IEC 15444-1 I.5.3.1 (BPC 255: the Bits Per Component box gives each depth)"],
           note="the image header says the components differ in depth and no Bits Per Component box follows")
    d = bytearray(jp2([(1, 0, 0, 17)]))
    j = d.index(b"jp2h")
    d[j:j + 4] = b"xxxx"
    refuse("jpx/header-box-is-missing", jpx_with(bytes(d)), "6.2.8.3", refs=["ISO 19005-2:2011 6.2.8.3", "ISO/IEC 15444-1 I.5.3 (the JP2 Header box)"],
           note="the JP2 Header box carries an unknown type: the file has no header")
    d = bytearray(jp2([(1, 0, 0, 17)]))
    d[:12] = bytes(12)
    refuse("jpx/signature-box-is-missing", jpx_with(bytes(d)), "6.2.8.3", refs=["ISO 19005-2:2011 6.2.8.3", "ISO/IEC 15444-1 I.5.1 (the JPEG 2000 Signature box)"],
           note="the first twelve bytes are zero instead of the signature box")

    b = plain()
    b.content = "/KitIntent ri " + b.content
    refuse("content/non-standard-rendering-intent-operator", b, "6.2.6", refs=["ISO 19005-2:2011 6.2.6 (a rendering intent is one of the four of ISO 32000-1 8.6.5.8)"],
           note="documented: a rendering intent set in a content stream cannot be repaired without rewriting it")
    refuse("fonts/symbolic-truetype-with-several-cmap-subtables-and-no-3-0", F.tt_simple_doc([(3, 1), (1, 0)], True, False), "6.2.11.6",
           refs=["ISO 19005-2:2011 6.2.11.6 (a symbolic TrueType program has one cmap subtable or a (3,0) one)", "OpenType cmap table, platform and encoding IDs"],
           note="documented: refused rather than rebuilt")
    b = F.embedded_cmap_doc(1, 0)
    refuse("fonts/cmap-whose-program-has-another-wmode", b, "6.2.11.3.3", refs=["ISO 19005-2:2011 6.2.11.3.3 (the WMode of an embedded CMap agrees with its stream dictionary)"],
           note="the program says /WMode 1, the stream dictionary 0")
    b = F.embedded_cmap_doc(0, 1)
    refuse("fonts/cmap-whose-dictionary-has-another-wmode", b, "6.2.11.3.3", refs=["ISO 19005-2:2011 6.2.11.3.3"], note="the dictionary says /WMode 1, the program 0")
    b = F.embedded_cmap_doc(0, 0, offset=70000)
    refuse("fonts/cmap-with-character-ids-over-65535", b, "6.1.13", refs=["ISO 19005-2:2011 6.1.13 (a CID is at most 65535)"],
           note="every code maps to a CID of 70000 or more")
    return C
