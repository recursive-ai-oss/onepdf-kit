"""Interpretation cases, third part: images, shadings, patterns and annotations."""

from __future__ import annotations

import struct

S32 = "ISO 32000-2"


def img(pdf, w, h, cs, bpc, data, extra="", flate=False):
    return pdf.stream(f"Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace {cs} /BitsPerComponent {bpc} {extra}", data, flate=flate)


def place(names, per_row=4):
    out = []
    for i, n in enumerate(names):
        out.append(f"q 40 0 0 30 {10 + 48 * (i % per_row)} {10 + 40 * (i // per_row)} cm /{n} Do Q")
    return "\n".join(out) + "\n"


def build(m) -> None:
    images(m)
    decoders_more(m)
    shadings(m)
    patterns(m)
    annots(m)
    from gen import interpret_cases4
    interpret_cases4.build(m)


def images(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    pdf = Pdf()
    xs = {}
    xs["G1"] = img(pdf, 8, 2, "/DeviceGray", 1, bytes([0xA5, 0x3C]))
    xs["G2"] = img(pdf, 5, 2, "/DeviceGray", 2, bytes([0b00011011, 0b11000000, 0b11100100, 0b00000000]))
    xs["G4"] = img(pdf, 3, 2, "/DeviceGray", 4, bytes([0x01, 0xF0, 0x37, 0xA0]))
    xs["G8"] = img(pdf, 3, 2, "/DeviceGray", 8, bytes([0, 51, 102, 153, 204, 255]))
    xs["G16"] = img(pdf, 2, 2, "/DeviceGray", 16, bytes([0x00, 0x00, 0x33, 0x33, 0x80, 0x80, 0xFF, 0xFF]))
    xs["RGB"] = img(pdf, 2, 2, "/DeviceRGB", 8, bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 17, 34, 51]))
    xs["CMYK"] = img(pdf, 2, 1, "/DeviceCMYK", 8, bytes([0, 51, 102, 255, 255, 0, 0, 17]))
    xs["Z"] = img(pdf, 3, 1, "[/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff 102030>]", 2, bytes([0b00011011 & 0xFC, 0]))
    xs["Z4"] = img(pdf, 4, 1, "[/Indexed /DeviceGray 15 <00112233445566778899aabbccddeeff>]", 4, bytes([0x0F, 0x37]))
    xs["Lab"] = img(pdf, 2, 1, "[/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-128 127 -128 127] >>]", 8, bytes([0, 128, 255, 255, 0, 128]))
    xs["Cal"] = img(pdf, 2, 1, "[/CalRGB << /WhitePoint [0.9505 1 1.089] >>]", 8, bytes([10, 20, 30, 40, 50, 60]))
    xs["Icc"] = None
    del xs["Icc"]
    pdf.content = place(list(xs)).encode()
    pdf.resources = "/XObject << " + " ".join(f"/{k} {v} 0 R" for k, v in xs.items()) + " >>"
    pdf.media = "0 0 200 140"
    add("image/depths-and-spaces", ["interpret.image.xobject", "interpret.image.data", "interpret.image.decode"],
        [f"{S32} 8.9.5 (image dictionaries), 8.9.3 (sample representation), 8.6 (colour spaces)"], pdf)
    pdf = Pdf()
    xs = {}
    xs["D1"] = img(pdf, 3, 2, "/DeviceGray", 8, bytes([0, 51, 102, 153, 204, 255]), "/Decode [1 0]")
    xs["D2"] = img(pdf, 2, 2, "/DeviceRGB", 8, bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 17, 34, 51]), "/Decode [1 0 0 1 1 0]")
    xs["D3"] = img(pdf, 2, 1, "/DeviceCMYK", 8, bytes([0, 51, 102, 255, 255, 0, 0, 17]), "/Decode [1 0 1 0 1 0 1 0]")
    xs["D4"] = img(pdf, 4, 1, "[/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff 102030>]", 2, bytes([0b00011011]), "/Decode [3 0]")
    xs["D5"] = img(pdf, 8, 1, "/DeviceGray", 1, bytes([0xB4]), "/Decode [1 0]")
    xs["D6"] = img(pdf, 2, 1, "/DeviceGray", 8, bytes([0, 255]), "/Decode [0 1]")
    xs["D7"] = img(pdf, 2, 1, "[/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-128 127 -128 127] >>]", 8, bytes([0, 128, 255, 255, 0, 128]), "/Decode [0 100 -128 127 -128 127]")
    pdf.content = place(list(xs)).encode()
    pdf.resources = "/XObject << " + " ".join(f"/{k} {v} 0 R" for k, v in xs.items()) + " >>"
    add("image/decode-arrays", "interpret.image.decode", [f"{S32} 8.9.5.2 (decode arrays)"], pdf)
    # stencils
    pdf = Pdf()
    st = lambda dec: pdf.stream(f"Type /XObject /Subtype /Image /Width 8 /Height 2 /ImageMask true /BitsPerComponent 1 {dec}", bytes([0xA5, 0x3C]))
    s0, s1 = st(""), st("/Decode [1 0]")
    s2 = pdf.stream("Type /XObject /Subtype /Image /Width 3 /Height 3 /ImageMask true /Interpolate true", bytes([0b10100000, 0b01000000, 0b11100000]))
    pdf.content = ("1 0 0 rg q 40 0 0 30 10 10 cm /S0 Do Q 0 0 1 rg q 40 0 0 30 60 10 cm /S1 Do Q 0 g q 40 0 0 30 110 10 cm /S2 Do Q\n"
                   "q 0.5 g 40 0 0 30 10 60 cm BI /W 8 /H 1 /IM true /D [1 0] /BPC 1 ID \xb4 EI Q\n").encode("latin-1")
    pdf.resources = f"/XObject << /S0 {s0} 0 R /S1 {s1} 0 R /S2 {s2} 0 R >>"
    add("image/stencil", "interpret.image.stencil", [f"{S32} 8.9.6.2 (stencil masking), 8.9.5.2"], pdf)
    # colour key, explicit masks, soft masks
    pdf = Pdf()
    ck1 = img(pdf, 4, 1, "/DeviceGray", 8, bytes([0, 100, 150, 255]), "/Mask [90 160]")
    ck2 = img(pdf, 2, 2, "/DeviceRGB", 8, bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255]), "/Mask [250 255 0 5 0 5]")
    ck3 = img(pdf, 4, 1, "[/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff 102030>]", 2, bytes([0b00011011]), "/Mask [1 2]")
    mask = pdf.stream("Type /XObject /Subtype /Image /Width 4 /Height 4 /ImageMask true /BitsPerComponent 1", bytes([0xA0, 0x50, 0xA0, 0x50]))
    ex = img(pdf, 2, 2, "/DeviceRGB", 8, bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0]), f"/Mask {mask} 0 R")
    sm = pdf.stream("Type /XObject /Subtype /Image /Width 3 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8", bytes([0, 128, 255]))
    sm2 = pdf.stream("Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 8 /Decode [1 0]", bytes([0, 64, 192, 255]))
    sm3 = pdf.stream("Type /XObject /Subtype /Image /Width 2 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Matte [0 0 0]", bytes([255, 255]))
    s1 = img(pdf, 2, 1, "/DeviceRGB", 8, bytes([255, 0, 0, 0, 255, 0]), f"/SMask {sm} 0 R".replace(sm.__str__() + " 0 R", f"{sm} 0 R"))
    s2 = img(pdf, 2, 2, "/DeviceGray", 8, bytes([10, 20, 30, 40]), f"/SMask {sm2} 0 R")
    s3 = img(pdf, 2, 1, "/DeviceRGB", 8, bytes([200, 100, 50, 10, 20, 30]), f"/SMask {sm3} 0 R")
    pdf.content = place(["CK1", "CK2", "CK3", "EX", "SM1", "SM2", "SM3"]).encode()
    pdf.resources = "/XObject << " + " ".join(f"/{k} {v} 0 R" for k, v in dict(CK1=ck1, CK2=ck2, CK3=ck3, EX=ex, SM1=s1, SM2=s2, SM3=s3).items()) + " >>"
    add("image/masks", ["interpret.image.colorkey", "interpret.image.smask", "interpret.image.data"],
        [f"{S32} 8.9.6.4 (colour key masking), 8.9.6.3 (explicit masking), 11.6.5.3 (soft-mask images, Matte)"], pdf)
    # inline images
    body = ("q 40 0 0 30 10 10 cm BI /W 2 /H 2 /CS /RGB /BPC 8 /F /AHx ID ff0000 00ff00 0000ff ffffff> EI Q\n"
            "q 40 0 0 30 60 10 cm BI /W 4 /H 1 /CS /G /BPC 8 /F [/AHx] ID 00 40 80 ff> EI Q\n"
            "q 40 0 0 30 110 10 cm BI /Width 2 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 ID \x00\xff EI Q\n"
            "q 40 0 0 30 10 50 cm BI /W 2 /H 1 /CS [/I /RGB 1 <ff0000 0000ff>] /BPC 1 /D [1 0] ID \x40 EI Q\n"
            "q 40 0 0 30 60 50 cm BI /W 4 /H 1 /CS /CMYK /BPC 8 /F /RL ID \x03\x00\x33\x66\xff\x80 EI Q\n"
            "q 40 0 0 30 110 50 cm BI /W 2 /H 1 /CS /G /BPC 8 /F /A85 ID !!*-'~> EI Q\n"
            "q 40 0 0 30 10 90 cm BI /W 2 /H 1 /CS /G /BPC 8 ID EI\x00 EI Q\n"
            "0 1 0 rg 10 130 20 20 re f\n")
    pdf = Pdf(body.encode("latin-1"))
    add("image/inline", "interpret.image.inline", [f"{S32} 8.9.7 (inline images), Table 91 (abbreviations)"], pdf, mask=None)
    # an XObject through a form and two uses, dict printing with references
    pdf = Pdf()
    i1 = img(pdf, 2, 1, "/DeviceGray", 8, bytes([0, 255]), "/Intent /Perceptual /Interpolate true /Name /Im1 /Extra [1 2.5 (x) /N << /K 1 >>]")
    form = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 100 100] /Resources << /XObject << /I {i1} 0 R >> >>", "q 50 0 0 50 0 0 cm /I Do Q")
    pdf.content = f"q 1 0 0 1 20 20 cm /F Do Q q 30 0 0 30 100 100 cm /Missing Do Q\n".encode()
    pdf.resources = f"/XObject << /F {form} 0 R >>"
    add("image/in-form", "interpret.image.xobject", [f"{S32} 8.9.5.1 (image dictionary entries), 8.10 (forms)"], pdf)
    # decoders: no decoder registered; a fixed test decoder
    for codec, filt in (("DCTDecode", "DCT"), ("JPXDecode", "JPX"), ("JBIG2Decode", "JBIG2")):
        pdf = Pdf()
        data = img(pdf, 2, 2, "/DeviceRGB", 8, b"\xff\xd8not really a codestream", f"/Filter /{codec}")
        pdf.content = place(["X"], 1).encode()
        pdf.resources = f"/XObject << /X {data} 0 R >>"
        add(f"image/no-decoder-{filt.lower()}", ["interpret.image.decoders", "interpret.image.encoded"],
            ["with no decoder registered the device gets the encoded image and a diagnostic (the display-list format, Images)"], pdf,
            expect_extra={"diagnostics_min": 1}, isolate=True)
    dec = lambda f, **k: dict({"filter": f, "width": 2, "height": 2, "components": 3, "bits": 8, "samples": "ff000000ff000000ff112233"}, **k)
    pdf = Pdf()
    d1 = img(pdf, 2, 2, "/DeviceRGB", 8, b"jpeg", "/Filter /DCTDecode")
    d2 = img(pdf, 2, 2, "/DeviceRGB", 8, b"jpeg", "/Filter /DCTDecode /Decode [1 0 1 0 1 0]")
    d4 = img(pdf, 2, 2, "/DeviceGray", 8, b"jpx", "/Filter [/FlateDecode /JPXDecode]")
    pdf.content = place(["A", "B"]).encode()
    pdf.resources = f"/XObject << /A {d1} 0 R /B {d2} 0 R >>"
    add("image/fixed-decoder-dct", ["interpret.image.decoders", "interpret.image.decode"],
        [f"{S32} 7.4.8 (DCTDecode), 8.9.5.2 (/Decode applies to decoded samples)"], pdf,
        args={"decoders": [dec("DCTDecode")]}, requires=["interpret:decoders"], isolate=True)


