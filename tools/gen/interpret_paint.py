"""Interpretation cases: shadings, tiling patterns, transparency groups, soft masks, optional content and text clipping,
one case per option or combination (ISO 32000-2 8.7, 11, 8.11, 9.3.6).
"""

from __future__ import annotations

S32 = "ISO 32000-2"
FN_RGB = "<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 0 1] /N 1 >>"
FN_GRAY = "<< /FunctionType 2 /Domain [0 1] /C0 [0] /C1 [1] /N 1 >>"


def build(m) -> None:
    shadings(m)
    patterns(m)
    groups(m)
    softmasks(m)
    optional_content(m)
    text_clip(m)


# ---------------------------------------------------------------- shadings (8.7.4)


def shadings(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    AX, RD, FB, OPT, PAINT = "interpret.shading.axial", "interpret.shading.radial", "interpret.shading.functionbased", "interpret.shading.options", "interpret.shading.paint"
    RAXIAL = f"{S32} 8.7.4.5.3 (axial shadings), Table 80"
    RRADIAL = f"{S32} 8.7.4.5.4 (radial shadings), Table 81"

    for ext in ("false false", "true false", "false true", "true true"):
        tag = "".join("1" if x == "true" else "0" for x in ext.split())
        S(f"shading/axial-extend-{tag}", [AX, OPT], [RAXIAL, f"{S32} 8.7.4.5.3 (Extend: continue the colour beyond the start and end points)"], "/S sh\n",
          f"/Shading << /S << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [40 0 160 0] /Function {FN_RGB} /Extend [{ext}] >> >>")
        S(f"shading/radial-extend-{tag}", [RD, OPT], [RRADIAL, f"{S32} 8.7.4.5.4 (Extend: continue the circles beyond the start and end)"], "/S sh\n",
          f"/Shading << /S << /ShadingType 3 /ColorSpace /DeviceRGB /Coords [70 100 10 130 100 40] /Function {FN_RGB} /Extend [{ext}] >> >>")
    S("shading/axial-extend-absent", [AX, OPT], [RAXIAL, f"{S32} Table 80 (Extend defaults to false false)"], "/S sh\n",
      f"/Shading << /S << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [40 0 160 0] /Function {FN_RGB} >> >>")
    S("shading/axial-domain-extend", [AX, OPT], [RAXIAL, f"{S32} Table 80 (Domain t0 t1 with Extend)"], "/S sh\n",
      f"/Shading << /S << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [40 0 160 0] /Domain [0.25 0.75] /Function {FN_RGB} /Extend [true false] >> >>")
    S("shading/radial-extend-nested-circles", [RD, OPT], [RRADIAL, f"{S32} 8.7.4.5.4 (one circle inside the other: extension fills the plane or a disc)"], "/S sh\n",
      f"/Shading << /S << /ShadingType 3 /ColorSpace /DeviceRGB /Coords [100 100 20 100 100 60] /Function {FN_RGB} /Extend [true true] >> >>")
    S("shading/radial-zero-radius-start", [RD, OPT], [RRADIAL, f"{S32} 8.7.4.5.4 (a radius of zero is a point)"], "/S sh\n",
      f"/Shading << /S << /ShadingType 3 /ColorSpace /DeviceRGB /Coords [60 100 0 140 100 40] /Function {FN_RGB} /Extend [true true] >> >>")
    S("shading/axial-function-array", [AX], [RAXIAL, f"{S32} Table 80 (Function: an array of n one-output functions)"], "/S sh\n",
      f"/Shading << /S << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [40 0 160 0] /Function [{FN_GRAY} {FN_GRAY} << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>] >> >>")
    S("shading/axial-bbox-antialias", [AX, OPT], [RAXIAL, f"{S32} Table 78 (BBox, AntiAlias)"], "/S sh\n",
      f"/Shading << /S << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [40 0 160 0] /Function {FN_RGB} /BBox [20 30 180 170] /AntiAlias true >> >>")

    # Background (Table 78): used by shading patterns only; the record states it either way
    def bg(cid, refs, d, how="sh", cs="/DeviceRGB", bgv="0 1 0", fn=FN_RGB, kind="axial"):
        base = f"/ShadingType 2 /Coords [40 0 160 0]" if kind == "axial" else "/ShadingType 3 /Coords [70 100 10 130 100 40]"
        body = f"<< {base} /ColorSpace {cs} /Function {fn} /Background [{bgv}] {d} >>"
        if how == "sh":
            S(f"shading/{cid}", [OPT, PAINT], [f"{S32} Table 78 (Background)"] + refs, "/S sh\n", f"/Shading << /S {body} >>")
        else:
            pdf = Pdf("/Pattern cs /SP scn 10 10 180 180 re f\n")
            sp = pdf.add(f"<< /PatternType 2 /Shading {body} >>")
            pdf.resources = f"/Pattern << /SP {sp} 0 R >>"
            add(f"shading/{cid}", [OPT, PAINT], [f"{S32} Table 78 (Background)", f"{S32} 8.7.4.2 (shading patterns: the background fills the area outside the shading)"] + refs, pdf)

    bg("background-axial-sh", [], "/Extend [false false]")
    bg("background-axial-pattern", [], "/Extend [false false]", "pattern")
    bg("background-axial-pattern-extended", [], "/Extend [true true]", "pattern")
    bg("background-radial-pattern", [], "", "pattern", kind="radial")
    bg("background-radial-sh", [], "", kind="radial")
    bg("background-gray", [], "/Extend [false false]", "pattern", cs="/DeviceGray", bgv="0.4", fn=FN_GRAY)
    bg("background-cmyk", [], "/Extend [false false]", "pattern", cs="/DeviceCMYK", bgv="0.1 0.2 0.3 0.4",
       fn="<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 0.5 0 0.2] /N 1 >>")
    bg("background-separation", [f"{S32} 8.7.4.3 (Background is in the shading's colour space)"], "/Extend [false false]", "pattern",
       cs=f"[/Separation /Spot /DeviceRGB {FN_RGB}]", bgv="0.5", fn=FN_GRAY)
    bg("background-lab", [], "/Extend [false false]", "pattern", cs="[/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>]", bgv="60 20 -30",
       fn="<< /FunctionType 2 /Domain [0 1] /C0 [90 0 0] /C1 [40 50 50] /N 1 >>")
    bg("background-with-bbox", [], "/BBox [60 60 140 140] /Extend [false false]", "pattern")

    # type 1, function-based (8.7.4.5.2)
    f4 = "{ 2 copy add 2 div }"
    pdf = Pdf("/S sh\n")
    fo = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1]", f4)
    pdf.resources = f"/Shading << /S << /ShadingType 1 /ColorSpace /DeviceRGB /Domain [0 1 0 1] /Matrix [100 0 0 100 50 50] /Function {fo} 0 R >> >>"
    add("shading/function-matrix", [FB], [f"{S32} 8.7.4.5.2 (function-based shadings), Table 79"], pdf)
    pdf = Pdf("/S sh\n")
    fo = pdf.stream("FunctionType 4 /Domain [0 2 0 4] /Range [0 1 0 1 0 1]", "{ 2 copy add 6 div }")
    pdf.resources = f"/Shading << /S << /ShadingType 1 /ColorSpace /DeviceRGB /Domain [0 2 0 4] /Matrix [1 0 0 1 20 20] /Function {fo} 0 R /BBox [0 0 90 90] >> >>"
    add("shading/function-domain-bbox", [FB, OPT], [f"{S32} Table 79 (Domain, Matrix), Table 78 (BBox)"], pdf)
    pdf = Pdf("/Pattern cs /SP scn 10 10 180 180 re f\n")
    fo = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1]", f4)
    sp = pdf.add(f"<< /PatternType 2 /Shading << /ShadingType 1 /ColorSpace /DeviceRGB /Matrix [80 0 0 80 60 60] /Function {fo} 0 R /Background [0.2 0.4 0.6] >> >>")
    pdf.resources = f"/Pattern << /SP {sp} 0 R >>"
    add("shading/function-background-pattern", [FB, OPT, PAINT], [f"{S32} Table 78 (Background), Table 79 (Domain defaults to 0 1 0 1)"], pdf)
    pdf = Pdf("/S sh\n")
    g1 = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1]", "{ pop }")
    g2 = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1]", "{ exch pop }")
    g3 = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1]", "{ add 2 div }")
    pdf.resources = f"/Shading << /S << /ShadingType 1 /ColorSpace /DeviceRGB /Matrix [100 0 0 100 50 50] /Function [{g1} 0 R {g2} 0 R {g3} 0 R] >> >>"
    add("shading/function-array", [FB], [f"{S32} Table 79 (Function: an array of n 2-in 1-out functions)"], pdf)

    # a shading in a shading pattern under a pattern matrix and a CTM
    pdf = Pdf("q 2 0 0 2 0 0 cm /Pattern cs /SP scn 10 10 80 80 re f Q\n")
    sp = pdf.add(f"<< /PatternType 2 /Matrix [1 0 0 1 20 20] /Shading << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [0 0 60 0] /Function {FN_RGB} /Extend [true true] >> >>")
    pdf.resources = f"/Pattern << /SP {sp} 0 R >>"
    add("shading/pattern-matrix-ignores-ctm", [PAINT], [f"{S32} 8.7.4.2 (the pattern matrix maps pattern space to the default space of the page, not the current CTM)"], pdf)
    pdf = Pdf("/Pattern CS /SP SCN 8 w 20 20 160 160 re S\n")
    sp = pdf.add(f"<< /PatternType 2 /Shading << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [20 0 180 0] /Function {FN_RGB} >> >>")
    pdf.resources = f"/Pattern << /SP {sp} 0 R >>"
    add("shading/pattern-stroke", [PAINT], [f"{S32} 8.7.4.2 (shading patterns paint strokes too)"], pdf)
    pdf = Pdf("/Pattern cs /SP scn BT /F1 60 Tf 10 100 Td (AB) Tj ET\n")
    sp = pdf.add(f"<< /PatternType 2 /Shading << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [10 0 190 0] /Function {FN_RGB} >> >>")
    pdf.resources = f"/Pattern << /SP {sp} 0 R >> /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>"
    add("shading/pattern-text", [PAINT], [f"{S32} 8.7.4.2 (shading patterns paint text)"], pdf, mask=["glyph_ids"])
    S("shading/sh-inside-clip", [PAINT], [f"{S32} 8.7.4.2 (sh paints the whole clip region)"], "q 40 40 120 120 re W n /S sh Q\n",
      f"/Shading << /S << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [40 0 160 0] /Function {FN_RGB} /Extend [true true] >> >>")
    S("shading/axial-stitching-function", [AX], [RAXIAL, f"{S32} 7.10.4 (stitching functions as the colour function)"], "/S sh\n",
      "/Shading << /S << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [40 0 160 0] /Function << /FunctionType 3 /Domain [0 1] /Functions [ "
      "<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 1 0] /N 1 >> << /FunctionType 2 /Domain [0 1] /C0 [0 1 0] /C1 [0 0 1] /N 1 >> ] /Bounds [0.3] /Encode [0 1 0 1] >> >> >>")
    S("shading/axial-separation-colour-space", [AX], [RAXIAL, f"{S32} 8.7.4.3 (a shading's colour space may be Separation or DeviceN; the function maps the parameter to its components)"], "/S sh\n",
      f"/Shading << /S << /ShadingType 2 /ColorSpace [/Separation /Spot /DeviceRGB {FN_RGB}] /Coords [40 0 160 0] /Function {FN_GRAY} >> >>")


