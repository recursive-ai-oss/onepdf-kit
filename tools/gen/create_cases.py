"""Cases of the `create` suite: content drawn by the builder, stamps, images, gradients, forms and the streaming writer.

Each drawing case lists the builder calls and a reference content stream that states the same drawing in operators. The
recorder interprets both the reference and the saved page (ISO 32000-2 clauses 8 to 11), so a difference in the page's
geometry, colour, line state or transparency fails the case; how the library spells the operators does not matter.
"""

from __future__ import annotations

from gen import create_common as cc
from gen.create_common import ISO, case, drawn_ref

SPECS: list = []
OP = "compose"


def draw(calls, target=None, **kw):
    return {"do": "draw", "target": target or {"page": 0}, "calls": calls, **kw}


def G(cid, rows, refs, calls, content, *, res="", build=None, target=None, mask=None, steps_before=(), **kw):
    """A drawing case: `calls` on page 0 of a new 200 x 200 page, compared with `content` as a reference."""
    files, drawn = drawn_ref(content, res, build=build, mask=mask)
    steps = list(steps_before) + [draw(calls, target)]
    case(SPECS, f"content/{cid}", "create", rows, refs, steps, op=OP, files={**files, **kw.pop("files", {})}, drawn=drawn, **kw)


def c(op, *a, **k):
    d = {"op": op}
    if a:
        d["a"] = list(a)
    d.update(k)
    return d


REF_GS = f"{ISO} 8.3 (graphics state), 8.4 (graphics state parameters)"
REF_PATH = f"{ISO} 8.5 (path construction and painting)"


def paths():
    G("path/line-curve-close", "create.content.path", [REF_PATH + " 8.5.2.1, 8.5.2.2"],
      [c("move_to", 20, 20), c("line_to", 120, 30), c("curve_to", 150, 60, 160, 120, 100, 150), c("line_to", 30, 100), c("close_path"), c("stroke")],
      "20 20 m 120 30 l 150 60 160 120 100 150 c 30 100 l h S")
    G("path/rectangle", "create.content.path", [REF_PATH + " 8.5.2.3 (re)"],
      [c("rect", 10, 20, 100, 50), c("fill")], "10 20 100 50 re f")
    G("path/rectangle-negative-size", "create.content.path", [REF_PATH + " 8.5.2.3: the operands are x y width height and may be negative"],
      [c("rect", 110, 70, -100, -50), c("fill")], "110 70 -100 -50 re f")
    G("path/end-path-with-clip", "create.content.path", [REF_PATH + " 8.5.3.1 (n ends a path without painting it)"],
      [c("rect", 0, 0, 50, 50), c("clip"), c("end_path"), c("rect", 0, 0, 200, 200), c("fill")], "0 0 50 50 re W n 0 0 200 200 re f")
    G("path/end-path-discards", "create.content.path", [REF_PATH + " 8.5.3.1"],
      [c("rect", 0, 0, 50, 50), c("end_path"), c("rect", 100, 100, 20, 20), c("fill")], "0 0 50 50 re n 100 100 20 20 re f")


def paint():
    p = "10 10 m 90 10 l 90 90 l 10 90 l h 40 40 m 60 40 l 60 60 l 40 60 l h"
    mv = [c("move_to", 10, 10), c("line_to", 90, 10), c("line_to", 90, 90), c("line_to", 10, 90), c("close_path"),
          c("move_to", 40, 40), c("line_to", 60, 40), c("line_to", 60, 60), c("line_to", 40, 60), c("close_path")]
    G("paint/fill-nonzero", "create.content.paint", [REF_PATH + " 8.5.3.3.2 (nonzero winding number rule)"], mv + [c("fill")], p + " f")
    G("paint/fill-even-odd", "create.content.paint", [REF_PATH + " 8.5.3.3.3 (even-odd rule)"], mv + [c("fill", even_odd=True)], p + " f*")
    G("paint/stroke", "create.content.paint", [REF_PATH], mv + [c("stroke")], p + " S")
    G("paint/fill-stroke-nonzero", "create.content.paint", [REF_PATH + " 8.5.3 (B)"],
      [c("fill_rgb", 1, 0, 0), c("stroke_rgb", 0, 0, 1)] + mv + [c("fill_stroke")], "1 0 0 rg 0 0 1 RG " + p + " B")
    G("paint/fill-stroke-even-odd", "create.content.paint", [REF_PATH + " 8.5.3 (B*)"],
      [c("fill_rgb", 1, 0, 0), c("stroke_rgb", 0, 0, 1)] + mv + [c("fill_stroke", even_odd=True)], "1 0 0 rg 0 0 1 RG " + p + " B*")
    G("paint/clip-nonzero", "create.content.paint", [REF_PATH + " 8.5.4 (clipping path operators)"],
      mv + [c("clip"), c("end_path"), c("rect", 0, 0, 200, 200), c("fill")], p + " W n 0 0 200 200 re f")
    G("paint/clip-even-odd", "create.content.paint", [REF_PATH + " 8.5.4 (W*)"],
      mv + [c("clip", even_odd=True), c("end_path"), c("rect", 0, 0, 200, 200), c("fill")], p + " W* n 0 0 200 200 re f")