def shadings(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    fn = "<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 0 1] /N 1 >>"
    gfn = "<< /FunctionType 2 /Domain [0 1] /C0 [0] /C1 [1] /N 1 >>"
    sh = {
        "A1": f"<< /ShadingType 2 /ColorSpace /DeviceRGB /Coords [10 0 90 0] /Function {fn} >>",
        "A2": f"<< /ShadingType 2 /ColorSpace /DeviceRGB /Coords [10 0 90 0] /Domain [0.25 0.75] /Extend [true true] /Function {fn} /BBox [0 0 100 50] /Background [0 1 0] /AntiAlias true >>",
        "A3": f"<< /ShadingType 2 /ColorSpace /DeviceGray /Coords [0 0 0 100] /Function [{gfn} {gfn} {gfn}] >>".replace("DeviceGray", "DeviceRGB"),
        "R1": f"<< /ShadingType 3 /ColorSpace /DeviceGray /Coords [50 50 0 50 50 40] /Function {gfn} >>",
        "R2": f"<< /ShadingType 3 /ColorSpace /DeviceCMYK /Coords [30 50 10 70 50 30] /Extend [false true] /Function << /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 0.5 0 0.2] /N 1 >> >>",
        "R3": f"<< /ShadingType 3 /ColorSpace [/Separation /Spot /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [1 0 0] /N 1 >>] /Coords [50 50 5 60 50 25] /Function {gfn} /Background [0.5] >>",
        "F1": "<< /ShadingType 1 /ColorSpace /DeviceRGB /Domain [0 1 0 1] /Matrix [100 0 0 100 0 0] /Function << /FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1] /Length 0 >> >>",
    }
    pdf = Pdf()
    f4 = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1]", "{ 2 copy add 2 div }")
    sh["F1"] = f"<< /ShadingType 1 /ColorSpace /DeviceRGB /Domain [0 1 0 1] /Matrix [100 0 0 100 0 0] /Function {f4} 0 R >>"
    sh["F2"] = f"<< /ShadingType 1 /ColorSpace /DeviceRGB /Domain [0 2 0 4] /Matrix [1 0 0 1 20 20] /Function {f4} 0 R /BBox [0 0 90 90] >>"
    names = list(sh)
    pdf.content = "".join(f"q 1 0 0 1 {10 + 0 * i} 0 cm /{n} sh Q\n" for i, n in enumerate(names)).encode()
    pdf.resources = "/Shading << " + " ".join(f"/{n} {v}" for n, v in sh.items()) + " >>"
    for n in names:
        pass
    add("shading/types-1-3", ["interpret.shading.functionbased", "interpret.shading.axial", "interpret.shading.radial", "interpret.shading.options", "interpret.shading.paint"],
        [f"{S32} 8.7.4.5.2 to 8.7.4.5.4 (function-based, axial and radial shadings), 8.7.4.3 (shading dictionaries)"], pdf)
    # meshes
    def vtx(flag, x, y, rgb, bpf=True):
        return (bytes([flag]) if bpf else b"") + struct.pack(">HH", x, y) + bytes(rgb)
    ffs = b"".join([vtx(0, 0, 0, (255, 0, 0)), vtx(0, 65535, 0, (0, 255, 0)), vtx(0, 0, 65535, (0, 0, 255)), vtx(1, 65535, 65535, (255, 255, 0)), vtx(2, 30000, 60000, (0, 255, 255)),
                    vtx(0, 100, 100, (1, 2, 3)), vtx(0, 200, 100, (1, 2, 3)), vtx(0, 100, 200, (1, 2, 3))])
    lat = b"".join(vtx(0, x, y, (c, 255 - c, 0), bpf=False) for y, row in ((0, 0), (30000, 1), (65535, 2)) for x, c in ((0, 0), (30000, 100), (65535, 200)))
    dec = "/Decode [0 100 0 100 0 1 0 1 0 1] /BitsPerCoordinate 16 /BitsPerComponent 8"
    pdf = Pdf()
    s4 = pdf.stream(f"ShadingType 4 /ColorSpace /DeviceRGB {dec} /BitsPerFlag 8", ffs)
    s5 = pdf.stream(f"ShadingType 5 /ColorSpace /DeviceRGB {dec} /VerticesPerRow 3", lat)
    s4f = pdf.stream(f"ShadingType 4 /ColorSpace /DeviceGray /Decode [0 100 0 100 0 1] /BitsPerCoordinate 16 /BitsPerComponent 8 /BitsPerFlag 8 /Function {gfn}",
                     b"".join([bytes([0]) + struct.pack(">HH", 0, 0) + b"\x00", bytes([0]) + struct.pack(">HH", 65535, 0) + b"\xff", bytes([0]) + struct.pack(">HH", 0, 65535) + b"\x80"]))
    def patch(flag, npts, ncol, seed):
        pts = b"".join(struct.pack(">HH", (seed * 997 + i * 5000) % 65536, (seed * 389 + i * 3000) % 65536) for i in range(npts))
        return bytes([flag]) + pts + bytes((seed * 40 + k) % 256 for k in range(ncol * 3))
    s6 = pdf.stream(f"ShadingType 6 /ColorSpace /DeviceRGB {dec} /BitsPerFlag 8", patch(0, 12, 4, 1) + patch(0, 12, 4, 2) + patch(1, 8, 2, 3))
    s7 = pdf.stream(f"ShadingType 7 /ColorSpace /DeviceRGB {dec} /BitsPerFlag 8", patch(0, 16, 4, 1))
    pdf.content = b"/S4 sh /S5 sh /S4F sh /S6 sh /S7 sh\n"
    pdf.resources = f"/Shading << /S4 {s4} 0 R /S5 {s5} 0 R /S4F {s4f} 0 R /S6 {s6} 0 R /S7 {s7} 0 R >>"
    add("shading/meshes", "interpret.shading.mesh", [f"{S32} 8.7.4.5.5 to 8.7.4.5.8 (types 4 to 7: free-form, lattice, Coons and tensor patches)"], pdf, mask=["mesh_hash", "mesh_div"])