# ---------------------------------------------------------------- tiling patterns (8.7.3)


def patterns(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    TP, CP = "interpret.pattern.tiling", "interpret.color.pattern"
    R = f"{S32} 8.7.3 (tiling patterns)"
    CELL1 = "1 0 0 rg 0 0 5 5 re f 0 0 1 RG 0.5 w 5 5 5 5 re S"

    def tile(cid, refs, d, cell=CELL1, content="/Pattern cs /P scn 10 10 180 180 re f\n", res_extra="", rows=TP, **kw):
        pdf = Pdf(content)
        p = pdf.stream(f"Type /Pattern /PatternType 1 {d} /Resources << >>", cell)
        pdf.resources = f"/Pattern << /P {p} 0 R >> {res_extra}"
        add(f"pattern/{cid}", rows, [R] + refs, pdf, **kw)

    base = "/PaintType 1 /TilingType 1 /BBox [0 0 10 10] /XStep 10 /YStep 10"
    tile("tiling-type-1", [f"{S32} Table 75 (TilingType 1: constant spacing)"], base)
    tile("tiling-type-2", [f"{S32} Table 75 (TilingType 2: no distortion)"], base.replace("TilingType 1", "TilingType 2"))
    tile("tiling-type-3", [f"{S32} Table 75 (TilingType 3: constant spacing and faster tiling)"], base.replace("TilingType 1", "TilingType 3"))
    tile("step-larger-than-bbox", [f"{S32} Table 75 (XStep and YStep larger than the BBox leave gaps)"], "/PaintType 1 /TilingType 1 /BBox [0 0 10 10] /XStep 25 /YStep 18")
    tile("step-smaller-than-bbox", [f"{S32} Table 75 (steps smaller than the BBox overlap the cells)"], "/PaintType 1 /TilingType 1 /BBox [0 0 20 20] /XStep 12 /YStep 14")
    tile("step-negative", [f"{S32} Table 75 (a negative step is allowed)"], "/PaintType 1 /TilingType 1 /BBox [0 0 10 10] /XStep -15 /YStep -20")
    tile("bbox-offset", [f"{S32} Table 75 (BBox in pattern space need not start at the origin)"], "/PaintType 1 /TilingType 1 /BBox [-5 -5 5 5] /XStep 12 /YStep 12")
    tile("matrix-rotated-scaled", [f"{S32} Table 75 (Matrix maps pattern space to the default space of the page)"], base + " /Matrix [0.8 0.6 -0.6 0.8 15 5]")
    tile("matrix-ignores-ctm", [f"{S32} 8.7.3.1 (the pattern matrix is relative to the default space of the page, not to the CTM at painting)"], base + " /Matrix [1 0 0 1 3 4]",
         content="q 3 0 0 3 0 0 cm /Pattern cs /P scn 5 5 50 50 re f Q\n")
    tile("stroke", [f"{S32} 8.7.3.1 (patterns paint strokes too)"], base, content="/Pattern CS /P SCN 10 w 20 20 160 160 re S\n")
    tile("text", [f"{S32} 8.7.3.1 (patterns paint text)"], base, content="/Pattern cs /P scn BT /F1 80 Tf 10 80 Td (AB) Tj ET\n",
         res_extra="/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>", mask=["glyph_ids"])
    pdf = Pdf("/Pattern cs /P scn 10 10 180 180 re f\n")
    im = pdf.stream("Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 8", bytes([0, 128, 200, 255]))
    p = pdf.stream(f"Type /Pattern /PatternType 1 {base} /Resources << /XObject << /Im {im} 0 R >> >>", "q 10 0 0 10 0 0 cm /Im Do Q")
    pdf.resources = f"/Pattern << /P {p} 0 R >>"
    add("pattern/cell-with-image", TP, [R, f"{S32} 8.7.3.3 (a pattern cell may hold an image)"], pdf)
    pdf = Pdf("/Pattern cs /Outer scn 10 10 180 180 re f\n")
    inner = pdf.stream(f"Type /Pattern /PatternType 1 {base} /Resources << >>", "0 1 0 rg 0 0 5 5 re f")
    outer = pdf.stream(f"Type /Pattern /PatternType 1 /PaintType 1 /TilingType 1 /BBox [0 0 40 40] /XStep 40 /YStep 40 /Resources << /Pattern << /Inner {inner} 0 R >> >>",
                       "/Pattern cs /Inner scn 0 0 30 30 re f 1 0 0 rg 30 30 10 10 re f")
    pdf.resources = f"/Pattern << /Outer {outer} 0 R >>"
    add("pattern/nested", TP, [R, f"{S32} 8.7.3.1 (a pattern cell may paint with another pattern)"], pdf)
    tile("cell-clipped-to-bbox", [f"{S32} 8.7.3.1 (the cell is clipped to its BBox)"], base, cell="1 0 0 rg -5 -5 25 25 re f")
    tile("empty-cell", [], base, cell="")
    tile("coloured-ignores-scn-components", [f"{S32} 8.7.3.2 (a coloured pattern takes no colour components)"], base, content="/Pattern cs 0.5 0.5 0.5 /P scn 10 10 100 100 re f\n")

    # uncoloured patterns (PaintType 2): the tint comes from scn, in the underlying space
    UN = "/PaintType 2 /TilingType 1 /BBox [0 0 10 10] /XStep 10 /YStep 10"
    CELL2 = "0 0 5 5 re f 5 5 5 5 re S"

    def uncol(cid, refs, base_cs, tints, extra_res="", pdf=None, content_op="scn", d=UN, cell=CELL2):
        pdf = pdf or Pdf()
        p = pdf.stream(f"Type /Pattern /PatternType 1 {d} /Resources << >>", cell)
        body = "/Cs cs\n" + "".join(f"{t} /P {content_op} {10 + 45 * i} 10 40 40 re f\n" for i, t in enumerate(tints))
        pdf.content = body.encode()
        pdf.resources = f"/Pattern << /P {p} 0 R >> /ColorSpace << /Cs [/Pattern {base_cs}] >> {extra_res}"
        add(f"pattern/uncoloured-{cid}", [TP, CP], [R, f"{S32} 8.7.3.3 (uncoloured tiling patterns), 8.6.6.2 (Pattern colour spaces)"] + refs, pdf)

    uncol("rgb-tints", [], "/DeviceRGB", ["1 0 0", "0 0.5 0", "0.2 0.4 0.9", "0 0 0"])
    uncol("gray-tints", [], "/DeviceGray", ["0", "0.5", "1"])
    uncol("cmyk-tints", [], "/DeviceCMYK", ["1 0 0 0", "0 1 0 0", "0.1 0.2 0.3 0.4"])
    uncol("separation-tints", [], f"[/Separation /Spot /DeviceRGB {FN_RGB}]", ["0", "0.5", "1"])
    uncol("lab-tints", [], "[/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>]", ["50 40 -40", "80 -50 60"])
    uncol("calrgb-tints", [], "[/CalRGB << /WhitePoint [0.9505 1 1.089] /Gamma [2.2 2.2 2.2] >>]", ["1 0 0", "0.4 0.8 0.2"])
    uncol("indexed-tints", [], "[/Indexed /DeviceRGB 2 <ff0000 00ff00 0000ff>]", ["0", "1", "2"])
    uncol("tint-out-of-range", [f"{S32} 8.6.4 (components outside the range are clipped)"], "/DeviceRGB", ["1.5 -1 0.5"])
    pdf = Pdf()
    pdf.content = b"/Cs CS 1 0 0 /P SCN 6 w 20 20 60 60 re S 0 0 1 /P SCN 100 20 60 60 re S\n"
    p = pdf.stream(f"Type /Pattern /PatternType 1 {UN} /Resources << >>", CELL2)
    pdf.resources = f"/Pattern << /P {p} 0 R >> /ColorSpace << /Cs [/Pattern /DeviceRGB] >>"
    add("pattern/uncoloured-stroke", [TP, CP], [R, f"{S32} 8.7.3.3 (uncoloured patterns), 8.6.8 (CS, SCN)"], pdf)
    uncol("cell-colour-operators-ignored", [f"{S32} 8.7.3.3 (colour operators in an uncoloured cell are ignored)"], "/DeviceRGB", ["0 0.6 0", "0.8 0 0"],
          cell="1 0 0 rg 0 0 5 5 re f 0 1 0 RG 5 5 5 5 re S 0.5 g 2 2 2 2 re f")
    uncol("step-and-matrix", [], "/DeviceRGB", ["1 0 0", "0 0 1"], d="/PaintType 2 /TilingType 2 /BBox [0 0 8 8] /XStep 14 /YStep 11 /Matrix [1 0 0 1 3 4]")
    uncol("same-pattern-coloured-and-not", [f"{S32} 8.7.3.2/8.7.3.3 (the same pattern name used with and without a tint is two uses)"], "/DeviceRGB", ["1 0 0"])


# ---------------------------------------------------------------- transparency groups (11.4, 11.6.6)


def groups(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    GR = "interpret.transparency.group"
    R = f"{S32} 11.4 (transparency groups), 11.6.6 (group XObjects), Table 147"
    names = {(0, 0): "plain", (1, 0): "isolated", (0, 1): "knockout", (1, 1): "isolated-knockout"}
    for (oi, ok), on in names.items():
        for (ii, ik), inn in names.items():
            pdf = Pdf()
            inner = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /I {'true' if ii else 'false'} /K {'true' if ik else 'false'} >>",
                               "0 0 1 rg 20 20 60 60 re f 1 0 0 rg 50 50 40 40 re f")
            outer = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 150 150] /Group << /S /Transparency /I {'true' if oi else 'false'} /K {'true' if ok else 'false'} >> "
                               f"/Resources << /XObject << /In {inner} 0 R >> /ExtGState << /Half << /ca 0.6 /CA 0.6 >> >> >>",
                               "0 0.6 0 rg 0 0 100 100 re f /Half gs /In Do 0.5 0.5 0 rg 90 90 50 50 re f")
            pdf.content = b"/Half gs /Out Do\n"
            pdf.resources = f"/XObject << /Out {outer} 0 R >> /ExtGState << /Half << /ca 0.8 /CA 0.8 >> >>"
            add(f"transparency/group-nested-{on}-in-{inn}", GR, [R, f"{S32} 11.4.7 (isolated and knockout groups), 11.6.6 (I and K)"], pdf)
    # single groups
    def one(cid, refs, group, content_gs="/Half gs", body="0 0 1 rg 20 20 60 60 re f 1 0 0 rg 50 50 40 40 re f", form_extra="", res_extra="", rows=GR):
        pdf = Pdf(f"{content_gs} /G Do\n")
        g = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency {group} >> {form_extra}", body)
        pdf.resources = f"/XObject << /G {g} 0 R >> /ExtGState << /Half << /ca 0.5 /CA 0.5 >> /Mul << /BM /Multiply >> /Opq << /ca 1 >> >> {res_extra}"
        add(f"transparency/{cid}", rows, [R] + refs, pdf)

    one("group-cs-devicergb", [f"{S32} Table 147 (CS: the group's colour space)"], "/CS /DeviceRGB")
    one("group-cs-devicegray", [f"{S32} Table 147 (CS)"], "/CS /DeviceGray")
    one("group-cs-devicecmyk", [f"{S32} Table 147 (CS)"], "/CS /DeviceCMYK")
    one("group-cs-iccbased", [f"{S32} Table 147 (CS: an ICC-based space)"], "/CS [/CalRGB << /WhitePoint [0.9505 1 1.089] >>]")
    one("group-opaque-plain-not-reported", [f"{S32} 11.6.6 (a group that cannot change the result needs no group)"], "/I false /K false", content_gs="/Opq gs")
    one("group-opaque-isolated", [f"{S32} 11.4.5 (isolated groups)"], "/I true", content_gs="/Opq gs")
    one("group-opaque-knockout", [f"{S32} 11.4.6 (knockout groups)"], "/K true", content_gs="/Opq gs")
    one("group-blend-multiply-at-do", [f"{S32} 11.6.6 (the blend mode in force at Do applies to the group as a whole)"], "", content_gs="/Mul gs")
    one("group-alpha-and-blend-at-do", [f"{S32} 11.6.6"], "/I true", content_gs="/Half gs /Mul gs")
    one("group-state-reset-inside", [f"{S32} 11.6.6 (inside a group the alpha constants, blend mode and soft mask start at their initial values)"], "/I true",
        body="0 0 1 rg 20 20 60 60 re f")
    one("group-matrix-and-bbox", [f"{S32} 8.10.1 (Matrix, BBox of a form)"], "/I true", form_extra="/Matrix [0.5 0 0 0.5 60 60]")
    one("group-fillstroke-inside", [f"{S32} 11.7.4.4"], "/K true", body="1 0 0 rg 0 0 1 RG 6 w 20 20 60 60 re B")
    # groups reached through a pattern, a Type 3 glyph and a nested form
    pdf = Pdf("/Half gs /Outer Do\n")
    g = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /I true >>", "0 0 1 rg 20 20 60 60 re f")
    outer = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 100 100] /Resources << /XObject << /G {g} 0 R >> >>", "1 0 0 rg 0 0 50 50 re f /G Do")
    pdf.resources = f"/XObject << /Outer {outer} 0 R >> /ExtGState << /Half << /ca 0.5 >> >>"
    add("transparency/group-inside-plain-form", GR, [R, f"{S32} 8.10 (a plain form that draws a group)"], pdf)
    pdf = Pdf("/Half gs /G Do /G Do\n")
    g = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /I true >>", "0 0 1 rg 20 20 60 60 re f")
    pdf.resources = f"/XObject << /G {g} 0 R >> /ExtGState << /Half << /ca 0.5 >> >>"
    add("transparency/group-drawn-twice", GR, [R], pdf)