def color():
    G("color/fill-gray-rgb-cmyk", "create.content.color", [f"{ISO} 8.6.4 (device colour spaces)"],
      [c("fill_gray", 0.25), c("rect", 0, 0, 20, 20), c("fill"), c("fill_rgb", 0.1, 0.5, 0.9), c("rect", 30, 0, 20, 20), c("fill"),
       c("fill_cmyk", 0.1, 0.2, 0.3, 0.4), c("rect", 60, 0, 20, 20), c("fill")],
      "0.25 g 0 0 20 20 re f 0.1 0.5 0.9 rg 30 0 20 20 re f 0.1 0.2 0.3 0.4 k 60 0 20 20 re f")
    G("color/stroke-gray-rgb-cmyk", "create.content.color", [f"{ISO} 8.6.4"],
      [c("stroke_gray", 0.25), c("rect", 0, 0, 20, 20), c("stroke"), c("stroke_rgb", 0.1, 0.5, 0.9), c("rect", 30, 0, 20, 20), c("stroke"),
       c("stroke_cmyk", 0.1, 0.2, 0.3, 0.4), c("rect", 60, 0, 20, 20), c("stroke")],
      "0.25 G 0 0 20 20 re S 0.1 0.5 0.9 RG 30 0 20 20 re S 0.1 0.2 0.3 0.4 K 60 0 20 20 re S")
    G("color/components-clamped", "create.content.color", ["the library clamps components to 0..1 (docs/content-creation.md, Builders)"],
      [c("fill_rgb", 1.5, -0.5, 0.5), c("rect", 0, 0, 20, 20), c("fill")], "1 0 0.5 rg 0 0 20 20 re f")
    reg = lambda pdf: None  # noqa: E731
    G("color/registration", "create.content.color", [f"{ISO} 8.6.6.3 (Separation /All is the registration colour)"],
      [c("fill_registration"), c("rect", 0, 0, 20, 20), c("fill"), c("stroke_registration"), c("rect", 30, 0, 20, 20), c("stroke")],
      "/CS0 cs 1 sc 0 0 20 20 re f /CS0 CS 1 SC 30 0 20 20 re S",
      res="/ColorSpace << /CS0 [/Separation /All /DeviceGray << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>] >>")


def lines():
    G("line/width-cap-join-miter", "create.content.line", [REF_GS + " 8.4.3.2 to 8.4.3.5"],
      [c("line_width", 6), c("line_cap", mode="round"), c("line_join", mode="bevel"), c("miter_limit", 3),
       c("move_to", 20, 20), c("line_to", 100, 20), c("line_to", 100, 80), c("stroke")],
      "6 w 1 J 2 j 3 M 20 20 m 100 20 l 100 80 l S")
    G("line/cap-butt-square", "create.content.line", [REF_GS + " 8.4.3.3"],
      [c("line_width", 6), c("line_cap", mode="projecting_square"), c("move_to", 20, 20), c("line_to", 100, 20), c("stroke"),
       c("line_cap", mode="butt"), c("move_to", 20, 40), c("line_to", 100, 40), c("stroke")],
      "6 w 2 J 20 20 m 100 20 l S 0 J 20 40 m 100 40 l S")
    G("line/join-miter-round", "create.content.line", [REF_GS + " 8.4.3.4"],
      [c("line_join", mode="round"), c("move_to", 20, 20), c("line_to", 60, 60), c("line_to", 100, 20), c("stroke"),
       c("line_join", mode="miter"), c("move_to", 20, 100), c("line_to", 60, 140), c("line_to", 100, 100), c("stroke")],
      "1 j 20 20 m 60 60 l 100 20 l S 0 j 20 100 m 60 140 l 100 100 l S")
    G("line/dash", "create.content.line", [REF_GS + " 8.4.3.6 (line dash pattern)"],
      [c("dash", lengths=[4, 2], phase=1), c("move_to", 10, 10), c("line_to", 190, 10), c("stroke"),
       c("dash", lengths=[], phase=0), c("move_to", 10, 30), c("line_to", 190, 30), c("stroke")],
      "[4 2] 1 d 10 10 m 190 10 l S [] 0 d 10 30 m 190 30 l S")


