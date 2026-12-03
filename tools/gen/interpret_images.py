"""Interpretation cases: images, one case per sample depth, colour space, Decode form, mask kind and soft-mask form (ISO 32000-2 8.9, 11.6.5).

The earlier image cases put several images on one page. Here each depth, Decode array, mask and soft-mask form has its own page.
The finished-image hash covers 8-bit samples, so sixteen-bit samples are written as 257 x an 8-bit value (high byte equal to low byte):
reading the high byte and scaling the full 16 bits then give the same 8-bit sample.
"""

from __future__ import annotations

S32 = "ISO 32000-2"
PLACE = "q 100 0 0 80 20 60 cm /I Do Q\n"


def pack(rows, bpc: int) -> bytes:
    """Rows of sample values packed at `bpc` bits, each row padded to a whole byte (8.9.3)."""
    out = bytearray()
    for row in rows:
        acc = nb = 0
        for v in row:
            acc = (acc << bpc) | v
            nb += bpc
            while nb >= 8:
                out.append((acc >> (nb - 8)) & 0xFF)
                nb -= 8
        if nb:
            out.append((acc << (8 - nb)) & 0xFF)
    return bytes(out)


def grid(w: int, h: int, n: int, bpc: int, seed: int = 3):
    """h rows of w*n sample values spread over the depth's range; 16 bit values are 257 x a byte."""
    top = (1 << min(bpc, 8)) - 1
    k = seed
    rows = []
    for _ in range(h):
        row = []
        for _ in range(w * n):
            k = (k * 5 + 7) % 257
            v = k % (top + 1)
            row.append(v * 257 if bpc == 16 else v)
        rows.append(row)
    return rows


