"""Interpretation cases: one case per colour-space edge form (ISO 32000-2 8.6).

The earlier colour cases put each family on one page. Here Indexed, Separation, DeviceN, ICCBased, Lab and the Cal spaces each
get a case per form, so a library that mishandles one form fails exactly that case. The recorder computes every expectation.
"""

from __future__ import annotations

import struct

S32 = "ISO 32000-2"


def icc_profile(space: bytes) -> bytes:
    """A small profile whose header is valid (ICC.1:2010 7.2): size, 'acsp', colour space; the tags are a description and a notice."""
    tags_ = [(b"desc", b"desc" + b"\0" * 4 + struct.pack(">I", 5) + b"kit\0\0" + b"\0" * 20), (b"cprt", b"text\0\0\0\0CC0\0")]
    body = b""
    table = b""
    off = 128 + 4 + 12 * len(tags_)
    for sig, data in tags_:
        data = data + b"\0" * (-len(data) % 4)
        table += sig + struct.pack(">II", off + len(body), len(data))
        body += data
    size = off + len(body)
    hdr = struct.pack(">I4sI4s4s4s", size, b"none", 0x02100000, b"scnr", space, b"XYZ ") + b"\0" * 12 + b"acsp" + b"\0" * 28
    hdr += struct.pack(">iii", 63190, 65536, 54061) + b"\0" * 48
    return hdr[:128] + struct.pack(">I", len(tags_)) + table + body


FN_DARK = "<< /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [0.1 0.3 0.6] /N 1 >>"


def row(vals, op="sc"):
    """Select /X, then fill one square per colour value."""
    return "/X cs\n" + "".join(f"{v} {op} {10 + 30 * i} 10 25 25 re f\n" for i, v in enumerate(vals))


