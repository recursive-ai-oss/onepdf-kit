"""Interpretation cases, second half: page geometry, text and fonts, transparency, marked content and optional content."""

from __future__ import annotations

from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
FONTS = KIT / "suites" / "interpret" / "fonts"
S32 = "ISO 32000-2"


def build(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    geometry(m)
    text(m)
    transparency(m)
    marked(m)
    from gen import interpret_cases3
    interpret_cases3.build(m)


def geometry(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    body = "1 0 0 rg 20 30 60 40 re f 0 0 1 rg 100 100 m 150 100 l 150 140 l h f 0 g 0.5 w 10 20 180 90 re S\n"
    for rot in (0, 90, 180, 270):
        S(f"page/rotate-{rot}", "interpret.page", [f"{S32} 7.7.3.3 (Rotate), 8.3.2"], body, media="10 20 210 120", page_extra=f"/Rotate {rot}")
    S("page/rotate-minus-90", "interpret.page", [f"{S32} 7.7.3.3: Rotate is a multiple of 90, negative values allowed"], body, media="0 0 200 100", page_extra="/Rotate -90")
    S("page/inherited-rotate", "interpret.page", [f"{S32} 7.7.3.4 (inheritance of Rotate)"], body, media="0 0 200 100", page_extra="/Rotate 90")
    ex = "/CropBox [20 10 180 90] /BleedBox [10 5 190 95] /TrimBox [30 15 170 85] /ArtBox [40 20 160 80]"
    for box in ("MediaBox", "CropBox", "BleedBox", "TrimBox", "ArtBox"):
        S(f"option/box-{box.lower()}", "interpret.option.box", [f"{S32} 14.11.2 (page boundaries)"], body, media="0 0 200 100",
          page_extra=ex, args={"options": {"box": box}})
    S("option/box-default-crop", "interpret.option.box", [f"{S32} 14.11.2.2: the default is the crop box"], body, media="0 0 200 100", page_extra=ex)
    S("option/box-missing", "interpret.option.box", [f"{S32} 14.11.2: a box that is absent defaults to the crop box, which defaults to the media box"], body,
      media="0 0 200 100", args={"options": {"box": "TrimBox"}})
    S("option/box-outside-media", "interpret.option.box", [f"{S32} 14.11.2.2: boxes are clipped to the media box"], body, media="0 0 200 100",
      page_extra="/CropBox [-50 -50 120 60]")
    S("option/rotation-off", "interpret.option.rotation", [f"{S32} 7.7.3.3"], body, media="0 0 200 100", page_extra="/Rotate 90", args={"options": {"apply_rotation": False}})
    S("option/rotation-on", "interpret.option.rotation", [f"{S32} 7.7.3.3"], body, media="0 0 200 100", page_extra="/Rotate 270", args={"options": {"apply_rotation": True}})
    S("option/userunit-on", "interpret.option.userunit", [f"{S32} 14.11.2.3 (UserUnit)"], body, media="0 0 200 100", page_extra="/UserUnit 2.5")
    S("option/userunit-off", "interpret.option.userunit", [f"{S32} 14.11.2.3"], body, media="0 0 200 100", page_extra="/UserUnit 2.5", args={"options": {"apply_user_unit": False}})
    S("option/scale-2", "interpret.option.scale", ["the Scale option multiplies user space to output space"], body, media="0 0 200 100", args={"options": {"scale": 2}})
    S("option/scale-fraction", "interpret.option.scale", ["the Scale option multiplies user space to output space"], body, media="10 20 210 120", page_extra="/Rotate 90", args={"options": {"scale": 0.5}})
    S("option/dpi-144", "interpret.option.dpi", ["Dpi/72 is the scale from points to pixels"], body, media="0 0 200 100", args={"options": {"dpi": 144}})
    S("option/dpi-scale-unit", "interpret.option.dpi", ["Dpi, when positive, replaces Scale (PdfInterpretOptions.Dpi: scale = dpi / 72); UserUnit still multiplies"], body, media="0 0 200 100", page_extra="/UserUnit 2 /Rotate 180",
      args={"options": {"dpi": 150, "scale": 1.5}})


def tt_font(pdf, name="kit-tt.ttf", symbolic=False, enc=" /Encoding /WinAnsiEncoding", widths=None, flags=None):
    data = (FONTS / name).read_bytes()
    ff = pdf.stream(f"Length1 {len(data)}", data)
    flags = flags if flags is not None else (4 if symbolic else 32)
    fd = pdf.add(f"<< /Type /FontDescriptor /FontName /KIT+KitSans /Flags {flags} /FontBBox [0 0 800 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
    w = widths or [300] + [0] * 32 + [610, 700, 800]
    return pdf.add(f"<< /Type /Font /Subtype /TrueType /BaseFont /KIT+KitSans /FirstChar 32 /LastChar {31 + len(w)} /Widths [{' '.join(str(x) for x in w)}] /FontDescriptor {fd} 0 R{enc} >>")


def text(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    cour = "/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>"
    S("text/state", "interpret.text.state", [f"{S32} 9.3 (text state parameters), 9.4 (text objects), 9.4.3 (showing text)"],
      "BT /F1 12 Tf 10 180 Td (Hello World) Tj 0 -14 Td 2 Tc (spaced) Tj 5 Tw (a b c) Tj 0 Tc 0 Tw\n"
      "50 Tz 0 -14 Td (narrow) Tj 150 Tz (wide) Tj 100 Tz\n14 TL T* (next line) Tj (quote) ' 3 1 (dq a b) \" 0 Tw 0 Tc\n"
      "5 Ts 0 -20 Td (up) Tj -4 Ts (down) Tj 0 Ts\n0 -14 TD (td) Tj T* (after TD) Tj\n"
      "1 0 0.5 1 20 40 Tm (matrix) Tj 0.8 0.6 -0.6 0.8 100 40 Tm (rotated) Tj\n"
      "[(A) 120 (B) -250 (C) 10.5 (D)] TJ ET\n"
      "BT /F1 8 Tf 10 20 Td (second object) Tj ET\n", cour, mask=["glyph_ids"])
    S("text/modes", "interpret.text.state", [f"{S32} 9.3.6 (text rendering mode), 9.3.6 Table 34"],
      "BT /F1 10 Tf 10 180 Td 0 Tr (fill) Tj T* 1 Tr (stroke) Tj 0 -12 Td 2 Tr (both) Tj 0 -12 Td 3 Tr (invisible) Tj 0 -12 Td 4 Tr (fillclip) Tj 0 -12 Td 5 Tr (strokeclip) Tj 0 -12 Td 6 Tr (bothclip) Tj ET\n"
      "q BT /F1 10 Tf 10 100 Td 7 Tr (clip only) Tj ET 0 0 1 rg 0 90 200 30 re f Q\n"
      "BT /F1 10 Tf 10 60 Td 7 Tr (a) Tj 0 -12 Td (b) Tj ET 1 0 0 rg 0 0 200 80 re f\n"
      "q BT /F1 10 Tf 10 30 Td 4 Tr (c) Tj 0 Tr (d) Tj ET Q\n", cour, mask=["glyph_ids"])
    # standard 14, widths, missing widths
    S("font/standard14", "interpret.font.standard14", [f"{S32} 9.6.2.2 (the standard 14 fonts), 9.2.4 (glyph metrics: Widths, MissingWidth)"],
      "BT /F1 10 Tf 10 180 Td (Courier is 600) Tj /F2 10 Tf 0 -14 Td (AB C) Tj /F3 10 Tf 0 -14 Td (xyz) Tj /F4 10 Tf 0 -14 Td (ABCD) Tj ET\n",
      "/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >> /F2 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica /FirstChar 65 /LastChar 67 /Widths [700 800 900] >> "
      "/F3 << /Type /Font /Subtype /Type1 /BaseFont /Courier /FirstChar 120 /LastChar 121 /Widths [500 400] /FontDescriptor << /Type /FontDescriptor /FontName /Courier /Flags 33 /MissingWidth 250 /FontBBox [0 0 600 600] /ItalicAngle 0 /Ascent 600 /Descent -200 /CapHeight 600 /StemV 80 >> >> "
      "/F4 << /Type /Font /Subtype /TrueType /BaseFont /NotInstalled /FirstChar 65 /LastChar 67 /Widths [333 444 555] /Encoding /WinAnsiEncoding /FontDescriptor << /Type /FontDescriptor /FontName /NotInstalled /Flags 32 /MissingWidth 123 /FontBBox [0 0 600 600] /ItalicAngle 0 /Ascent 600 /Descent -200 /CapHeight 600 /StemV 80 >> >> >>",
      mask=["glyph_ids"])
    for name, label, symbolic, enc in (("kit-tt.ttf", "nonsymbolic-winansi", False, " /Encoding /WinAnsiEncoding"),
                                       ("kit-tt.ttf", "differences", False, " /Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [65 /B /A /bullet 233 /eacute] >>"),
                                       ("kit-tt-symbolic.ttf", "symbolic-30", True, ""),
                                       ("kit-tt-mac.ttf", "symbolic-mac", True, ""),
                                       ("kit-tt.ttf", "nonsymbolic-macroman", False, " /Encoding /MacRomanEncoding")):
        codes = "a5" if label == "symbolic-mac" else ("8ea5" if "mac" in label else "e9")
        pdf = Pdf(f"BT /F1 20 Tf 10 150 Td (ABC A) Tj <{codes}> Tj 0 -30 Td (A) Tj (B) Tj ET\n")
        pdf.resources = f"/Font << /F1 {tt_font(pdf, name, symbolic, enc)} 0 R >>"
        add(f"font/truetype-{label}", "interpret.font.truetype", [f"{S32} 9.6.5 (TrueType fonts), 9.6.5.4 (encodings of TrueType fonts)"], pdf,
            outlines={} if label != "symbolic-mac" else None)
    # CID fonts
    for label, name, sub in (("truetype", "kit-tt.ttf", "CIDFontType2"),):
        pdf = Pdf()
        data = (FONTS / name).read_bytes()
        ff = pdf.stream(f"Length1 {len(data)}", data)
        fd = pdf.add(f"<< /Type /FontDescriptor /FontName /KIT+KitSans /Flags 4 /FontBBox [0 0 800 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
        c2g = pdf.stream("", bytes([0, 0, 0, 3, 0, 2, 0, 1, 0, 4, 0, 5]))
        tu = pdf.stream("", "/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /T def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange "
                            "2 beginbfchar <0001> <0041> <0002> <0042> endbfchar 1 beginbfrange <0003> <0004> <0043> endbfrange endcmap end end")
        def cid(enc, extra="", cmap="", w="/W [1 [610 710] 2 3 820]"):
            return pdf.add(f"<< /Type /Font /Subtype /Type0 /BaseFont /KIT+KitSans /Encoding /{enc} /DescendantFonts [<< /Type /Font /Subtype /{sub} /BaseFont /KIT+KitSans /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {fd} 0 R /DW 500 {w} {extra} >>] {cmap} >>")
        f1 = cid("Identity-H", cmap=f"/ToUnicode {tu} 0 R")
        f2 = cid("Identity-H", extra=f"/CIDToGIDMap {c2g} 0 R", cmap=f"/ToUnicode {tu} 0 R")
        pdf.content = ("BT /F1 20 Tf 10 150 Td <00010002000300040005> Tj 0 -30 Td /F2 20 Tf <0001000200030004> Tj 0 -30 Td [<0001> -300 <0002>] TJ ET\n").encode()
        pdf.resources = f"/Font << /F1 {f1} 0 R /F2 {f2} 0 R >>"
        add(f"font/cid-{label}", ["interpret.font.cid", "interpret.font.truetype"], [f"{S32} 9.7 (composite fonts), 9.7.4.3 (glyph metrics in CIDFonts), 9.7.4.2 (CIDToGIDMap)"], pdf, outlines={})
        # vertical
        w2 = "/DW2 [800 -900] /W2 [2 [-700 300 750] 3 3 -600 400 780]"
        f3 = cid("Identity-V", cmap=f"/ToUnicode {tu} 0 R", extra=w2)
        pdf2 = pdf
        pdf2.content = ("BT /F1 20 Tf 100 180 Td <000100020003> Tj 2 Tc 10 Tw 0 Tr 0 -90 Td <0001> Tj 150 Tz <0002> Tj ET\n").encode()
        pdf2.resources = f"/Font << /F1 {f3} 0 R >>"
        add("font/cid-vertical", ["interpret.text.vertical", "interpret.font.cid"], [f"{S32} 9.7.4.3 (vertical writing: W2, DW2, the position vector)"], pdf2)
    # OpenType CFF in a CID font and a Type 1 program in a simple font
    pdf = Pdf()
    data = (FONTS / "kit-cff.otf").read_bytes()
    ff = pdf.stream("Subtype /OpenType", data)
    fd = pdf.add(f"<< /Type /FontDescriptor /FontName /KitSansCFF /Flags 4 /FontBBox [0 0 800 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile3 {ff} 0 R >>")
    f1 = pdf.add(f"<< /Type /Font /Subtype /Type0 /BaseFont /KitSansCFF /Encoding /Identity-H /DescendantFonts [<< /Type /Font /Subtype /CIDFontType0 /BaseFont /KitSansCFF /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {fd} 0 R /DW 600 /W [2 4 700] >>] >>")
    pdf.content = b"BT /F1 20 Tf 10 150 Td <0002000300040005> Tj ET\n"
    pdf.resources = f"/Font << /F1 {f1} 0 R >>"
    add("font/opentype-cid", "interpret.font.opentype", [f"{S32} 9.7.4.2 (CIDFontType0 with an OpenType CFF program: the CID is the glyph index), 9.9 (embedded fonts)"], pdf, mask=["glyph_ids"], outlines={})
    pdf = Pdf()
    data = (FONTS / "kit-type1.pfa").read_bytes()
    l1, l2, l3 = (int(x) for x in (FONTS / "kit-type1.lengths").read_text().split())
    ff = pdf.stream(f"Length1 {l1} /Length2 {l2} /Length3 {l3}", data)
    fd = pdf.add(f"<< /Type /FontDescriptor /FontName /KitType1 /Flags 32 /FontBBox [0 0 800 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile {ff} 0 R >>")
    f1 = pdf.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /KitType1 /FirstChar 32 /LastChar 67 /Widths [300 {' '.join(['0'] * 32)} 600 700 800] /FontDescriptor {fd} 0 R /Encoding << /Type /Encoding /Differences [65 /A /B /C] >> >>")
    pdf.content = b"BT /F1 20 Tf 10 150 Td (ABC A) Tj ET\n"
    pdf.resources = f"/Font << /F1 {f1} 0 R >>"
    add("font/type1-embedded", "interpret.font.type1", [f"{S32} 9.6.2 (Type 1 fonts), Adobe Type 1 Font Format"], pdf, mask=["glyph_ids"],
        outlines={"code_names": {65: "A", 66: "B", 67: "C", 32: "space"}, "check_gid": False})
    # Type 3
    pdf = Pdf()
    a = pdf.stream("", "600 0 0 0 500 700 d1 0 0 500 700 re f")
    b = pdf.stream("", "700 0 d0 1 0 0 rg 0 0 600 600 re f 0 0 1 rg 100 100 m 500 100 l 300 500 l f")
    c = pdf.stream("", "400 0 0 0 300 300 d1 0 0 m 300 0 l 150 300 l f 0 0 1 RG 20 w 0 0 m 300 300 l S")
    f1 = pdf.add(f"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 800 800] /FontMatrix [0.001 0 0 0.001 0 0] /CharProcs << /sq {a} 0 R /tri {b} 0 R /cc {c} 0 R >> "
                 "/Encoding << /Type /Encoding /Differences [65 /sq /tri /cc] >> /FirstChar 65 /LastChar 67 /Widths [600 700 400] /Resources << >> >>")
    f2 = pdf.add(f"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 20 20] /FontMatrix [0.05 0 0 0.05 0 0] /CharProcs << /sq {a} 0 R >> "
                 "/Encoding << /Type /Encoding /Differences [65 /sq] >> /FirstChar 65 /LastChar 65 /Widths [10] /Resources << >> >>")
    pdf.content = (b"0.2 0.6 0.2 rg BT /F1 20 Tf 10 150 Td (ABC) Tj 0 -40 Td 2 Tc 50 Tz (AB) Tj 100 Tz 0 Tc 3 Tr (A) Tj 0 Tr 1 0 0 rg 0 -40 Td 5 Ts (CA) Tj 0 Ts ET\n"
                   b"BT /F2 2 Tf 100 40 Td (AA) Tj ET\n")
    pdf.resources = f"/Font << /F1 {f1} 0 R /F2 {f2} 0 R >>"
    add("font/type3", "interpret.font.type3", [f"{S32} 9.6.5 (Type 3 fonts), 9.6.5.1 (d0, d1), 9.2.4"], pdf)


def transparency(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    # groups
    pdf = Pdf()
    g1 = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /CS /DeviceRGB /I true /K false >>", "1 0 0 rg 0 0 60 60 re f 0 0 1 rg 30 30 60 60 re f")
    g2 = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Matrix [0.5 0 0 0.5 100 100] /Group << /S /Transparency /K true >>", "0 1 0 rg 0 0 100 100 re f")
    g3 = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 50 50] /Group << /S /Transparency /CS /DeviceCMYK >>", "0 1 1 0 k 0 0 50 50 re f")
    plain = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 30 30] /Matrix [1 0 0 1 150 10]", "0.5 g 0 0 40 40 re f")
    pdf.content = ("/G1 Do /G2 Do q 0.5 0 0 0.5 20 120 cm /G3 Do Q q /GS gs 1 0 0 1 100 0 cm /G1 Do /Pl Do /G3 Do Q q /GA gs 0.5 0 0 0.5 60 120 cm /G3 Do Q /GM gs /G3 Do\n").encode()
    pdf.resources = (f"/XObject << /G1 {g1} 0 R /G2 {g2} 0 R /G3 {g3} 0 R /Pl {plain} 0 R >> /ExtGState << /GS << /ca 0.5 /CA 0.4 /BM /Screen >> /GA << /ca 0.5 >> /GM << /BM /Multiply /ca 1 >> >>")
    add("transparency/groups", "interpret.transparency.group", [f"{S32} 11.4 (transparency groups), 11.6.6 (group XObjects), 8.10 (form XObjects)"], pdf)
    # soft masks
    pdf = Pdf()
    lum = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /CS /DeviceGray >>", "1 g 0 0 50 100 re f 0.5 g 50 0 50 100 re f")
    alp = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Matrix [1 0 0 1 10 0] /Group << /S /Transparency >>", "0 g 0 0 100 50 re f")
    tr = pdf.add("<< /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>")
    tr2 = pdf.add("<< /FunctionType 4 /Domain [0 1] /Range [0 1] >>")
    pdf.objs[tr2] = pdf.objs[tr2]  # replaced below by a stream
    tr2 = pdf.stream("FunctionType 4 /Domain [0 1] /Range [0 1]", "{ dup mul }")
    pdf.content = ("q 0 g /L gs 1 0 0 rg 0 0 100 100 re f Q q 1 0 0 1 100 0 cm 0 g /A gs 0 0 1 rg 0 0 100 100 re f Q\n"
                   "q 1 0 0 1 0 100 cm 0 g /LB gs 0 0.5 0 rg 0 0 100 100 re f Q q 1 0 0 1 100 100 cm 0 g /LT gs 0.5 0 0 rg 0 0 100 100 re f Q 0 g /N gs 0 90 10 10 re f\n").encode()
    pdf.resources = (f"/ExtGState << /L << /SMask << /Type /Mask /S /Luminosity /G {lum} 0 R >> >> /A << /SMask << /Type /Mask /S /Alpha /G {alp} 0 R >> >> "
                     f"/LB << /SMask << /Type /Mask /S /Luminosity /G {lum} 0 R /BC [0.25] /TR {tr} 0 R >> >> "
                     f"/LT << /SMask << /Type /Mask /S /Luminosity /G {lum} 0 R /TR {tr2} 0 R >> >> /N << /SMask /None >> >>")
    add("transparency/softmasks", "interpret.transparency.softmask", [f"{S32} 11.6.5 (soft-mask dictionaries), 11.6.5.2 (mask values, BC, TR)"], pdf)
    # blend modes
    modes = ["Normal", "Multiply", "Screen", "Overlay", "Darken", "Lighten", "ColorDodge", "ColorBurn", "HardLight", "SoftLight", "Difference", "Exclusion", "Hue", "Saturation", "Color", "Luminosity"]
    res = "/ExtGState << " + " ".join(f"/B{i} << /BM /{n} /ca 0.8 >>" for i, n in enumerate(modes)) + " /K0 << /TK false >> /K1 << /TK true /AIS true >> >>"
    body = "0.9 0.5 0.1 rg 0 0 200 40 re f\n" + "".join(f"/B{i} gs 0.2 0.5 0.8 rg {10 + 40 * (i % 4)} {10 + 40 * (i // 4)} 30 30 re f\n" for i in range(16))
    body += "/K0 gs 0 0 1 RG 3 w 5 5 20 20 re B /K1 gs 40 5 20 20 re B\n"
    S("transparency/blend-modes", "interpret.transparency.blend", [f"{S32} 11.3.5 (blend modes), 11.7.4.4, 11.6.4.4 (TK), 11.6.4.3 (AIS)"], body, res)


def marked(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    pdf = Pdf()
    ocg1 = pdf.add("<< /Type /OCG /Name (Layer A) >>")
    ocg2 = pdf.add("<< /Type /OCG /Name (Layer B) >>")
    ocg3 = pdf.add("<< /Type /OCG /Name (Layer C) >>")
    ocmd_all = pdf.add(f"<< /Type /OCMD /OCGs [{ocg1} 0 R {ocg2} 0 R] /P /AllOn >>")
    ocmd_any = pdf.add(f"<< /Type /OCMD /OCGs [{ocg1} 0 R {ocg2} 0 R] /P /AnyOn >>")
    ocmd_alloff = pdf.add(f"<< /Type /OCMD /OCGs [{ocg1} 0 R {ocg2} 0 R] /P /AllOff >>")
    ocmd_anyoff = pdf.add(f"<< /Type /OCMD /OCGs [{ocg1} 0 R {ocg2} 0 R] /P /AnyOff >>")
    ocmd_ve = pdf.add(f"<< /Type /OCMD /VE [/And {ocg1} 0 R [/Not {ocg2} 0 R]] >>")
    ocmd_ve2 = pdf.add(f"<< /Type /OCMD /VE [/Or {ocg2} 0 R {ocg3} 0 R] >>")
    form = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 20 20] /OC {ocg2} 0 R", "0 g 0 0 20 20 re f")
    body = "".join(f"/OC /{n} BDC {c} rg {10 + 24 * i} 10 20 20 re f EMC\n" for i, (n, c) in enumerate([("L1", "1 0 0"), ("L2", "0 1 0"), ("L3", "0 0 1"), ("M1", "1 1 0"), ("M2", "0 1 1"), ("M3", "1 0 1"), ("M4", "0.5 0.5 0.5"), ("M5", "0 0 0")]))
    body += "q 1 0 0 1 10 40 cm /Fm Do Q /OC /L2 BDC /Span BMC 0 0 1 rg 10 70 20 20 re f EMC EMC 0.5 g 40 70 20 20 re f\n"
    props = (f"/Properties << /L1 {ocg1} 0 R /L2 {ocg2} 0 R /L3 {ocg3} 0 R /M1 {ocmd_all} 0 R /M2 {ocmd_any} 0 R /M3 {ocmd_alloff} 0 R /M4 {ocmd_anyoff} 0 R /M5 {ocmd_ve} 0 R >>")
    pdf.content = body.encode()
    pdf.resources = props + f" /XObject << /Fm {form} 0 R >>"
    pdf.catalog_extra = (f"/OCProperties << /OCGs [{ocg1} 0 R {ocg2} 0 R {ocg3} 0 R] /D << /BaseState /ON /OFF [{ocg2} 0 R] /ON [{ocg1} 0 R] "
                         f"/Order [{ocg1} 0 R {ocg2} 0 R {ocg3} 0 R] >> >>")
    add("oc/default-config", "interpret.optionalcontent", [f"{S32} 8.11.2 (optional content groups), 8.11.2.2 (membership dictionaries, /P and /VE), 8.11.4.3 (configuration)"], pdf)
    for label, ov in (("show-b", {"show": ["Layer B"]}), ("hide-a", {"hide": ["Layer A"]}), ("both", {"show": ["Layer B"], "hide": ["Layer A", "Layer C"]})):
        add(f"oc/override-{label}", ["interpret.option.optionalcontent", "interpret.optionalcontent"], ["the OptionalContentOverride decides a group's visibility; hidden content is never emitted"],
            pdf, args={"options": {"oc_override": ov}}, requires=["interpret:ocoverride"])
    pdf = Pdf()
    ocg = pdf.add("<< /Type /OCG /Name (Off) >>")
    pdf.content = b"/OC /X BDC 1 0 0 rg 0 0 50 50 re f /Inner BMC 0 1 0 rg 50 0 50 50 re f EMC 0 0 1 rg 100 0 50 50 re f EMC 0.5 g 0 100 20 20 re f\n"
    pdf.resources = f"/Properties << /X {ocg} 0 R >>"
    pdf.catalog_extra = f"/OCProperties << /OCGs [{ocg} 0 R] /D << /BaseState /OFF /ON [{ocg} 0 R] >> >>"
    add("oc/base-off-on-list", "interpret.optionalcontent", [f"{S32} 8.11.4.3 (BaseState, ON and OFF arrays)"], pdf)
    # usage: /AS applies the configuration's automatic state for the View event
    pdf = Pdf()
    ocg1 = pdf.add("<< /Type /OCG /Name (ViewOff) /Usage << /View << /ViewState /OFF >> >> >>")
    ocg2 = pdf.add("<< /Type /OCG /Name (ViewOn) /Usage << /View << /ViewState /ON >> >> >>")
    ocg3 = pdf.add("<< /Type /OCG /Name (NoUsage) >>")
    pdf.content = b"/OC /A BDC 1 0 0 rg 0 0 20 20 re f EMC /OC /B BDC 0 1 0 rg 30 0 20 20 re f EMC /OC /C BDC 0 0 1 rg 60 0 20 20 re f EMC\n"
    pdf.resources = f"/Properties << /A {ocg1} 0 R /B {ocg2} 0 R /C {ocg3} 0 R >>"
    pdf.catalog_extra = (f"/OCProperties << /OCGs [{ocg1} 0 R {ocg2} 0 R {ocg3} 0 R] /D << /BaseState /ON /AS [<< /Event /View /OCGs [{ocg1} 0 R {ocg2} 0 R] /Category [/View] >>] >> >>")
    add("oc/usage-as", "interpret.optionalcontent", [f"{S32} 8.11.4.4 (usage application dictionaries, /AS), 8.11.4.3"], pdf)
    # marked content
    S("mc/pass-through", "interpret.markedcontent", [f"{S32} 14.6 (marked content), 14.6.2 (BMC, BDC, EMC)"],
      "/Artifact BMC 1 0 0 rg 0 0 20 20 re f EMC\n/P << /MCID 0 /Lang (en-US) /Arr [1 2.5 /N (s)] /D << /K [1 2] >> >> BDC 0 1 0 rg 30 0 20 20 re f\n/Span /Pr BDC 0 0 1 rg 60 0 20 20 re f EMC EMC\n"
      "/Figure << /BBox [0 0 10 10] /Alt <feff0041> >> BDC EMC /Name#20X BMC EMC\n/OC /Zz BDC 0 g 90 0 20 20 re f EMC\n",
      "/Properties << /Pr << /MCID 1 /Name /Foo >> >>")