def build(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S

    def one(cid, rows_, refs, w, h, cs, bpc, data, extra="", res_extra="", setup=None, content=PLACE, **kw):
        pdf = Pdf()
        if setup:
            setup(pdf)
        xo = pdf.stream(f"Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace {cs} /BitsPerComponent {bpc} {extra}", data)
        pdf.content = content.encode("latin-1")
        pdf.resources = f"/XObject << /I {xo} 0 R >> {res_extra}"
        add(f"image/{cid}", rows_, refs, pdf, **kw)

    DEPTH = "interpret.image.data"
    R893 = f"{S32} 8.9.3 (sample representation), 8.9.5 (image dictionaries)"
    # ---- sample depths 1, 2, 4, 8 and 16 in each device space; widths that leave padding bits in each row
    for name, cs, n, w, h in (("gray", "/DeviceGray", 1, 5, 3), ("rgb", "/DeviceRGB", 3, 3, 2), ("cmyk", "/DeviceCMYK", 4, 2, 2)):
        for d in (1, 2, 4, 8, 16):
            rows = grid(w, h, n, d)
            one(f"depth-{name}-{d}", [DEPTH, "interpret.image.xobject"], [R893], w, h, cs, d, pack(rows, d))
    # Indexed at each depth: the sample is an index; out-of-range indexes clamp to hival
    for d, hival in ((1, 1), (2, 3), (4, 9), (8, 5)):
        table = bytes((37 * i + 11) % 256 for i in range(3 * (hival + 1)))
        rows = grid(5, 3, 1, d)
        one(f"depth-indexed-{d}", [DEPTH], [R893, f"{S32} 8.6.6.3 (Indexed: an index above hival clamps)"], 5, 3, f"[/Indexed /DeviceRGB {hival} <{table.hex()}>]", d, pack(rows, d))
    for d in (4, 8, 16):
        rows = grid(2, 2, 3, d)
        one(f"depth-lab-{d}", [DEPTH], [R893, f"{S32} 8.6.5.4 (Lab), 8.9.5.2 (default Decode of Lab: L 0 to 100, a and b over Range)"], 2, 2,
            "[/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>]", d, pack(rows, d))
    one("depth-calrgb-4", [DEPTH], [R893, f"{S32} 8.6.5.3 (CalRGB)"], 2, 2, "[/CalRGB << /WhitePoint [0.9505 1 1.089] /Gamma [2.2 2.2 2.2] >>]", 4, pack(grid(2, 2, 3, 4), 4))
    one("depth-calgray-8", [DEPTH], [R893, f"{S32} 8.6.5.2 (CalGray)"], 3, 1, "[/CalGray << /WhitePoint [0.9505 1 1.089] /Gamma 2.2 >>]", 8, bytes([0, 128, 255]))
    one("depth-separation-4", [DEPTH], [R893, f"{S32} 8.6.6.4 (Separation): the sample is a tint"], 4, 2,
        "[/Separation /Spot /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [0.2 0.4 0.8] /N 1 >>]", 4, pack(grid(4, 2, 1, 4), 4))
    pdf = Pdf()
    fn = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1]", "{ 2 copy add 2 div 3 1 roll exch }")
    xo = pdf.stream(f"Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace [/DeviceN [/A /B] /DeviceRGB {fn} 0 R] /BitsPerComponent 8", bytes([0, 0, 255, 0, 0, 255, 128, 64]))
    pdf.content = PLACE.encode()
    pdf.resources = f"/XObject << /I {xo} 0 R >>"
    add("image/depth-devicen-8", [DEPTH], [R893, f"{S32} 8.6.6.5 (DeviceN): each pixel is two tints"], pdf)
    from gen.interpret_colours import icc_profile
    pdf = Pdf()
    p3 = pdf.stream("N 3 /Alternate /DeviceRGB", icc_profile(b"RGB "))
    xo = pdf.stream(f"Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace [/ICCBased {p3} 0 R] /BitsPerComponent 8", bytes(range(10, 22)))
    pdf.content = PLACE.encode()
    pdf.resources = f"/XObject << /I {xo} 0 R >>"
    add("image/depth-iccbased-8", [DEPTH], [R893, f"{S32} 8.6.5.5 (ICCBased)"], pdf)
    # ---- Decode arrays (8.9.5.2): inverted, partial range, per component
    DEC = "interpret.image.decode"
    RD = f"{S32} 8.9.5.2 (decode arrays)"
    for d in (1, 2, 4, 8, 16):
        rows = grid(5, 3, 1, d, seed=5)
        one(f"decode-gray-{d}-inverted", [DEC], [RD], 5, 3, "/DeviceGray", d, pack(rows, d), "/Decode [1 0]")
    for d in (4, 16):
        one(f"decode-rgb-{d}-inverted", [DEC], [RD], 3, 2, "/DeviceRGB", d, pack(grid(3, 2, 3, d, 9), d), "/Decode [1 0 1 0 1 0]")
    one("decode-cmyk-8-inverted", [DEC], [RD, f"{S32} 8.9.5.2 (for CMYK the inverted array is the usual way to read Adobe files)"], 2, 2, "/DeviceCMYK", 8,
        pack(grid(2, 2, 4, 8, 4), 8), "/Decode [1 0 1 0 1 0 1 0]")
    one("decode-gray-8-partial", [DEC], [RD], 6, 1, "/DeviceGray", 8, bytes([0, 51, 102, 153, 204, 255]), "/Decode [0.25 0.75]")
    one("decode-gray-8-wider-than-range", [DEC], [RD, f"{S32} 8.9.5.2 (results outside the colour space's range are clipped)"], 6, 1, "/DeviceGray", 8,
        bytes([0, 51, 102, 153, 204, 255]), "/Decode [-0.5 1.5]")
    one("decode-rgb-8-per-component", [DEC], [RD], 2, 2, "/DeviceRGB", 8, pack(grid(2, 2, 3, 8, 7), 8), "/Decode [1 0 0 1 0.2 0.8]")
    one("decode-indexed-2-inverted", [DEC], [RD, f"{S32} 8.9.5.2 (Indexed: the default Decode is 0 to 2^n - 1)"], 4, 1, "[/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff 102030>]", 2,
        pack([[0, 1, 2, 3]], 2), "/Decode [3 0]")
    one("decode-indexed-4-halved", [DEC], [RD], 4, 1, "[/Indexed /DeviceGray 7 <00 20 40 60 80 a0 c0 e0>]", 4, pack([[0, 4, 8, 15]], 4), "/Decode [0 7]")
    one("decode-lab-8", [DEC], [RD, f"{S32} 8.9.5.2 (Lab: the Decode array maps onto the space's own ranges)"], 2, 1,
        "[/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>]", 8, bytes([0, 128, 255, 255, 0, 128]), "/Decode [0 100 100 -100 -100 100]")
    one("decode-separation-8-inverted", [DEC], [RD], 4, 1, "[/Separation /Spot /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [0.2 0.4 0.8] /N 1 >>]", 8,
        bytes([0, 85, 170, 255]), "/Decode [1 0]")
    one("decode-identity-explicit", [DEC], [RD], 4, 1, "/DeviceGray", 8, bytes([0, 85, 170, 255]), "/Decode [0 1]")

    # ---- stencil masks (8.9.6.2)
    ST = "interpret.image.stencil"
    RM = f"{S32} 8.9.6.2 (stencil masking)"

    def stencil(cid, refs, w, h, data, extra="", fill="0.2 0.4 0.8 rg"):
        pdf = Pdf()
        xo = pdf.stream(f"Type /XObject /Subtype /Image /Width {w} /Height {h} /ImageMask true {extra}", data)
        pdf.content = (fill + " " + PLACE).encode()
        pdf.resources = f"/XObject << /I {xo} 0 R >>"
        add(f"image/{cid}", ST, [RM] + refs, pdf)

    stencil("stencil-default-decode", [f"{S32} 8.9.6.2 (sample 0 paints with the default Decode [0 1])"], 8, 2, bytes([0xA5, 0x3C]), "/BitsPerComponent 1")
    stencil("stencil-inverted-decode", [f"{S32} 8.9.6.2 (Decode [1 0]: sample 1 paints)"], 8, 2, bytes([0xA5, 0x3C]), "/BitsPerComponent 1 /Decode [1 0]")
    stencil("stencil-row-padding", [f"{S32} 8.9.3 (rows are padded to a byte)"], 13, 3, bytes([0xAA, 0xA8, 0x55, 0x50, 0xF0, 0x00]), "/BitsPerComponent 1")
    stencil("stencil-bpc-absent", [f"{S32} 8.9.6.2 (BitsPerComponent defaults to 1 for a stencil)"], 8, 1, bytes([0x0F]))
    stencil("stencil-1x1", [], 1, 1, bytes([0x00]), "/BitsPerComponent 1")
    pdf = Pdf()
    p1 = pdf.stream("Type /Pattern /PatternType 1 /PaintType 1 /TilingType 1 /BBox [0 0 10 10] /XStep 10 /YStep 10 /Resources << >>", "1 0 0 rg 0 0 5 5 re f")
    xo = pdf.stream("Type /XObject /Subtype /Image /Width 8 /Height 2 /ImageMask true /BitsPerComponent 1", bytes([0xA5, 0x3C]))
    pdf.content = ("/Pattern cs /P1 scn " + PLACE).encode()
    pdf.resources = f"/XObject << /I {xo} 0 R >> /Pattern << /P1 {p1} 0 R >>"
    add("image/stencil-pattern-fill", ST, [RM, f"{S32} 8.9.6.2 (a stencil is painted in the current colour, a pattern included)"], pdf)
    pdf = Pdf(("0.5 g q 100 0 0 80 20 60 cm BI /W 8 /H 2 /IM true /D [1 0] /BPC 1 ID \xa5\x3c EI Q\n").encode("latin-1"))
    add("image/stencil-inline-inverted", ST, [RM, f"{S32} 8.9.7 (inline images)"], pdf)

    # ---- colour-key masks (8.9.6.4): the ranges apply to the raw sample values, before Decode
    CK = "interpret.image.colorkey"
    RK = f"{S32} 8.9.6.4 (colour key masking)"
    one("colorkey-gray-8", [CK], [RK], 5, 1, "/DeviceGray", 8, bytes([0, 100, 150, 200, 255]), "/Mask [90 160]")
    one("colorkey-gray-4", [CK], [RK], 5, 1, "/DeviceGray", 4, pack([[0, 3, 7, 12, 15]], 4), "/Mask [3 7]")
    one("colorkey-gray-1", [CK], [RK], 8, 1, "/DeviceGray", 1, bytes([0xA5]), "/Mask [0 0]")
    one("colorkey-gray-16", [CK], [RK], 4, 1, "/DeviceGray", 16, pack([[0, 0x3333, 0x8080, 0xFFFF]], 16), "/Mask [8000 40000]")
    one("colorkey-rgb-8", [CK], [RK], 2, 2, "/DeviceRGB", 8, bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255]), "/Mask [250 255 0 5 0 5]")
    one("colorkey-rgb-4", [CK], [RK], 3, 1, "/DeviceRGB", 4, pack([[15, 0, 0, 0, 15, 0, 8, 8, 8]], 4), "/Mask [14 15 0 1 0 1]")
    one("colorkey-cmyk-8", [CK], [RK], 3, 1, "/DeviceCMYK", 8, bytes([0, 0, 0, 255, 255, 0, 0, 0, 10, 20, 30, 40]), "/Mask [0 0 0 0 0 0 255 255]")
    one("colorkey-indexed-2", [CK], [RK, f"{S32} 8.9.6.4 (for an Indexed image the range is of index values)"], 4, 1, "[/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff 102030>]", 2,
        pack([[0, 1, 2, 3]], 2), "/Mask [1 2]")
    one("colorkey-before-decode", [CK], [RK, f"{S32} 8.9.6.4 (the sample values compared are those before Decode)"], 4, 1, "/DeviceGray", 8, bytes([0, 100, 200, 255]),
        "/Mask [0 100] /Decode [1 0]")
    one("colorkey-single-value", [CK], [RK], 4, 1, "/DeviceGray", 8, bytes([0, 100, 100, 255]), "/Mask [100 100]")
    one("colorkey-no-match", [CK], [RK], 4, 1, "/DeviceGray", 8, bytes([0, 100, 100, 255]), "/Mask [101 150]")

    # ---- explicit masks (8.9.6.3)
    EM = "interpret.image.smask"
    RE = f"{S32} 8.9.6.3 (explicit masking)"

    def explicit(cid, refs, mw, mh, mdata, mextra=""):
        pdf = Pdf()
        mk = pdf.stream(f"Type /XObject /Subtype /Image /Width {mw} /Height {mh} /ImageMask true /BitsPerComponent 1 {mextra}", mdata)
        xo = pdf.stream(f"Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Mask {mk} 0 R",
                        bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0]))
        pdf.content = PLACE.encode()
        pdf.resources = f"/XObject << /I {xo} 0 R >>"
        add(f"image/{cid}", [EM, ST], [RE] + refs, pdf)

    explicit("mask-explicit-default", [f"{S32} 8.9.6.3 (mask sample 1 = masked out with the default Decode)"], 4, 4, bytes([0xA0, 0x50, 0xA0, 0x50]))
    explicit("mask-explicit-inverted", [f"{S32} 8.9.6.3 (Decode [1 0] on the mask)"], 4, 4, bytes([0xA0, 0x50, 0xA0, 0x50]), "/Decode [1 0]")
    explicit("mask-explicit-same-size", [f"{S32} 8.9.6.3 (the mask may have the image's own size)"], 2, 2, bytes([0x80, 0x40]))
    explicit("mask-explicit-larger", [f"{S32} 8.9.6.3 (the mask may be of a higher resolution)"], 8, 8, bytes([0xF0, 0xF0, 0xF0, 0xF0, 0x0F, 0x0F, 0x0F, 0x0F]))
    explicit("mask-explicit-row-padding", [f"{S32} 8.9.3 (rows are padded to a byte)"], 3, 3, bytes([0xA0, 0x40, 0xE0]))

    # ---- soft-mask images (11.6.5.3)
    SM = "interpret.image.smask"
    RSM = f"{S32} 11.6.5.3 (soft-mask images)"

    def smask(cid, refs, w, h, cs, data, sw, sh, sbpc, sdata, sextra="", extra="", setup=None):
        pdf = Pdf()
        sm = pdf.stream(f"Type /XObject /Subtype /Image /Width {sw} /Height {sh} /ColorSpace /DeviceGray /BitsPerComponent {sbpc} {sextra}", sdata)
        xo = pdf.stream(f"Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace {cs} /BitsPerComponent 8 /SMask {sm} 0 R {extra}", data)
        pdf.content = PLACE.encode()
        pdf.resources = f"/XObject << /I {xo} 0 R >>"
        add(f"image/{cid}", [SM, "interpret.image.data"], [RSM] + refs, pdf)

    rgb4 = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 200, 100, 50])
    smask("smask-same-size", [], 2, 2, "/DeviceRGB", rgb4, 2, 2, 8, bytes([0, 85, 170, 255]))
    smask("smask-larger", [f"{S32} 11.6.5.3 (the soft mask may have its own size)"], 2, 2, "/DeviceRGB", rgb4, 4, 4, 8, bytes(range(0, 256, 16)))
    smask("smask-smaller", [f"{S32} 11.6.5.3 (the soft mask may have its own size)"], 4, 2, "/DeviceGray", bytes(range(0, 256, 32)), 2, 1, 8, bytes([64, 192]))
    for d in (1, 2, 4, 16):
        smask(f"smask-depth-{d}", [f"{S32} 8.9.5 (a soft-mask image's samples may have any depth)"], 2, 2, "/DeviceRGB", rgb4, 2, 2, d, pack(grid(2, 2, 1, d, 11), d))
    smask("smask-inverted-decode", [f"{S32} 11.6.5.3 (Decode applies to the mask)"], 2, 2, "/DeviceRGB", rgb4, 2, 2, 8, bytes([0, 85, 170, 255]), "/Decode [1 0]")
    smask("smask-partial-decode", [f"{S32} 11.6.5.3 (Decode applies to the mask)"], 2, 2, "/DeviceRGB", rgb4, 2, 2, 8, bytes([0, 85, 170, 255]), "/Decode [0.2 0.6]")
    smask("smask-on-gray", [], 4, 1, "/DeviceGray", bytes([0, 85, 170, 255]), 4, 1, 8, bytes([255, 170, 85, 0]))
    smask("smask-on-indexed", [f"{S32} 11.6.5.3 (an Indexed image may carry a soft mask)"], 4, 1, "[/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff 102030>]", bytes([0, 1, 2, 3]), 4, 1, 8,
          bytes([255, 170, 85, 0]))
    smask("smask-on-cmyk", [], 2, 1, "/DeviceCMYK", bytes([0, 0, 0, 255, 255, 0, 0, 0]), 2, 1, 8, bytes([255, 85]))
    smask("smask-overrides-colour-key", [f"{S32} 8.9.5.1 (SMask overrides the image's Mask entry)"], 2, 2, "/DeviceRGB", rgb4, 2, 2, 8, bytes([0, 85, 170, 255]), extra="/Mask [0 255 0 255 0 255]")

    # ---- Matte (11.6.5.3): the image data is preblended; the finished image is the original colours
    def matte(cid, refs, cs, w, data, mt, alpha):
        smask(cid, [f"{S32} 11.6.5.3 (preblending c' = m + alpha (c - m); the reader inverts it)"] + refs, w, 1, cs, data, w, 1, 8, bytes(alpha), f"/Matte [{mt}]")

    matte("smask-matte-black-gray", [], "/DeviceGray", 4, bytes([10, 20, 30, 40]), "0", [51, 51, 51, 51])
    matte("smask-matte-black-rgb", [], "/DeviceRGB", 2, bytes([10, 20, 30, 20, 40, 60]), "0 0 0", [51, 85])
    matte("smask-matte-white-rgb", [], "/DeviceRGB", 2, bytes([245, 235, 225, 235, 215, 195]), "1 1 1", [51, 85])
    matte("smask-matte-colour", [], "/DeviceRGB", 2, bytes([60, 70, 80, 70, 80, 90]), "0.2 0.4 0.6", [255, 255])
    matte("smask-matte-opaque", [], "/DeviceRGB", 2, bytes([60, 70, 80, 70, 80, 90]), "0.2 0.2 0.2", [255, 255])
    matte("smask-matte-cmyk", [], "/DeviceCMYK", 1, bytes([10, 20, 30, 40]), "0 0 0 0", [51])

    # ---- SMaskInData (8.9.5.1): the alpha channel a JPEG 2000 codestream carries
    SD = "interpret.image.smaskindata"

    def sdata(cid, refs, v, samples, has_alpha=True, extra=""):
        pdf = Pdf()
        entry = f"/SMaskInData {v}" if v is not None else ""
        xo = pdf.stream(f"Type /XObject /Subtype /Image /Width 2 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /JPXDecode {entry} {extra}", b"jpx")
        pdf.content = PLACE.encode()
        pdf.resources = f"/XObject << /I {xo} 0 R >>"
        add(f"image/{cid}", SD, [f"{S32} 8.9.5.1 (SMaskInData), 7.4.9 (JPXDecode)"] + refs, pdf,
            args={"decoders": [{"filter": "JPXDecode", "width": 2, "height": 1, "components": 3, "has_alpha": has_alpha, "samples": samples}]},
            requires=["interpret:decoders"], isolate=True)

    sdata("smaskindata-0", ["0: the codestream's soft-mask information is ignored"], 0, "ff000080 00ff00ff")
    sdata("smaskindata-1", ["1: the codestream's opacity channel is the soft mask"], 1, "ff000080 00ff00ff")
    sdata("smaskindata-2", ["2: the colour channels are preblended; the opacity channel is the soft mask"], 2, "ff000080 00ff00ff")
    sdata("smaskindata-absent", ["absent: the same as 0"], None, "ff000080 00ff00ff")
    sdata("smaskindata-1-no-alpha-channel", ["1 on a codestream with no opacity channel: nothing to mask"], 1, "ff0000 00ff00", has_alpha=False)

    # ---- inline images (8.9.7)
    IN = "interpret.image.inline"
    RIN = f"{S32} 8.9.7 (inline images), Table 91 (abbreviations)"
    S("image/inline-gray-4-inverted", IN, [RIN], "q 100 0 0 80 20 60 cm BI /W 4 /H 1 /CS /G /BPC 4 /D [1 0] ID \x03\x7f EI Q\n")
    S("image/inline-rgb-hex-flate-chain", IN, [RIN, f"{S32} 7.4.1 (filter chains)"],
      "q 100 0 0 80 20 60 cm BI /W 2 /H 1 /CS /RGB /BPC 8 /F [/AHx] ID ff0000 0000ff > EI Q\n")
    S("image/inline-indexed-array", IN, [RIN],
      "q 100 0 0 80 20 60 cm BI /W 4 /H 1 /CS [/I /RGB 3 <ff0000 00ff00 0000ff 102030>] /BPC 2 ID \x1b EI Q\n")
    S("image/inline-colourspace-resource", IN, [RIN, f"{S32} 8.9.7 (a colour space name other than the device names is looked up in the ColorSpace resources)"],
      "q 100 0 0 80 20 60 cm BI /W 2 /H 1 /CS /Cs1 /BPC 8 ID \x00\xff EI Q\n", "/ColorSpace << /Cs1 [/Indexed /DeviceRGB 1 <ff8000 0080ff>] >>")
    S("image/inline-cmyk-8", IN, [RIN], "q 100 0 0 80 20 60 cm BI /W 2 /H 1 /CS /CMYK /BPC 8 ID \x00\x33\x66\xff\xff\x00\x00\x11 EI Q\n")
    S("image/inline-full-names", IN, [RIN, f"{S32} 8.9.7 (the unabbreviated keys are accepted too)"],
      "q 100 0 0 80 20 60 cm BI /Width 2 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 ID \x00\xff EI Q\n")