def patterns(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    pdf = Pdf()
    p1 = pdf.stream("Type /Pattern /PatternType 1 /PaintType 1 /TilingType 1 /BBox [0 0 10 10] /XStep 10 /YStep 10 /Resources << >>", "1 0 0 rg 0 0 5 5 re f 0 0 1 RG 0.5 w 5 5 5 5 re S")
    p2 = pdf.stream("Type /Pattern /PatternType 1 /PaintType 2 /TilingType 2 /BBox [-2 -2 8 8] /XStep 12 /YStep 14 /Matrix [1 0 0 1 3 4] /Resources << >>", "1 0 0 rg 0 0 5 5 re f 0 1 0 RG 2 2 m 6 6 l S")
    p3 = pdf.stream("Type /Pattern /PatternType 1 /PaintType 1 /TilingType 3 /BBox [0 0 20 20] /XStep 25 /YStep -25 /Matrix [0.5 0 0 0.5 0 0] /Resources << /Pattern << /Q 6 0 R >> /Font << /F << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >> >>",
                    "0 g BT /F 8 Tf 2 2 Td (x) Tj ET 0.5 g 10 10 8 8 re f")
    sp = pdf.add(f"<< /PatternType 2 /Shading << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [0 0 100 0] /Function << /FunctionType 2 /Domain [0 1] /C0 [1 1 0] /C1 [0 1 1] /N 1 >> /Extend [true true] >> /Matrix [1 0 0 1 20 0] >>")
    pdf.content = ("/Pattern cs /P1 scn 10 10 80 40 re f /Cs cs 0 0.5 0 /P2 scn 100 10 80 40 re f 0.5 0 0 /P2 scn 100 60 80 40 re f\n"
                   "/Pattern cs /P3 scn 10 60 80 40 re f /Pattern CS /P1 SCN 6 w 10 110 80 40 re S /Pattern cs /SP scn 100 110 80 40 re f\n"
                   "/Pattern cs /P1 scn BT /F1 40 Tf 10 160 Td (AB) Tj ET /Cs cs 1 0 0 /P2 scn 0 0 5 5 re f\n").encode()
    pdf.resources = (f"/Pattern << /P1 {p1} 0 R /P2 {p2} 0 R /P3 {p3} 0 R /SP {sp} 0 R >> /ColorSpace << /Cs [/Pattern /DeviceRGB] >> "
                     "/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>")
    add("pattern/tiling-and-shading", ["interpret.pattern.tiling", "interpret.color.pattern", "interpret.shading.paint"],
        [f"{S32} 8.7.3 (tiling patterns), 8.7.4.2 (shading patterns), 8.7.3.3 (uncoloured patterns)"], pdf, mask=["glyph_ids"])
    # a pattern inside a form: the matrix maps to the form's space
    pdf = Pdf()
    p1 = pdf.stream("Type /Pattern /PatternType 1 /PaintType 1 /TilingType 1 /BBox [0 0 10 10] /XStep 10 /YStep 10 /Resources << >>", "0 0 1 rg 0 0 5 5 re f")
    fm = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 100 100] /Matrix [0.5 0 0 0.5 50 50] /Resources << /Pattern << /P {p1} 0 R >> >>", "/Pattern cs /P scn 0 0 100 100 re f")
    pdf.content = b"q 2 0 0 2 0 0 cm /Fm Do Q\n"
    pdf.resources = f"/XObject << /Fm {fm} 0 R >>"
    add("pattern/in-form", "interpret.pattern.tiling", [f"{S32} 8.7.3.1 (the pattern matrix maps pattern space to the default space of the pattern's parent content stream)"], pdf)