def transform():
    G("transform/save-restore", "create.content.transform", [REF_GS + " 8.4.2 (q and Q)"],
      [c("save"), c("fill_rgb", 1, 0, 0), c("line_width", 5), c("restore"), c("rect", 0, 0, 20, 20), c("fill"), c("rect", 30, 0, 20, 20), c("stroke")],
      "q 1 0 0 rg 5 w Q 0 0 20 20 re f 30 0 20 20 re S")
    G("transform/transform-matrix", "create.content.transform", [REF_GS + " 8.3.4 (cm)"],
      [c("transform", 2, 0, 0.5, 1, 10, 20), c("rect", 0, 0, 30, 30), c("fill")], "2 0 0.5 1 10 20 cm 0 0 30 30 re f")
    G("transform/translate", "create.content.transform", [REF_GS + " 8.3.4"],
      [c("translate", 40, 50), c("rect", 0, 0, 30, 30), c("fill")], "1 0 0 1 40 50 cm 0 0 30 30 re f")
    G("transform/scale", "create.content.transform", [REF_GS + " 8.3.4"],
      [c("scale", 2, 3), c("rect", 5, 5, 30, 30), c("fill")], "2 0 0 3 0 0 cm 5 5 30 30 re f")
    G("transform/rotate-30", "create.content.transform", [REF_GS + " 8.3.4: a rotation by q is [cos q sin q -sin q cos q 0 0]"],
      [c("rotate", 30), c("rect", 50, 0, 30, 30), c("fill")], "0.8660254 0.5 -0.5 0.8660254 0 0 cm 50 0 30 30 re f")
    G("transform/rotate-90-exact", "create.content.transform", [REF_GS + " 8.3.4 (the library writes multiples of 90 degrees exactly)"],
      [c("rotate", 90), c("rect", 50, 0, 30, 30), c("fill")], "0 1 -1 0 0 0 cm 50 0 30 30 re f")
    G("transform/composition-order", "create.content.transform", [REF_GS + " 8.3.4: each cm is applied before the earlier ones"],
      [c("translate", 100, 0), c("scale", 2, 2), c("rect", 0, 0, 10, 10), c("fill")], "1 0 0 1 100 0 cm 2 0 0 2 0 0 cm 0 0 10 10 re f")


def build():
    paths(); paint(); color(); lines(); transform()


def cases():
    from gen import create_cases5, create_cases6
    SPECS.clear()
    build()
    return list(SPECS) + create_cases5.cases() + create_cases6.cases()


# ---- transparency, text, markers, forms ---------------------------------------------------------------------------

CR = "/Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding"
CRES = f"/Font << /F1 << {CR} >> >>"
REF_TRANSP = f"{ISO} 11 (transparency)"
REF_TEXT = f"{ISO} 9 (text)"


