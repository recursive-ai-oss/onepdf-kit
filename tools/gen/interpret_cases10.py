"""Interpretation cases, tenth part: one case per graphics-state key and per colour-space edge form.

The earlier pages put several options on one page; here each key or form has a page of its own, so a library that gets
one wrong fails exactly that case. The recorder (tools/record) computes every expectation from the clauses cited.
"""

from __future__ import annotations

S32 = "ISO 32000-2"
EG = "interpret.state.extgstate"
TBL57 = f"{S32} 8.4.5 (graphics state parameter dictionaries), Table 57"

# Stroke, fill and a second stroke after the state is restored, so a leak out of q/Q or a missing reset shows.
BOX = "10 10 60 60 re B\n"
BOX2 = "100 10 60 60 re B\n"


def build(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S

    def eg(key, body, content, extra="", refs=None, rows=EG, **kw):
        """A page whose resources hold one ExtGState /G; `content` runs with it."""
        S(f"state/gs-{key}", rows, refs or [TBL57], content, f"/ExtGState << /G << {body} >> {extra} >>", **kw)

    base = "0.2 0.4 0.8 rg 0.8 0.2 0.1 RG 3 w\n"
    # ---- line parameters
    eg("lw", "/LW 9", base + BOX + "q /G gs " + BOX2 + "Q 10 100 60 60 re S\n/G gs 100 100 60 60 re S\n", refs=[TBL57, f"{S32} 8.4.3.2 (line width)"])
    eg("lw-zero", "/LW 0", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 8.4.3.2 (line width: zero is the thinnest line the device draws)"])
    for v, nm in ((0, "butt"), (1, "round"), (2, "square")):
        eg(f"lc-{nm}", f"/LC {v}", base + "5 w 10 10 m 90 10 l S /G gs 10 40 m 90 40 l S q 10 70 m 90 70 l S Q\n", refs=[TBL57, f"{S32} 8.4.3.3 (line cap style)"])
    for v, nm in ((0, "miter"), (1, "round"), (2, "bevel")):
        eg(f"lj-{nm}", f"/LJ {v}", base + "8 w 10 10 m 40 70 l 70 10 l S /G gs 100 10 m 130 70 l 160 10 l S\n", refs=[TBL57, f"{S32} 8.4.3.4 (line join style)"])
    eg("ml", "/ML 1.5", base + "8 w 0 j 10 10 m 40 90 l 70 10 l S /G gs 100 10 m 130 90 l 160 10 l S\n", refs=[TBL57, f"{S32} 8.4.3.5 (miter limit)"])
    eg("d", "/D [[6 3 1] 2]", base + "10 10 m 190 10 l S /G gs 10 40 m 190 40 l S q [] 0 d 10 70 m 190 70 l S Q 10 100 m 190 100 l S\n", refs=[TBL57, f"{S32} 8.4.3.6 (line dash pattern)"])
    eg("d-empty", "/D [[] 0]", base + "[4 2] 1 d 10 10 m 190 10 l S /G gs 10 40 m 190 40 l S\n", refs=[TBL57, f"{S32} 8.4.3.6 (an empty array is a solid line)"])
    eg("d-single", "/D [[5] 3]", base + "10 10 m 190 10 l S /G gs 10 40 m 190 40 l S\n", refs=[TBL57, f"{S32} 8.4.3.6 (one number: dashes and gaps of that length)"])
    for v in ("Perceptual", "RelativeColorimetric", "Saturation", "AbsoluteColorimetric"):
        eg(f"ri-{v.lower()}", f"/RI /{v}", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 8.6.5.8 (rendering intents)"])
    eg("ri-unknown", "/RI /NoSuchIntent", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 8.6.5.8 (an unknown intent name is taken as RelativeColorimetric)"])
    eg("fl", "/FL 0.25", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 10.6.2 (flatness tolerance)"])
    eg("fl-zero", "/FL 0", base + "5 i " + "/G gs " + BOX, refs=[TBL57, f"{S32} 10.6.2 (flatness tolerance, zero is the device default)"])
    eg("sm", "/SM 0.5", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 10.6.3 (smoothness tolerance is a device hint and changes no record)"])
    eg("sa", "/SA true", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 10.6.5 (automatic stroke adjustment is a device hint and changes no record)"])
    eg("tr", "/TR /Identity", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 10.5 (transfer functions are a device matter and change no record)"])
    eg("tr2", "/TR2 /Default /TR << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>", base + BOX + "/G gs " + BOX2,
       refs=[TBL57, f"{S32} 10.5 (TR2 wins over TR; neither changes a record)"])
    # ---- overprint
    eg("op-both", "/OP true", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 8.6.7 (overprint: OP sets stroke and, when op is absent, fill)"])
    eg("op-fill-only", "/op true", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 8.6.7 (overprint: op sets the fill)"])
    eg("op-split", "/OP true /op false", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 8.6.7 (overprint: op present overrides OP for the fill)"])
    eg("opm-1", "/OP true /op true /OPM 1", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 8.6.7 (overprint mode)"])
    eg("opm-alone", "/OPM 1", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 8.6.7 (overprint mode is kept even when overprint is off)"])
    # ---- transparency parameters
    eg("ca", "/ca 0.3", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 11.6.4.4 (ca: the non-stroking alpha constant)"])
    eg("ca-stroke", "/CA 0.3", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 11.6.4.4 (CA: the stroking alpha constant)"])
    eg("ais", "/AIS true /ca 0.5", base + "/G gs " + BOX,
       refs=[TBL57, f"{S32} 11.6.4.3 (alpha is shape)"])
    eg("tk-off", "/TK false", base + BOX + "/G gs " + BOX2, refs=[TBL57, f"{S32} 11.6.4.4 (text knockout)"])
    eg("tk-on-again", "/TK true", base + "/Off gs " + BOX + "/G gs " + BOX2, extra="/Off << /TK false >>", refs=[TBL57, f"{S32} 11.6.4.4 (text knockout)"])
    for nm in ("Normal", "Multiply", "Screen", "Overlay", "Darken", "Lighten", "ColorDodge", "ColorBurn", "HardLight", "SoftLight", "Difference", "Exclusion",
               "Hue", "Saturation", "Color", "Luminosity"):
        eg(f"bm-{nm.lower()}", f"/BM /{nm}", base + "0.9 0.5 0.1 rg 0 0 200 100 re f 0.2 0.5 0.8 rg /G gs " + BOX, refs=[TBL57, f"{S32} 11.3.5 (blend modes), 11.3.5.2, 11.3.5.3"],
           rows=["interpret.state.extgstate", "interpret.transparency.blend"])
    eg("bm-compatible", "/BM /Compatible", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 11.3.5 (Compatible is the same as Normal)"], rows=["interpret.state.extgstate", "interpret.transparency.blend"])
    eg("bm-array", "/BM [/NoSuchMode /Multiply /Screen]", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 11.3.5 (an array lists modes in order of preference; the first one the viewer knows applies)"],
       rows=["interpret.state.extgstate", "interpret.transparency.blend"])
    eg("bm-unknown", "/BM /NoSuchMode", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 11.3.5 (an unknown name is Normal)"], rows=["interpret.state.extgstate", "interpret.transparency.blend"])
    eg("bm-array-unknown", "/BM [/NoSuch /Neither]", base + "/G gs " + BOX, refs=[TBL57, f"{S32} 11.3.5 (no known mode in the array: Normal)"], rows=["interpret.state.extgstate", "interpret.transparency.blend"])
    # ---- soft mask: /None restores the unmasked state
    pdf = Pdf()
    lum = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /CS /DeviceGray >>", "1 g 0 0 50 100 re f 0.5 g 50 0 50 100 re f")
    pdf.content = ("0.2 0.4 0.8 rg /M gs 0 0 100 100 re f /N gs 100 0 100 100 re f\n"
                   "/M2 gs 0 100 100 100 re f /N gs 100 100 100 100 re f\n").encode()
    mk = f"<< /SMask << /Type /Mask /S /Luminosity /G {lum} 0 R >> >>"
    pdf.resources = f"/ExtGState << /M {mk} /M2 {mk} /N << /SMask /None >> >>"
    add("state/gs-smask-none", ["interpret.state.extgstate", "interpret.transparency.softmask"], [TBL57, f"{S32} 11.6.5 (the name None resets the soft mask)"], pdf)
    # ---- /Font: the font and size of the dictionary stand in for Tf
    f1 = "<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"
    pdf = Pdf()
    fo = pdf.add(f1)
    fo2 = pdf.add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    pdf.content = ("/G gs BT 10 150 Td (From the dictionary) Tj ET\n/G2 gs BT 10 120 Td (A second one) Tj ET\n"
                   "BT /F1 8 Tf 10 90 Td (Tf later) Tj /G gs 0 -12 Td (and back) Tj ET\n").encode()
    pdf.resources = f"/Font << /F1 {f1} >> /ExtGState << /G << /Font [{fo} 0 R 14] >> /G2 << /Font [{fo2} 0 R 20] >> >>"
    add("state/gs-font", ["interpret.state.extgstate", "interpret.text.state"], [TBL57, f"{S32} 9.3.1 (text state parameters: Font in a graphics state dictionary)"], pdf, mask=["glyph_ids", "font_name"])
    # ---- several keys, and a dictionary that does not exist, together with state restore
    S("state/gs-restore", EG, [TBL57, f"{S32} 8.4.2 (q and Q save and restore every parameter set by gs)"],
      base + "q /G gs " + BOX + "Q " + BOX2,
      "/ExtGState << /G << /LW 9 /LC 1 /LJ 1 /ML 2 /D [[4 2] 1] /ca 0.5 /CA 0.5 /BM /Multiply /OP true /OPM 1 /TK false /AIS true /FL 3 >> >>")
    S("state/gs-missing", EG, [TBL57, f"{S32} 8.4.4 (an operand naming no resource is an error the content skips)"],
      base + BOX + "/Nope gs " + BOX2, "/ExtGState << /G << /LW 9 >> >>")
    S("state/gs-unknown-key", EG, [TBL57, f"{S32} 7.3.7 (keys a reader does not know are ignored)"],
      base + "/G gs " + BOX, "/ExtGState << /G << /LW 9 /Zzz 12 /Type /ExtGState /Yyy [1 2] >> >>")