def annots(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    pdf = Pdf("0.9 g 0 0 200 200 re f\n")
    n1 = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 50]", "1 0 0 rg 0 0 100 50 re f 0 g 10 10 80 30 re S")
    n2 = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 10 10] /Matrix [0 1 -1 0 0 0]", "0 0 1 rg 0 0 10 5 re f")
    off = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 10 10]", "0 g 0 0 10 10 re f")
    on = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 10 10]", "0 1 0 rg 0 0 10 10 re f")
    ocg = pdf.add("<< /Type /OCG /Name (Notes) >>")
    a = lambda sub, rect, extra: f"<< /Type /Annot /Subtype /{sub} /Rect [{rect}] {extra} >>"
    annots_ = [a("Stamp", "10 10 110 60", f"/F 4 /AP << /N {n1} 0 R >>"),
               a("Stamp", "120 10 160 50", f"/F 0 /AP << /N {n2} 0 R >>"),
               a("Stamp", "10 70 30 90", f"/F 2 /AP << /N {n1} 0 R >>"),
               a("Stamp", "40 70 60 90", f"/F 32 /AP << /N {n1} 0 R >>"),
               a("Stamp", "70 70 90 90", f"/F 0 /AP << /N {n1} 0 R >> /OC {ocg} 0 R"),
               a("Widget", "100 70 120 90", f"/F 4 /AS /On /AP << /N << /On {on} 0 R /Off {off} 0 R >> >>"),
               a("Widget", "130 70 150 90", f"/F 4 /AS /Off /AP << /N << /On {on} 0 R /Off {off} 0 R >> >>"),
               a("Link", "160 70 190 90", "/F 4 /Border [0 0 1]"),
               a("Stamp", "10 100 60 150", f"/F 4 /AP << /N {n1} 0 R >> /Name /X")]
    arr = pdf.add("[" + " ".join(annots_) + "]")
    pdf.page_extra = f"/Annots {arr} 0 R"
    pdf.catalog_extra = f"/OCProperties << /OCGs [{ocg} 0 R] /D << /OFF [{ocg} 0 R] >> >>"
    for mode in ("view", "print", "none"):
        add(f"annotation/mode-{mode}", "interpret.option.annotations", [f"{S32} 12.5.5 (appearance streams), 12.5.3 (annotation flags: Hidden, NoView, Print)"], pdf, args={"options": {"annotations": mode}})
    add("annotation/mode-view-show-layer", "interpret.option.annotations", [f"{S32} 12.5.2 (OC entry of annotations), 8.11"], pdf,
        args={"options": {"oc_override": {"show": ["Notes"]}}}, requires=["interpret:ocoverride"])
    # generated appearances: the structure is judged (annotation brackets, rectangles, flags), not the generated art
    pdf = Pdf("0.9 g 0 0 200 200 re f\n")
    b = lambda sub, rect, extra: f"<< /Type /Annot /Subtype /{sub} /Rect [{rect}] /F 4 {extra} >>"
    arr = pdf.add("[" + " ".join([b("Square", "10 10 80 60", "/C [1 0 0] /IC [1 1 0] /BS << /W 3 >>"),
                                  b("Circle", "100 10 190 60", "/C [0 0 1] /CA 0.5"),
                                  b("Highlight", "10 80 100 100", "/C [1 1 0] /QuadPoints [10 100 100 100 10 80 100 80]"),
                                  b("Line", "110 80 190 120", "/L [115 85 185 115] /C [0 0.5 0] /LE [/None /OpenArrow]"),
                                  b("Ink", "10 110 80 150", "/InkList [[12 112 40 148 78 112]] /C [0 0 0]"),
                                  b("Stamp", "100 130 150 150", "/Name /Draft")]) + "]")
    pdf.page_extra = f"/Annots {arr} 0 R"
    add("annotation/generated-markup", ["interpret.appearance.generated", "interpret.option.appearances"],
        ["docs/appearance-generation.md (Markup): missing normal appearances are generated for the listed subtypes; others draw nothing"], pdf,
        mask=["annot_content"], expect_extra={"diagnostics_min": 1})
    add("annotation/generated-off", "interpret.option.appearances", ["GenerateAppearances = false: such annotations draw nothing"], pdf,
        args={"options": {"generate_appearances": False}}, mask=["annot_content"], expect_extra={"annot_empty": True})
    # widgets under NeedAppearances
    pdf = Pdf("0.9 g 0 0 200 200 re f\n")
    stored = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 20]", "0.5 g 0 0 100 20 re f")
    ck = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 20 20]", "1 0 0 rg 0 0 20 20 re f")
    tx = pdf.add(f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (t) /V (Hello) /DA (/Helv 12 Tf 0 g) /Rect [10 10 110 30] /F 4 /AP << /N {stored} 0 R >> >>")
    cb = pdf.add(f"<< /Type /Annot /Subtype /Widget /FT /Btn /T (c) /V /Yes /AS /Yes /Rect [10 50 30 70] /F 4 /AP << /N << /Yes {ck} 0 R >> >> >>")
    arr = pdf.add(f"[{tx} 0 R {cb} 0 R]")
    pdf.page_extra = f"/Annots {arr} 0 R"
    pdf.catalog_extra = f"/AcroForm << /Fields [{tx} 0 R {cb} 0 R] /NeedAppearances true /DA (/Helv 0 Tf 0 g) /DR << /Font << /Helv << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>"
    add("annotation/need-appearances", "interpret.appearance.needappearances", [f"{S32} 12.7.3 (NeedAppearances), docs/appearance-generation.md (Widgets)"], pdf,
        mask=["annot_content_first"], expect_extra={"diagnostics_min": 1})


def decoders_more(m) -> None:
    Pdf, add = m.Pdf, m.add
    pdf = Pdf()
    d3 = img(pdf, 2, 1, "/DeviceCMYK", 8, b"jpeg", "/Filter /DCTDecode")
    d4 = img(pdf, 2, 1, "/DeviceCMYK", 8, b"jpeg", "/Filter /DCTDecode /Decode [1 0 1 0 1 0 1 0]")
    pdf.content = place(["A", "B"]).encode()
    pdf.resources = f"/XObject << /A {d3} 0 R /B {d4} 0 R >>"
    add("image/fixed-decoder-cmyk", ["interpret.image.decoders", "interpret.image.decode"],
        [f"{S32} 7.4.8, 8.9.5.2: the decoder returns the components as stored; /Decode alone inverts (docs: decoder contract)"], pdf,
        args={"decoders": [{"filter": "DCTDecode", "width": 2, "height": 1, "components": 4, "bits": 8, "samples": "00336699ff804020", "adobe_transform": 2}]},
        requires=["interpret:decoders"], isolate=True)