def transparency():
    gs = lambda body: f"/ExtGState << /G0 << {body} >> >>"  # noqa: E731
    rect = [c("rect", 0, 0, 50, 50), c("fill"), c("rect", 60, 0, 50, 50), c("stroke")]
    ref = "/G0 gs 0 0 50 50 re f 60 0 50 50 re S"
    G("transparency/opacity-both", "create.content.transparency", [REF_TRANSP + " 11.6.4.4 (CA and ca)"], [c("opacity", 0.4)] + rect, ref, res=gs("/ca 0.4 /CA 0.4"))
    G("transparency/opacity-fill", "create.content.transparency", [REF_TRANSP], [c("fill_opacity", 0.3)] + rect, ref, res=gs("/ca 0.3"))
    G("transparency/opacity-stroke", "create.content.transparency", [REF_TRANSP], [c("stroke_opacity", 0.6)] + rect, ref, res=gs("/CA 0.6"))
    for bm in ("Multiply", "Screen", "Overlay", "Darken", "Lighten", "ColorDodge", "ColorBurn", "HardLight", "SoftLight", "Difference", "Exclusion"):
        G(f"transparency/blend-{bm.lower()}", "create.content.transparency", [REF_TRANSP + " 11.3.5 (blend modes)"], [c("blend", mode=bm)] + rect, ref, res=gs(f"/BM /{bm}"))
    G("transparency/blend-normal-resets", "create.content.transparency", [REF_TRANSP], [c("blend", mode="multiply"), c("blend", mode="normal")] + rect, ref, res=gs("/BM /Normal"))

    def mask_form(kind):
        def build(pdf):
            n = pdf.stream("/Type /XObject /Subtype /Form /BBox [0 0 200 200] /Group << /S /Transparency /CS /DeviceGray >>", "0.5 g 0 0 100 100 re f", number=None)
            pdf.resources += f" /ExtGState << /G0 << /SMask << /Type /Mask /S /{kind} /G {n} 0 R >> >> >>"
        return build
    for kind, name in (("Alpha", "alpha"), ("Luminosity", "luminosity")):
        G(f"transparency/soft-mask-{name}", "create.content.transparency", [REF_TRANSP + " 11.6.5 (soft-mask dictionaries)"],
          [c("save"), c("soft_mask", form="m", kind=kind.lower()), c("fill_rgb", 1, 0, 0), c("rect", 0, 0, 200, 200), c("fill"), c("restore")],
          "q /G0 gs 1 0 0 rg 0 0 200 200 re f Q", build=mask_form(kind),
          steps_before=[{"do": "draw", "target": {"form": [0, 0, 200, 200], "group": {"isolated": True}}, "as": "m",
                         "calls": [c("fill_gray", 0.5), c("rect", 0, 0, 100, 100), c("fill")]}])
    G("transparency/soft-mask-cleared", "create.content.transparency", [REF_TRANSP + " 11.6.5 (/SMask /None)"],
      [c("soft_mask", form="m", kind="luminosity"), c("clear_soft_mask"), c("fill_rgb", 1, 0, 0), c("rect", 0, 0, 100, 100), c("fill")],
      "/G0 gs 1 0 0 rg 0 0 100 100 re f", res="/ExtGState << /G0 << /SMask /None >> >>",
      steps_before=[{"do": "draw", "target": {"form": [0, 0, 200, 200], "group": {"isolated": True}}, "as": "m", "calls": [c("fill_gray", 0.5), c("rect", 0, 0, 100, 100), c("fill")]}])