def build(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S

    # ---- Indexed (8.6.6.3)
    I = "interpret.color.indexed"
    R = f"{S32} 8.6.6.3 (Indexed colour spaces)"

    def ix(cid, refs, cs, vals):
        S(f"color/{cid}", I, [R] + refs, row(vals), f"/ColorSpace << /X {cs} >>")

    ix("indexed-string-literal", [f"{S32} 7.3.4.2 (literal strings: escapes and octal codes)"],
       "[/Indexed /DeviceRGB 3 (\\377\\000\\000\\000\\377\\000\\000\\000\\377\\(\\)\\\\)]", [0, 1, 2, 3])
    ix("indexed-string-hex", [f"{S32} 7.3.4.3 (hexadecimal strings)"], "[/Indexed /DeviceRGB 2 <ff0000 00ff00 0000ff>]", [0, 1, 2])
    ix("indexed-hival-bound", [f"{S32} 8.6.6.3 (a value above hival, or below 0, is clamped into 0 to hival)"],
       "[/Indexed /DeviceRGB 1 <ff0000 00ff00>]", [0, 1, 2, 7, 255, -1, -9])
    ix("indexed-real-index", [f"{S32} 8.6.6.3 (the index is rounded to an integer)"],
       "[/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff ffff00>]", [0.2, 0.7, 1.4, 2.6, 3.2])
    ix("indexed-hival-zero", [], "[/Indexed /DeviceGray 0 <80>]", [0, 1, 5])
    pdf = Pdf()
    t = pdf.stream("", bytes(range(256)), flate=True)
    pdf.content = row([0, 1, 64, 128, 200, 255]).encode()
    pdf.resources = f"/ColorSpace << /X [/Indexed /DeviceGray 255 {t} 0 R] >>"
    add("color/indexed-hival-255-stream", I, [R, f"{S32} 8.6.6.3 (the lookup table may be a stream, filtered)"], pdf)
    pdf = Pdf()
    p3 = pdf.stream("N 3 /Alternate /DeviceRGB", icc_profile(b"RGB "))
    pdf.content = row([0, 1, 2]).encode()
    pdf.resources = f"/ColorSpace << /X [/Indexed [/ICCBased {p3} 0 R] 2 <ff0000 80ff00 0000ff>] >>"
    add("color/indexed-base-icc", I, [R, f"{S32} 8.6.5.5 (ICCBased)"], pdf)
    ix("indexed-base-calrgb", [f"{S32} 8.6.5.3 (CalRGB)"], "[/Indexed [/CalRGB << /WhitePoint [0.9505 1 1.089] /Gamma [2.2 2.2 2.2] >>] 2 <ff0000 00ff00 0000ff>]", [0, 1, 2])
    ix("indexed-base-calgray", [f"{S32} 8.6.5.2 (CalGray)"], "[/Indexed [/CalGray << /WhitePoint [0.9505 1 1.089] /Gamma 2.2 >>] 2 <00 80 ff>]", [0, 1, 2])
    ix("indexed-base-separation", [f"{S32} 8.6.6.4 (Separation): a table byte maps onto the base's 0 to 1 tint"],
       f"[/Indexed [/Separation /Spot /DeviceRGB {FN_DARK}] 2 <00 80 ff>]", [0, 1, 2])
    ix("indexed-base-devicen", [f"{S32} 8.6.6.5 (DeviceN)"],
       "[/Indexed [/DeviceN [/A] /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [0 0 1] /N 1 >>] 1 <00 ff>]", [0, 1])
    ix("indexed-base-lab", [f"{S32} 8.6.5.4 (Lab: table bytes span L 0..100 and the Range of a and b)"],
       "[/Indexed [/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-80 80 -80 80] >>] 2 <ff0000 80ff00 00ff80>]", [0, 1, 2])
    S("color/indexed-stroke", I, [R, f"{S32} 8.6.8 (CS and SC set the stroking colour)"],
      "/X CS 0 SC 6 w 10 10 40 40 re S 1 SC 60 10 40 40 re S /X cs 1 sc 110 10 40 40 re f\n", "/ColorSpace << /X [/Indexed /DeviceRGB 1 <ff0000 0000ff>] >>")
    S("color/indexed-initial", I, [R, f"{S32} 8.6.6.3 (the initial colour of an Indexed space is index 0)"],
      "/X cs 10 10 40 40 re f /X CS 6 w 60 10 40 40 re S\n", "/ColorSpace << /X [/Indexed /DeviceRGB 1 <ff0000 0000ff>] >>")

    # ---- Separation (8.6.6.4)
    SP = "interpret.color.separation"
    RS = f"{S32} 8.6.6.4 (Separation colour spaces)"

    def sp(cid, refs, cs, vals):
        S(f"color/{cid}", SP, [RS] + refs, row(vals), f"/ColorSpace << /X {cs} >>")

    sp("separation-all", [f"{S32} 8.6.6.4 (the name All: every colorant at the tint)"],
       "[/Separation /All /DeviceCMYK << /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 1 1 1] /N 1 >>]", [0, 0.25, 0.5, 1])
    sp("separation-all-gray", [f"{S32} 8.6.6.4 (All with a gray alternate)"],
       "[/Separation /All /DeviceGray << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>]", [0, 0.3, 1])
    sp("separation-none", [f"{S32} 8.6.6.4 (the name None: no marks; the tint still goes through the function)"],
       "[/Separation /None /DeviceCMYK << /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 1 1 0] /N 1 >>]", [0, 0.5, 1])
    sp("separation-none-rgb", [f"{S32} 8.6.6.4 (None with an RGB alternate)"],
       "[/Separation /None /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [0 0 0] /N 1 >>]", [0.2, 1])
    sp("separation-tint-range", [f"{S32} 8.6.6.4 (a tint outside 0 to 1 is clipped)"], f"[/Separation /Spot /DeviceRGB {FN_DARK}]", [-0.5, 0, 0.5, 1, 1.7])
    sp("separation-alt-lab", [f"{S32} 8.6.5.4 (Lab alternate)"],
       "[/Separation /Spot [/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>] << /FunctionType 2 /Domain [0 1] /C0 [100 0 0] /C1 [40 60 40] /N 1 >>]", [0, 0.5, 1])
    sp("separation-alt-calrgb", [f"{S32} 8.6.5.3 (CalRGB alternate)"],
       "[/Separation /Spot [/CalRGB << /WhitePoint [0.9505 1 1.089] >>] << /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [0.9 0.2 0.1] /N 1 >>]", [0, 0.5, 1])
    pdf = Pdf()
    p3 = pdf.stream("N 3 /Alternate /DeviceRGB", icc_profile(b"RGB "))
    pdf.content = row([0, 0.5, 1]).encode()
    pdf.resources = f"/ColorSpace << /X [/Separation /Spot [/ICCBased {p3} 0 R] {FN_DARK}] >>"
    add("color/separation-alt-icc", SP, [RS, f"{S32} 8.6.5.5 (ICCBased alternate)"], pdf)
    sp("separation-name-escaped", [f"{S32} 7.3.5 (names: #xx escapes in a colorant name)"], f"[/Separation /Pantone#20185#20C /DeviceRGB {FN_DARK}]", [0.5, 1])
    S("color/separation-initial", SP, [RS, f"{S32} 8.6.6.4 (the initial tint of a Separation space is 1.0)"],
      "/X cs 10 10 40 40 re f /X CS 6 w 60 10 40 40 re S\n", f"/ColorSpace << /X [/Separation /Spot /DeviceRGB {FN_DARK}] >>")

    # ---- DeviceN (8.6.6.5)
    RD = f"{S32} 8.6.6.5 (DeviceN colour spaces)"

    def devn(cid, refs, names, alt, body, vals, attrs=""):
        pdf = Pdf()
        fo = pdf.stream(body[0], body[1])
        pdf.content = row(vals).encode()
        pdf.resources = f"/ColorSpace << /X [/DeviceN [{names}] {alt} {fo} 0 R {attrs}] >>"
        add(f"color/{cid}", SP, [RD] + refs, pdf)

    two = ("FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1]", "{ 2 copy add 2 div 3 1 roll exch }")
    pts = ["0 0", "1 0", "0.5 0.25", "1 1"]
    devn("devicen-no-attributes", [], "/Cyan /Magenta", "/DeviceRGB", two, pts)
    devn("devicen-attributes-process", [f"{S32} Table 71 (DeviceN attributes: Process)"], "/Cyan /Magenta", "/DeviceRGB", two, pts,
         "<< /Subtype /DeviceN /Process << /ColorSpace /DeviceCMYK /Components [/Cyan /Magenta] >> >>")
    devn("devicen-attributes-colorants", [f"{S32} Table 71 (DeviceN attributes: Colorants)"], "/Spot1 /Spot2", "/DeviceRGB", two, pts,
         f"<< /Subtype /DeviceN /Colorants << /Spot1 [/Separation /Spot1 /DeviceRGB {FN_DARK}] /Spot2 [/Separation /Spot2 /DeviceRGB {FN_DARK}] >> >>")
    devn("devicen-nchannel", [f"{S32} 8.6.6.5.4 (NChannel colour spaces)"], "/Cyan /Magenta", "/DeviceRGB", two, pts,
         "<< /Subtype /NChannel /Process << /ColorSpace /DeviceCMYK /Components [/Cyan /Magenta] >> /MixingHints << /Solidities << >> >> >>")
    devn("devicen-single-colorant", [], "/Only", "/DeviceRGB", ("FunctionType 4 /Domain [0 1] /Range [0 1 0 1 0 1]", "{ dup 0.5 mul exch 1 exch sub 0.25 }"), ["0", "0.5", "1"])
    devn("devicen-all-none", [f"{S32} 8.6.6.5 (every colorant None: no marks)"], "/None /None", "/DeviceGray",
         ("FunctionType 4 /Domain [0 1 0 1] /Range [0 1]", "{ add 2 div }"), ["0 0", "1 1", "1 0"])
    devn("devicen-some-none", [f"{S32} 8.6.6.5 (a None component beside others)"], "/None /Cyan", "/DeviceCMYK",
         ("FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1 0 1]", "{ exch pop 0 0 0 }"), ["0 0", "1 0.5", "0.2 1"])
    devn("devicen-four-colorants", [], "/C /M /Y /K", "/DeviceCMYK",
         ("FunctionType 4 /Domain [0 1 0 1 0 1 0 1] /Range [0 1 0 1 0 1 0 1]", "{ }"), ["0 0 0 0", "1 0 0 0", "0.2 0.4 0.6 0.8", "1 1 1 1"])
    devn("devicen-alt-lab", [f"{S32} 8.6.5.4 (Lab alternate)"], "/A /B", "[/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>]",
         ("FunctionType 4 /Domain [0 1 0 1] /Range [0 100 -100 100 -100 100]", "{ exch 100 mul exch 100 mul 50 sub 0 }"), ["0 0", "1 0.5", "0.5 1"])
    devn("devicen-tint-clipped", [f"{S32} 8.6.6.5 (tints outside 0 to 1 are clipped)"], "/Cyan /Magenta", "/DeviceRGB", two, ["-1 2", "2 2", "1.5 -3"])

    # ---- ICCBased (8.6.5.5)
    IC = "interpret.color.icc"
    RI = f"{S32} 8.6.5.5 (ICCBased colour spaces)"
    ALT = f"{S32} Table 66 (Alternate stands in for an unusable profile)"
    default_vals = {1: ["0", "0.5", "1"], 3: ["0 0 0", "0.2 0.4 0.6", "1 0.5 0"], 4: ["0 0 0 0", "0.1 0.2 0.3 0.4", "1 1 1 1"]}

    def icc(cid, refs, n, profile, dict_extra="", vals=None):
        pdf = Pdf()
        s = pdf.stream(f"N {n} {dict_extra}", profile)
        pdf.content = row(vals or default_vals[n]).encode()
        pdf.resources = f"/ColorSpace << /X [/ICCBased {s} 0 R] >>"
        add(f"color/{cid}", IC, [RI] + refs, pdf)

    icc("icc-valid-gray", [], 1, icc_profile(b"GRAY"))
    icc("icc-valid-rgb", [], 3, icc_profile(b"RGB "))
    icc("icc-valid-cmyk", [], 4, icc_profile(b"CMYK"))
    icc("icc-valid-lab-profile", ["ICC.1:2010 7.2.6 (colour space signature Lab)"], 3, icc_profile(b"Lab "))
    icc("icc-range", [f"{S32} Table 66 (ICCBased: Range)"], 3, icc_profile(b"RGB "), "/Range [0 0.5 0.25 1 0 1]", ["0 0 0", "0.9 0.1 0.5", "0.4 0.9 1"])
    icc("icc-alternate-valid-profile", [f"{S32} Table 66 (Alternate is used only when the profile cannot be)"], 3, icc_profile(b"RGB "),
        "/Alternate [/CalRGB << /WhitePoint [0.9505 1 1.089] >>]")
    icc("icc-bad-alternate-devicergb", [ALT], 3, b"not a profile", "/Alternate /DeviceRGB")
    icc("icc-bad-alternate-calrgb", [ALT], 3, b"not a profile", "/Alternate [/CalRGB << /WhitePoint [0.9505 1 1.089] >>]")
    icc("icc-bad-alternate-lab", [ALT], 3, b"not a profile", "/Alternate [/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>]", ["50 20 30", "80 -60 10"])
    icc("icc-bad-alternate-cmyk", [ALT], 4, b"", "/Alternate /DeviceCMYK")
    icc("icc-bad-alternate-gray", [ALT], 1, b"\x00" * 10, "/Alternate /DeviceGray")
    icc("icc-bad-no-alternate-1", [f"{S32} Table 66 (no Alternate: DeviceGray for N 1)"], 1, b"junk")
    icc("icc-bad-no-alternate-3", [f"{S32} Table 66 (no Alternate: DeviceRGB for N 3)"], 3, b"junk")
    icc("icc-bad-no-alternate-4", [f"{S32} Table 66 (no Alternate: DeviceCMYK for N 4)"], 4, b"junk")
    icc("icc-profile-space-mismatch", [f"{S32} Table 66 (the profile's colour space must agree with N)"], 4, icc_profile(b"RGB "), "/Alternate /DeviceCMYK")
    icc("icc-alternate-wrong-count", [f"{S32} Table 66 (an Alternate with another component count is not used)"], 3, b"junk", "/Alternate /DeviceGray")
    pdf = Pdf()
    s3 = pdf.stream("N 3 /Range [0.2 0.9 0.1 0.8 0.3 0.7]", icc_profile(b"RGB "))
    pdf.content = b"/X cs 10 10 40 40 re f /X CS 5 w 60 10 40 40 re S\n"
    pdf.resources = f"/ColorSpace << /X [/ICCBased {s3} 0 R] >>"
    add("color/icc-initial-colour", IC, [RI, f"{S32} 8.6.5.5 (initial colour: zeros, clipped into Range)"], pdf)

    # ---- Lab (8.6.5.4)
    RL = f"{S32} 8.6.5.4 (Lab colour spaces)"

    def lab(cid, refs, d, vals):
        S(f"color/{cid}", "interpret.color.lab", [RL] + refs, row(vals), f"/ColorSpace << /X [/Lab << {d} >>] >>")

    lab("lab-default-range", [f"{S32} Table 68 (Range defaults to -100 100 -100 100)"], "/WhitePoint [0.9642 1 0.8249]", ["50 0 0", "50 100 100", "50 -100 -100", "50 150 -150"])
    lab("lab-custom-range-clamp", [f"{S32} Table 68 (a and b are clipped into Range)"], "/WhitePoint [0.9642 1 0.8249] /Range [-50 50 -20 80]",
        ["50 60 -30", "50 -60 90", "50 10 10", "120 0 0", "-5 0 0"])
    lab("lab-blackpoint", [f"{S32} Table 68 (BlackPoint)"], "/WhitePoint [0.9642 1 0.8249] /BlackPoint [0.01 0.01 0.01] /Range [-128 127 -128 127]", ["0 0 0", "10 5 5", "100 0 0"])
    lab("lab-whitepoint-d65", [f"{S32} Table 68 (WhitePoint)"], "/WhitePoint [0.9505 1 1.089]", ["60 30 -30", "90 0 0"])
    S("color/lab-initial-colour", "interpret.color.lab", [RL, f"{S32} 8.6.5.4 (initial colour: L 0, a and b clipped into Range)"],
      "/X cs 10 10 40 40 re f /X CS 5 w 60 10 40 40 re S\n", "/ColorSpace << /X [/Lab << /WhitePoint [0.9642 1 0.8249] /Range [20 80 30 60] >>] >>")

    # ---- CalGray / CalRGB
    def cal(cid, refs, cs, vals):
        S(f"color/{cid}", "interpret.color.cal", [f"{S32} 8.6.5.2 (CalGray), 8.6.5.3 (CalRGB)"] + refs, row(vals), f"/ColorSpace << /X {cs} >>")

    cal("calgray-defaults", [], "[/CalGray << /WhitePoint [0.9505 1 1.089] >>]", [0, 0.5, 1, 1.5, -1])
    cal("calgray-gamma-blackpoint", [], "[/CalGray << /WhitePoint [0.9505 1 1.089] /Gamma 1.8 /BlackPoint [0.02 0.02 0.02] >>]", [0, 0.5, 1])
    cal("calrgb-defaults", [], "[/CalRGB << /WhitePoint [0.9505 1 1.089] >>]", ["0 0 0", "1 0.5 0.25", "2 -1 0.5"])
    cal("calrgb-gamma-matrix", [], "[/CalRGB << /WhitePoint [0.9505 1 1.089] /Gamma [1.8 2 2.4] /Matrix [0.4 0.2 0.02 0.35 0.7 0.1 0.2 0.08 0.95] >>]",
        ["1 0 0", "0 1 0", "0.3 0.6 0.9"])

    # ---- default colour spaces (8.6.5.6): a Default* entry replaces the device space it names
    D = "interpret.color.resolve"
    RDF = f"{S32} 8.6.5.6 (default colour spaces)"
    dflt = "[/CalRGB << /WhitePoint [0.9505 1 1.089] /Gamma [2.2 2.2 2.2] >>]"
    S("color/default-rgb", D, [RDF], "0.2 0.4 0.6 rg 10 10 30 30 re f 1 0 0 RG 4 w 50 10 30 30 re S /DeviceRGB cs 0 1 0 sc 90 10 30 30 re f\n",
      f"/ColorSpace << /DefaultRGB {dflt} >>")
    S("color/default-gray", D, [RDF], "0.5 g 10 10 30 30 re f 0.25 G 4 w 50 10 30 30 re S\n",
      "/ColorSpace << /DefaultGray [/CalGray << /WhitePoint [0.9505 1 1.089] /Gamma 2.2 >>] >>")
    pdf = Pdf("0.1 0.2 0.3 0.4 k 10 10 30 30 re f 1 0 0 0 K 4 w 50 10 30 30 re S\n")
    p4 = pdf.stream("N 4 /Alternate /DeviceCMYK", icc_profile(b"CMYK"))
    pdf.resources = f"/ColorSpace << /DefaultCMYK [/ICCBased {p4} 0 R] >>"
    add("color/default-cmyk", D, [RDF], pdf)
    S("color/default-not-applied-to-named", D, [RDF, f"{S32} 8.6.5.6 (a named space, or one that is not a device space, is not replaced)"],
      "/CS0 cs 0.5 0.5 0.5 sc 10 10 30 30 re f 0.5 g 50 10 30 30 re f\n", f"/ColorSpace << /CS0 [/CalRGB << /WhitePoint [0.9505 1 1.089] >>] /DefaultRGB {dflt} >>")