# ---------------------------------------------------------------- soft masks (11.6.5.2)


def softmasks(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    SMK = "interpret.transparency.softmask"
    R = f"{S32} 11.6.5.2 (soft-mask dictionaries), Table 144"

    def sm(cid, refs, entries, group_cs="/CS /DeviceGray", body="1 g 0 0 50 100 re f 0.5 g 50 0 50 100 re f", pdfx=None, form_extra="", content=None, masked=None):
        pdf = pdfx or Pdf()
        g = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency {group_cs} >> {form_extra}", body)
        extra = entries(pdf) if callable(entries) else entries
        pdf.content = (content or "0.2 0.4 0.8 rg /M gs 0 0 100 100 re f\n").encode()
        pdf.resources = (f"/ExtGState << /M << /SMask << /Type /Mask {extra.replace('GGG', f'{g} 0 R')} >> >> >> "
                         "/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>")
        add(f"transparency/softmask-{cid}", SMK, [R] + refs, pdf, mask=masked)

    sm("luminosity-default", [f"{S32} Table 144 (S: Luminosity)"], "/S /Luminosity /G GGG")
    sm("alpha-default", [f"{S32} Table 144 (S: Alpha)"], "/S /Alpha /G GGG", body="0 g 0 0 50 100 re f")
    sm("bc-gray", [f"{S32} Table 144 (BC: the backdrop colour, in the group's colour space)"], "/S /Luminosity /G GGG /BC [0.25]")
    sm("bc-rgb", [f"{S32} Table 144 (BC)"], "/S /Luminosity /G GGG /BC [1 0.5 0]", group_cs="/CS /DeviceRGB", body="1 0 0 rg 0 0 50 100 re f")
    sm("bc-cmyk", [f"{S32} Table 144 (BC)"], "/S /Luminosity /G GGG /BC [0.1 0.2 0.3 0.4]", group_cs="/CS /DeviceCMYK", body="0 0 0 0 k 0 0 50 100 re f")
    sm("bc-absent-luminosity", [f"{S32} Table 144 (BC defaults to the colour space's initial colour: black)"], "/S /Luminosity /G GGG", group_cs="/CS /DeviceRGB")
    sm("bc-with-alpha-type", [f"{S32} Table 144 (BC applies to luminosity masks; an Alpha mask carries it unused)"], "/S /Alpha /G GGG /BC [0.5]", body="0 g 0 0 50 100 re f")
    sm("bc-no-group-colour-space", [f"{S32} Table 144 (BC without a group CS)"], "/S /Luminosity /G GGG /BC [0.75]", group_cs="")
    sm("tr-exponential-invert", [f"{S32} Table 144 (TR: a function applied to the mask values)"], "/S /Luminosity /G GGG /TR << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>")
    sm("tr-exponential-gamma", [f"{S32} Table 144 (TR)"], "/S /Luminosity /G GGG /TR << /FunctionType 2 /Domain [0 1] /C0 [0] /C1 [1] /N 2 >>")
    sm("tr-stitching", [f"{S32} Table 144 (TR)"], "/S /Luminosity /G GGG /TR << /FunctionType 3 /Domain [0 1] /Functions [ << /FunctionType 2 /Domain [0 1] /C0 [0] /C1 [1] /N 1 >> "
       "<< /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0.25] /N 1 >> ] /Bounds [0.5] /Encode [0 1 0 1] >>")
    def tr_sampled(pdf):
        t = pdf.stream("FunctionType 0 /Domain [0 1] /Range [0 1] /Size [5] /BitsPerSample 8", bytes([0, 64, 255, 64, 0]))
        return f"/S /Luminosity /G GGG /TR {t} 0 R"
    sm("tr-sampled", [f"{S32} Table 144 (TR: a sampled function)"], tr_sampled, pdfx=None)
    def tr_calc(pdf):
        t = pdf.stream("FunctionType 4 /Domain [0 1] /Range [0 1]", "{ dup mul }")
        return f"/S /Luminosity /G GGG /TR {t} 0 R"
    sm("tr-calculator", [f"{S32} Table 144 (TR: a PostScript calculator function)"], tr_calc)
    sm("tr-with-alpha-mask", [f"{S32} Table 144 (TR applies to alpha masks as well)"], "/S /Alpha /G GGG /TR << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>", body="0 g 0 0 50 100 re f")
    sm("bc-and-tr", [f"{S32} Table 144 (BC and TR together)"], "/S /Luminosity /G GGG /BC [0.5] /TR << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>")
    # geometry: the mask group is placed by the CTM at the gs operator and its own Matrix and BBox
    sm("ctm-at-gs", [f"{S32} 11.6.5.2 (the mask group's coordinates are those in force when the soft mask was set)"], "/S /Luminosity /G GGG",
       content="0.2 0.4 0.8 rg q 0.5 0 0 0.5 50 50 cm /M gs 0 0 100 100 re f Q 0 0 30 30 re f\n")
    sm("group-matrix", [f"{S32} 11.6.5.2, 8.10.1 (the form's Matrix applies to the mask group)"], "/S /Luminosity /G GGG", form_extra="/Matrix [1 0 0 1 40 40]")
    sm("applies-to-text-and-image", [f"{S32} 11.6.4.3 (the soft mask applies to every object painted while it is set)"], "/S /Luminosity /G GGG",
       content="0.2 0.4 0.8 rg /M gs BT /F1 40 Tf 10 20 Td (AB) Tj ET 0 0 60 10 re f\n", masked=["glyph_ids"])
    # soft mask set and reset around objects
    pdf = Pdf()
    g = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /CS /DeviceGray >>", "1 g 0 0 50 100 re f")
    pdf.content = b"0.2 0.4 0.8 rg q /M gs 0 0 100 100 re f Q 100 0 100 100 re f /M gs 0 100 100 100 re f\n"
    pdf.resources = f"/ExtGState << /M << /SMask << /Type /Mask /S /Luminosity /G {g} 0 R >> >> >>"
    add("transparency/softmask-restored-by-Q", SMK, [R, f"{S32} 8.4.2 (Q restores the soft mask of the graphics state)"], pdf)
    pdf = Pdf()
    g = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /CS /DeviceGray >>", "1 g 0 0 50 100 re f")
    pdf.content = b"0.2 0.4 0.8 rg /M gs 0 0 100 100 re f /Half gs 100 0 100 100 re f\n"
    pdf.resources = f"/ExtGState << /M << /SMask << /Type /Mask /S /Luminosity /G {g} 0 R >> >> /Half << /ca 0.5 >> >>"
    add("transparency/softmask-with-alpha-constant", SMK, [R, f"{S32} 11.6.4.3 (soft mask and alpha constant multiply)"], pdf)
    pdf = Pdf()
    g = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /CS /DeviceGray >>", "1 g 0 0 50 100 re f")
    pdf.content = b"/M gs /G2 Do\n"
    g2 = pdf.stream("Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency /I true >>", "0 0 1 rg 0 0 100 100 re f")
    pdf.resources = f"/ExtGState << /M << /SMask << /Type /Mask /S /Luminosity /G {g} 0 R >> >> >> /XObject << /G2 {g2} 0 R >>"
    add("transparency/softmask-on-group", SMK, [R, f"{S32} 11.6.4.3 (a soft mask applies to a group painted by Do as a whole)"], pdf)


# ---------------------------------------------------------------- optional content (8.11)


def optional_content(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    OCR = "interpret.optionalcontent"
    R = f"{S32} 8.11 (optional content)"
    COL = ["1 0 0", "0 1 0", "0 0 1", "1 1 0", "0 1 1", "1 0 1", "0.5 0.5 0.5", "0 0 0"]

    def ocgs(pdf, states):
        """OCGs named G0, G1, ... with the listed default states in the /D configuration; returns refs and the catalog text."""
        refs = [pdf.add(f"<< /Type /OCG /Name (G{i}) >>") for i in range(len(states))]
        on = " ".join(f"{r} 0 R" for r, s in zip(refs, states) if s)
        off = " ".join(f"{r} 0 R" for r, s in zip(refs, states) if not s)
        allg = " ".join(f"{r} 0 R" for r in refs)
        pdf.catalog_extra = f"/OCProperties << /OCGs [{allg}] /D << /BaseState /ON /ON [{on}] /OFF [{off}] >> >>"
        return refs

    # an OCMD policy over every state combination of two groups: (on,on), (on,off), (off,on), (off,off)
    for pol in ("AllOn", "AnyOn", "AllOff", "AnyOff"):
        pdf = Pdf()
        refs = ocgs(pdf, [True, True, False, False])
        ms = []
        for i, (a, b) in enumerate(((0, 1), (0, 2), (2, 0), (2, 3))):
            ms.append(pdf.add(f"<< /Type /OCMD /OCGs [{refs[a]} 0 R {refs[b]} 0 R] /P /{pol} >>"))
        pdf.resources = "/Properties << " + " ".join(f"/M{i} {r} 0 R" for i, r in enumerate(ms)) + " >>"
        pdf.content = "".join(f"/OC /M{i} BDC {COL[i]} rg {10 + 45 * i} 10 40 40 re f EMC\n" for i in range(4)).encode()
        add(f"oc/ocmd-policy-{pol.lower()}", OCR, [R, f"{S32} 8.11.2.2 (membership dictionaries: P = {pol})"], pdf)
    # default policy, single group (not an array), empty and missing OCGs
    pdf = Pdf()
    refs = ocgs(pdf, [True, False])
    m_def = pdf.add(f"<< /Type /OCMD /OCGs [{refs[0]} 0 R {refs[1]} 0 R] >>")
    m_one_on = pdf.add(f"<< /Type /OCMD /OCGs {refs[0]} 0 R >>")
    m_one_off = pdf.add(f"<< /Type /OCMD /OCGs {refs[1]} 0 R /P /AllOn >>")
    m_empty = pdf.add("<< /Type /OCMD /OCGs [] /P /AllOn >>")
    m_none = pdf.add("<< /Type /OCMD >>")
    pdf.resources = f"/Properties << /M0 {m_def} 0 R /M1 {m_one_on} 0 R /M2 {m_one_off} 0 R /M3 {m_empty} 0 R /M4 {m_none} 0 R >>"
    pdf.content = "".join(f"/OC /M{i} BDC {COL[i]} rg {10 + 35 * i} 10 30 40 re f EMC\n" for i in range(5)).encode()
    add("oc/ocmd-forms-of-ocgs", OCR, [R, f"{S32} Table 98 (OCGs: a dictionary or an array; P defaults to AnyOn; no groups: visible)"], pdf)
    # visibility expressions
    def ve_case(cid, ve_list, refs_desc):
        pdf = Pdf()
        r = ocgs(pdf, [True, False, True, False])      # G0 on, G1 off, G2 on, G3 off
        subs = []
        for i, e in enumerate(ve_list):
            for k in range(4):
                e = e.replace(f"<G{k}>", f"{r[k]} 0 R")
            subs.append(pdf.add(f"<< /Type /OCMD /VE {e} >>"))
        pdf.resources = "/Properties << " + " ".join(f"/V{i} {s} 0 R" for i, s in enumerate(subs)) + " >>"
        pdf.content = "".join(f"/OC /V{i} BDC {COL[i]} rg {10 + 45 * i} 10 40 40 re f EMC\n" for i in range(len(ve_list))).encode()
        add(f"oc/ve-{cid}", OCR, [R, f"{S32} 8.11.2.2, Table 99 (visibility expressions: {refs_desc})"], pdf)

    ve_case("and", ["[/And <G0> <G2>]", "[/And <G0> <G1>]", "[/And <G1> <G3>]", "[/And <G0>]"], "And")
    ve_case("or", ["[/Or <G0> <G1>]", "[/Or <G1> <G3>]", "[/Or <G1> <G2> <G3>]", "[/Or <G3>]"], "Or")
    ve_case("not", ["[/Not <G0>]", "[/Not <G1>]", "[/Not [/Not <G0>]]"], "Not")
    ve_case("nested", ["[/And [/Or <G0> <G1>] [/Not <G3>]]", "[/Or [/And <G0> <G1>] [/And <G2> [/Not <G3>]]]", "[/And [/Not [/Or <G1> <G3>]] <G0> <G2>]",
                       "[/Not [/And [/Or <G0> <G1>] [/Or <G2> <G3>]]]"], "nested expressions")
    ve_case("overrides-ocgs-and-p", ["[/Not <G0>]"], "VE takes precedence over OCGs and P")
    pdf = Pdf()
    r = ocgs(pdf, [True, False])
    both = pdf.add(f"<< /Type /OCMD /OCGs [{r[0]} 0 R] /P /AllOff /VE [/Or {r[0]} 0 R {r[1]} 0 R] >>")
    pdf.resources = f"/Properties << /V {both} 0 R >>"
    pdf.content = b"/OC /V BDC 1 0 0 rg 10 10 40 40 re f EMC\n"
    add("oc/ve-takes-precedence-over-p", OCR, [R, f"{S32} Table 98 (if VE is present, OCGs and P are ignored)"], pdf)
    # nested optional content
    def nest(cid, outer_on, inner_on, mid_plain=False):
        pdf = Pdf()
        r = ocgs(pdf, [outer_on, inner_on])
        pdf.resources = f"/Properties << /A {r[0]} 0 R /B {r[1]} 0 R >>"
        inner = "/OC /B BDC 0 1 0 rg 60 10 40 40 re f EMC"
        mid = f"/Span BMC {inner} EMC" if mid_plain else inner
        pdf.content = f"/OC /A BDC 1 0 0 rg 10 10 40 40 re f {mid} 0 0 1 rg 110 10 40 40 re f EMC 0.5 g 160 10 30 40 re f\n".encode()
        add(f"oc/nested-outer-{'on' if outer_on else 'off'}-inner-{'on' if inner_on else 'off'}{'-through-plain-mc' if mid_plain else ''}", OCR,
            [R, f"{S32} 8.11.3.2 (nested optional content: content is visible only when every enclosing group is)"], pdf)

    for o in (True, False):
        for i in (True, False):
            nest("", o, i)
    nest("", False, True, mid_plain=True)
    nest("", True, False, mid_plain=True)
    # form and image XObjects with /OC, and the same group used twice
    pdf = Pdf()
    r = ocgs(pdf, [True, False])
    f_on = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 40 40] /OC {r[0]} 0 R", "1 0 0 rg 0 0 40 40 re f")
    f_off = pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 40 40] /OC {r[1]} 0 R", "0 1 0 rg 0 0 40 40 re f")
    im_off = pdf.stream(f"Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /OC {r[1]} 0 R", bytes([128]))
    im_on = pdf.stream(f"Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /OC {r[0]} 0 R", bytes([200]))
    pdf.resources = f"/XObject << /FOn {f_on} 0 R /FOff {f_off} 0 R /IOff {im_off} 0 R /IOn {im_on} 0 R >>"
    pdf.content = ("q 1 0 0 1 10 10 cm /FOn Do Q q 1 0 0 1 60 10 cm /FOff Do Q q 40 0 0 40 110 10 cm /IOff Do Q q 40 0 0 40 150 10 cm /IOn Do Q\n").encode()
    add("oc/xobject-oc-entry", OCR, [R, f"{S32} 8.11.3.3 (optional content in XObjects: the OC entry of a form or image)"], pdf)
    # content in the hidden region still updates the graphics state
    pdf = Pdf()
    r = ocgs(pdf, [False])
    pdf.resources = f"/Properties << /A {r[0]} 0 R >>"
    pdf.content = b"/OC /A BDC 1 0 0 rg 4 w 0 1 0 RG 10 10 40 40 re B EMC 20 60 40 40 re B\n"
    add("oc/hidden-content-sets-state", OCR, [R, f"{S32} 8.11.3.2 (hidden content is not drawn; the state operators in it still take effect)"], pdf)
    # hidden group with marked-content properties inline (not an OC) is not optional
    pdf = Pdf()
    r = ocgs(pdf, [False])
    pdf.resources = f"/Properties << /A {r[0]} 0 R >>"
    pdf.content = b"/Layer << /Name (G0) >> BDC 1 0 0 rg 10 10 40 40 re f EMC /OC << /Type /OCG /Name (G0) >> BDC 0 1 0 rg 60 10 40 40 re f EMC\n"
    add("oc/inline-properties-are-not-layers", OCR, [R, f"{S32} 14.6.2 (a property list given inline is not a resource: an inline OCG dictionary is not a configured group)"], pdf)
    # override of the configuration, applied to an OCMD and a VE
    pdf = Pdf()
    r = ocgs(pdf, [True, False])
    m0 = pdf.add(f"<< /Type /OCMD /OCGs [{r[0]} 0 R {r[1]} 0 R] /P /AllOn >>")
    m1 = pdf.add(f"<< /Type /OCMD /VE [/Or {r[1]} 0 R [/Not {r[0]} 0 R]] >>")
    pdf.resources = f"/Properties << /A {r[0]} 0 R /B {r[1]} 0 R /M0 {m0} 0 R /M1 {m1} 0 R >>"
    pdf.content = ("/OC /A BDC 1 0 0 rg 10 10 40 40 re f EMC /OC /B BDC 0 1 0 rg 60 10 40 40 re f EMC "
                   "/OC /M0 BDC 0 0 1 rg 110 10 40 40 re f EMC /OC /M1 BDC 1 1 0 rg 160 10 30 40 re f EMC\n").encode()
    for label, ov in (("show-b", {"show": ["G1"]}), ("hide-a", {"hide": ["G0"]}), ("show-b-hide-a", {"show": ["G1"], "hide": ["G0"]}), ("hide-b-already-off", {"hide": ["G1"]})):
        add(f"oc/override-membership-{label}", ["interpret.option.optionalcontent", OCR], [R, "the caller's override decides a group's visibility, including inside OCMD policies and expressions"],
            pdf, args={"options": {"oc_override": ov}}, requires=["interpret:ocoverride"])