def text():
    fnt = {"do": "std_font", "name": "Courier", "as": "cr"}
    use = lambda size: c("font", var="cr", size=size)  # noqa: E731
    G("text/draw-text-at-point", "create.content.text", [REF_TEXT + " 9.4 (text objects)", "Adobe Core 14 AFM: Courier advance 600"],
      [use(10), c("draw_text", 20, 100, text="Hello World")], "BT /F1 10 Tf 20 100 Td (Hello World) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    G("text/draw-text-matrix", "create.content.text", [REF_TEXT + " 9.4.2 (Tm)"],
      [use(10), c("draw_text", 0.5, 0.5, -0.5, 0.5, 50, 60, text="Hi")], "BT /F1 10 Tf 0.5 0.5 -0.5 0.5 50 60 Tm (Hi) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    for al, off in (("left", 0), ("center", 20), ("right", 40)):
        # Courier at 10 pt: 5 characters are 30 pt wide, so a 70 pt span leaves 40 pt
        G(f"text/aligned-{al}", "create.content.text", [REF_TEXT, "Adobe Core 14 AFM: Courier advance 600"],
          [use(10), c("draw_text_aligned", 10, 100, 70, text="abcde", align=al)], f"BT /F1 10 Tf {10 + off} 100 Td (abcde) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    # the last line of a justified paragraph stays left aligned (docs/content-creation.md, Text)
    G("text/aligned-justify-single-line", "create.content.text", [REF_TEXT, "docs/content-creation.md: the last line of a paragraph stays left aligned"],
      [use(10), c("draw_text_aligned", 10, 100, 70, text="ab cd", align="justify")], "BT /F1 10 Tf 10 100 Td (ab cd) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    top = "docs/content-creation.md, Text: the box spans y to y + height; the first baseline is one ascent (Courier 629) below the top, lines size * lineSpacing apart"
    G("text/box-wraps-and-aligns", "create.content.text", [REF_TEXT, top],
      [use(10), c("draw_text_box", 10, 50, 60, 100, text="aaaa bbbb cccc dd", align="left", line_spacing=1.5)],
      "BT /F1 10 Tf 10 143.71 Td (aaaa bbbb) Tj 1 0 0 1 10 128.71 Tm (cccc dd) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"],
      report={2: {"results": [None, "re:^\\s*$"]}})
    G("text/box-leftover-returned", "create.content.text", [REF_TEXT, "docs/content-creation.md: DrawTextBox returns the text that did not fit", top],
      [use(10), c("draw_text_box", 10, 110, 60, 40, text="aaaa bbbb cccc dddd eeee ffff gggg hhhh", align="left", line_spacing=1.2)],
      "BT /F1 10 Tf 10 143.71 Td (aaaa bbbb) Tj 1 0 0 1 10 131.71 Tm (cccc dddd) Tj 1 0 0 1 10 119.71 Tm (eeee ffff) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"],
      report={2: {"results": [None, "re:^\\s*gggg hhhh\\s*$"]}})
    G("text/box-right-aligned", "create.content.text", [REF_TEXT, top], [use(10), c("draw_text_box", 10, 50, 40, 100, text="ab cdefg", align="right", line_spacing=1.2)],
      "BT /F1 10 Tf 38 143.71 Td (ab) Tj 1 0 0 1 20 131.71 Tm (cdefg) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    G("text/box-centered", "create.content.text", [REF_TEXT, top], [use(10), c("draw_text_box", 10, 50, 40, 100, text="ab cdefg", align="center", line_spacing=1.2)],
      "BT /F1 10 Tf 24 143.71 Td (ab) Tj 1 0 0 1 15 131.71 Tm (cdefg) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    G("text/box-justified", "create.content.text", [REF_TEXT, "docs/content-creation.md: justified lines widen word gaps; the last line stays left aligned", top],
      [use(10), c("draw_text_box", 10, 50, 60, 100, text="aa bbb cc ddd", align="justify", line_spacing=1.2)],
      "BT /F1 10 Tf 3 Tw 10 143.71 Td (aa bbb cc) Tj 0 Tw 1 0 0 1 10 131.71 Tm (ddd) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    # measurements come from the Adobe Core 14 AFMs: Courier 600 per glyph; Helvetica H 722 e 556 l 222 o 556
    case(SPECS, "text/measure-and-wrap", "create", "create.content.text", [REF_TEXT, "Adobe Core 14 AFM (Courier 600, Helvetica widths)"],
         [fnt, {"do": "std_font", "name": "Helvetica", "as": "hv", "measure": [{"text": "Hello", "size": 12}, {"text": "", "size": 12}]},
          draw([use(10), c("measure_text", text="abcde"), c("wrap_text", 60, text="aaaa bbbb cccc dd"), c("wrap_text", 60, text="abcdefghijklmnop"),
                c("wrap_text", 60, text="one\ntwo"), c("query", what="font_size"), c("query", what="font_base"),
                c("font", var="hv", size=12), c("measure_text", text="Hello")])],
         op=OP, report={2: {"base_font": "Helvetica", "ascent": 0.718, "descent": -0.207, "measured": [27.336, 0]},
                        3: {"results": [None, 30.0, ["aaaa bbbb", "cccc dd"], ["abcdefghij", "klmnop"], ["one", "two"], 10, "Courier", None, 27.336]}})
    case(SPECS, "text/standard-font-metrics", "create", "create.font.standard", [REF_TEXT, "Adobe Core 14 AFM: ascender and descender"],
         [{"do": "std_font", "name": n, "as": n, "measure": [{"text": "A", "size": 1000}]} for n in ("Courier", "Times-Roman", "Helvetica", "Courier-Bold")],
         op=OP, report={1: {"base_font": "Courier", "ascent": 0.629, "descent": -0.157, "measured": [600]},
                        2: {"base_font": "Times-Roman", "ascent": 0.683, "descent": -0.217, "measured": [722]},
                        3: {"base_font": "Helvetica", "ascent": 0.718, "descent": -0.207, "measured": [667]},
                        4: {"base_font": "Courier-Bold", "measured": [600]}})


def textstate():
    fnt = {"do": "std_font", "name": "Courier", "as": "cr"}
    use = c("font", var="cr", size=10)
    G("textstate/character-spacing", "create.content.textstate", [REF_TEXT + " 9.3.2 (Tc)"], [use, c("char_spacing", 2), c("draw_text", 20, 100, text="abc")],
      "BT /F1 10 Tf 2 Tc 20 100 Td (abc) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    G("textstate/word-spacing", "create.content.textstate", [REF_TEXT + " 9.3.3 (Tw)"], [use, c("word_spacing", 5), c("draw_text", 20, 100, text="ab cd")],
      "BT /F1 10 Tf 5 Tw 20 100 Td (ab cd) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])
    for mode, n in (("fill", 0), ("stroke", 1), ("fill_stroke", 2), ("invisible", 3), ("fill_clip", 4), ("stroke_clip", 5), ("fill_stroke_clip", 6), ("clip", 7)):
        G(f"textstate/render-mode-{mode.replace('_', '-')}", "create.content.textstate", [REF_TEXT + " 9.3.6 (Tr)"],
          [use, c("fill_rgb", 1, 0, 0), c("stroke_rgb", 0, 0, 1), c("render_mode", mode=mode), c("draw_text", 20, 100, text="ab")],
          f"1 0 0 rg 0 0 1 RG BT /F1 10 Tf {n} Tr 20 100 Td (ab) Tj ET", res=CRES, steps_before=[fnt], mask=["glyph_ids"])


def markers():
    G("markers/marked-content-bmc-bdc", "create.content.markers", [f"{ISO} 14.6.1 (BMC, BDC)"],
      [c("begin_mc", tag="P"), c("rect", 0, 0, 10, 10), c("fill"), c("end_mc"), c("begin_mc", tag="Figure", mcid=7), c("rect", 20, 0, 10, 10), c("fill"), c("end_mc")],
      "/P BMC 0 0 10 10 re f EMC /Figure << /MCID 7 >> BDC 20 0 10 10 re f EMC")
    G("markers/artifact-types", "create.content.markers", [f"{ISO} 14.8.2.2 (artifacts)"],
      [c("artifact", type="pagination", subtype="footer", bbox=[0, 0, 50, 10]), c("rect", 0, 0, 10, 10), c("fill"), c("end_mc"),
       c("artifact", type="layout"), c("rect", 20, 0, 10, 10), c("fill"), c("end_mc"),
       c("artifact", type="page"), c("end_mc"), c("artifact", type="background"), c("end_mc"),
       c("artifact", type="pagination", subtype="header"), c("end_mc"), c("artifact", type="pagination", subtype="watermark"), c("end_mc")],
      "/Artifact << /Type /Pagination /Subtype /Footer /BBox [0 0 50 10] >> BDC 0 0 10 10 re f EMC /Artifact << /Type /Layout >> BDC 20 0 10 10 re f EMC "
      "/Artifact << /Type /Page >> BDC EMC /Artifact << /Type /Background >> BDC EMC /Artifact << /Type /Pagination /Subtype /Header >> BDC EMC "
      "/Artifact << /Type /Pagination /Subtype /Watermark >> BDC EMC")
    G("markers/span-attributes", "create.content.markers", [f"{ISO} 14.9.4 (replacement text), 14.9.3 (alternate descriptions), 14.9.2 (language), 14.9.5 (expansion)"],
      [c("span", actual="fi", alt="a figure", lang="en-US", expansion="Figure"), c("rect", 0, 0, 10, 10), c("fill"), c("end_mc")],
      "/Span << /ActualText (fi) /Alt (a figure) /Lang (en-US) /E (Figure) >> BDC 0 0 10 10 re f EMC")
    G("markers/span-only-actual-text", "create.content.markers", [f"{ISO} 14.9.4"],
      [c("span", actual="x"), c("rect", 0, 0, 10, 10), c("fill"), c("end_mc")], "/Span << /ActualText (x) >> BDC 0 0 10 10 re f EMC")
    G("markers/open-sequence-closed-by-commit", "create.content.markers", ["docs/content-creation.md: Commit closes whatever is still open"],
      [c("begin_mc", tag="P"), c("rect", 0, 0, 10, 10), c("fill"), c("save")], "/P BMC 0 0 10 10 re f EMC")
    case(SPECS, "markers/depth-tracking", "create", "create.content.markers", ["docs/content-creation.md: marked-content depth"],
         [draw([c("query", what="mc_depth"), c("begin_mc", tag="P"), c("query", what="mc_depth"), c("begin_mc", tag="Span"), c("query", what="mc_depth"),
                c("end_mc"), c("query", what="mc_depth"), c("end_mc"), c("query", what="mc_depth")])], op=OP,
         report={1: {"results": [0, None, 1, None, 2, None, 1, None, 0]}})
    case(SPECS, "markers/restore-inside-sequence-refused", "create", "create.content.markers",
         ["docs/content-creation.md: Restore throws while a sequence begun after its Save is open; marked-content sequences and save levels must nest (ISO 32000-2 14.6.1)"],
         [draw([c("save"), c("begin_mc", tag="P"), c("restore")], commit=False)], op=OP, failures=[{"step": 1, "kind": "state"}], outputs=[{}])
    case(SPECS, "markers/end-without-begin-refused", "create", "create.content.markers", ["ISO 32000-2 14.6.1 (EMC balances BMC and BDC)"],
         [draw([c("end_mc")], commit=False)], op=OP, failures=[{"step": 1, "kind": "state"}], outputs=[{}])
    case(SPECS, "markers/end-inside-save-refused", "create", "create.content.markers", ["docs/content-creation.md: a sequence begun before a Save cannot end inside it"],
         [draw([c("begin_mc", tag="P"), c("save"), c("end_mc")], commit=False)], op=OP, failures=[{"step": 1, "kind": "state"}], outputs=[{}])


def errors():
    case(SPECS, "errors/closed-builder", "create", "create.content.errors", ["docs/content-creation.md: a disposed builder is closed"],
         [draw([c("rect", 0, 0, 10, 10), c("query", what="dispose"), c("fill")], commit=False)], op=OP,
         failures=[{"step": 1, "kind": "state"}], outputs=[{}])
    case(SPECS, "errors/unbalanced-restore", "create", "create.content.errors", [REF_GS + " 8.4.2 (Q without q)"],
         [draw([c("restore")], commit=False)], op=OP, failures=[{"step": 1, "kind": "state"}], outputs=[{}])
    case(SPECS, "errors/font-of-another-document", "create", "create.content.errors", ["docs/content-creation.md: a builder draws only with the objects of its own document"],
         [{"do": "new_doc", "as": "other"}, {"do": "std_font", "name": "Courier", "as": "f", "doc": "other"}, draw([c("font", var="f", size=10)], commit=False)],
         op=OP, failures=[{"step": 3, "kind": "argument"}], outputs=[{}], create=True)
    case(SPECS, "errors/non-finite-number", "create", "create.content.errors", ["docs/content-creation.md: non-finite numbers are refused"],
         [draw([c("line_to", "Infinity", 0)], commit=False)], op=OP, failures=[{"step": 1, "kind": "argument"}], outputs=[{}])
    case(SPECS, "errors/closed-flag-after-commit", "create", "create.content.errors", ["docs/content-creation.md: Commit finishes the builder"],
         [draw([c("rect", 0, 0, 10, 10), c("fill")])], op=OP, report={1: {"closed": True}})
    case(SPECS, "errors/own-document", "create", "create.content.begin", ["docs/content-creation.md (Builders): the builder reports its document"],
         [draw([c("query", what="document_is_main"), c("query", what="is_closed")])], op=OP, report={1: {"results": [True, False]}})


def build2():
    transparency(); text(); textstate(); markers(); errors()


_build1 = build


def build():  # noqa: F811
    _build1()
    build2()
    from gen import create_cases2
    create_cases2.images()
    create_cases2.gradients()
    from gen import create_cases3
    create_cases3.build()
    from gen import create_cases4
    create_cases4.build()