# ---------------------------------------------------------------- text render modes with clipping (9.3.6)


def text_clip(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    TS = "interpret.text.state"
    R = f"{S32} 9.3.6 (text rendering mode), Table 106, 9.4.3"
    FONT = "/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>"
    WASH = "0.2 0.4 0.8 rg 0 0 200 200 re f\n"
    modes = {4: "fill, then add to the clip", 5: "stroke, then add to the clip", 6: "fill, stroke, then add to the clip", 7: "add to the clip only"}
    for mode, what in modes.items():
        S(f"text/mode-{mode}-clip", TS, [R, f"{S32} 9.3.6 (mode {mode}: {what}; the clip takes effect at ET)"],
          f"0.8 0.2 0.1 rg 0 0.5 0 RG 1 w q BT /F1 60 Tf 10 100 Td {mode} Tr (AB) Tj ET {WASH}Q 1 g 0 0 10 10 re f\n", FONT, mask=["glyph_ids"])
    S("text/mode-7-clip-multiple-shows", TS, [R, f"{S32} 9.3.6 (the clip is the union of every glyph shown in the text object)"],
      f"q BT /F1 50 Tf 10 120 Td 7 Tr (A) Tj 0 -60 Td (B) Tj 80 0 Td [(A) -500 (B)] TJ ET {WASH}Q\n", FONT, mask=["glyph_ids"])
    S("text/mode-7-clip-two-text-objects", TS, [R, f"{S32} 9.3.6 (each text object intersects the clip once: two objects nest)"],
      f"q BT /F1 120 Tf 5 70 Td 7 Tr (AB) Tj ET BT /F1 120 Tf 25 70 Td 7 Tr (A) Tj ET {WASH}Q\n", FONT, mask=["glyph_ids"])
    S("text/mode-mixed-in-one-object", TS, [R, f"{S32} 9.3.6 (only the glyphs shown in a clipping mode join the clip)"],
      f"q BT /F1 50 Tf 10 100 Td 0 Tr (A) Tj 7 Tr (B) Tj 3 Tr (A) Tj 4 Tr (B) Tj ET {WASH}Q\n", FONT, mask=["glyph_ids"])
    S("text/mode-7-then-q-restores-clip", TS, [R, f"{S32} 8.4.2 (Q restores the clip a text object added)"],
      f"q BT /F1 60 Tf 10 100 Td 7 Tr (AB) Tj ET Q {WASH}", FONT, mask=["glyph_ids"])
    S("text/mode-7-inside-existing-clip", TS, [R, f"{S32} 9.3.6 (the text clip intersects the clip already in force)"],
      f"q 0 0 60 200 re W n BT /F1 60 Tf 10 100 Td 7 Tr (AB) Tj ET {WASH}Q\n", FONT, mask=["glyph_ids"])
    S("text/mode-7-with-text-matrix-and-rise", TS, [R, f"{S32} 9.4.2 (Tm), 9.3.7 (Ts): the clip follows the glyph positions"],
      f"q BT /F1 40 Tf 0.8 0.6 -0.6 0.8 40 60 Tm 7 Tr 10 Ts (AB) Tj ET {WASH}Q\n", FONT, mask=["glyph_ids"])
    S("text/mode-4-stroke-colour-and-line-width", TS, [R, f"{S32} 9.3.6, 8.4.3.2 (stroke state used by the stroking modes)"],
      f"q BT /F1 60 Tf 10 100 Td 0.5 g 3 w 1 0 0 RG 6 Tr (AB) Tj ET {WASH}Q\n", FONT, mask=["glyph_ids"])
    S("text/mode-5-with-tz-and-tc", TS, [R, f"{S32} 9.3.4 (Tc), 9.3.5 (Tz)"],
      f"q BT /F1 40 Tf 10 100 Td 5 Tr 5 Tc 50 Tz (ABA) Tj ET {WASH}Q\n", FONT, mask=["glyph_ids"])
