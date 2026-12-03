"""Interpretation cases, ninth part: the appearances the library generates for annotations without one.

docs/appearance-generation.md states what each subtype draws (frame, colours, border width, which shapes, where text sits). The recorder cannot
know the exact art, so each case lists invariants of the generated display-list records (`art`, tools/onepdf_kit/ops/interpret_extra.py):
colours, widths, device-space boxes and points derived here from the annotation dictionary, text and its alignment.
Device space has y growing downward on the 200 x 200 page, so a user-space y becomes 200 - y.
"""

from __future__ import annotations

SPEC = "ISO 32000-2 12.5.5 (appearance streams), 12.5.6 (markup annotations), 12.7.4 (field appearance)"
DOC = "docs/appearance-generation.md"
H = 200


def dy(y):
    return H - y


def box(l, b, r, t):
    """A user-space rectangle as a device-space box [left, top, right, bottom]."""
    return [l, dy(t), r, dy(b)]


def build(m) -> None:
    core14(m)
    Pdf, add = m.Pdf, m.add
    FONT = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"

    def page(annots, cases_id, rows, refs, art, extra_form="", n_diag=1, **kw):
        pdf = Pdf()
        arr = pdf.add("[" + " ".join(annots) + "]")
        pdf.page_extra = f"/Annots {arr} 0 R"
        fields = [a for a in annots if "/Widget" in a]
        pdf.catalog_extra = ""
        if fields:
            pdf.catalog_extra = f"/AcroForm << /Fields [] /DA (/Helv 0 Tf 0 g) /DR << /Font << /Helv {FONT} >> >> {extra_form} >>"
        add(cases_id, rows, refs, pdf, mask=["annot_content"], expect_extra={"art": art, "diagnostics_min": n_diag}, **kw)

    A = lambda sub, rect, extra: f"<< /Type /Annot /Subtype /{sub} /Rect [{rect}] /F 4 {extra} >>"
    gen = ["interpret.appearance.generated"]

    # ---- Square and Circle: the rectangle reduced by /RD, inset by half the border width, filled and stroked
    sq = A("Square", "20 100 120 160", "/C [1 0 0] /IC [0 1 0] /BS << /W 4 >> /RD [5 5 5 5]")
    sq2 = A("Square", "130 100 190 160", "/C [0 0 1]")
    ci = A("Circle", "20 20 120 80", "/C [0 0 1] /BS << /W 2 >> /CA 0.5")
    ci2 = A("Circle", "130 20 190 80", "/C [1 0 1] /IC [1 1 0] /RD [4 2 4 2] /Border [0 0 3]")
    page([sq, sq2, ci, ci2], "annotation/generated-square-circle", gen, [f"{SPEC}; {DOC}: Square and Circle: the rectangle reduced by /RD, inset by half the width, filled and stroked; /BS or /Border width, default 1; /CA opacity"],
         [{"subtype": "Square", "shapes": [{"kind": "paint", "box": box(27, 107, 113, 153), "lw": 4, "stroke": "rgb(1 0 0)"}, {"kind": "paint", "fill": "rgb(0 1 0)", "min": 1}]},
          {"subtype": "Square", "shapes": [{"kind": "paint", "box": box(130.5, 100.5, 189.5, 159.5), "lw": 1, "stroke": "rgb(0 0 1)"}], "count": {"fill": 0}},
          {"subtype": "Circle", "shapes": [{"kind": "paint", "box": box(21, 21, 119, 79), "lw": 2, "stroke": "rgb(0 0 1)", "sa": 0.5}]},
          {"subtype": "Circle", "shapes": [{"kind": "paint", "box": box(135.5, 23.5, 184.5, 76.5), "lw": 3, "stroke": "rgb(1 0 1)", "fill": "rgb(1 1 0)"}]}])
    # ---- markup that covers text: one shape per quadrilateral
    q = lambda l, b, r, t: f"{l} {t} {r} {t} {l} {b} {r} {b}"
    hl1 = A("Highlight", "20 170 120 190", f"/C [0 1 0] /QuadPoints [{q(20, 170, 120, 190)}]")
    hl2 = A("Highlight", "20 140 120 165", f"/QuadPoints [{q(20, 155, 120, 165)} {q(20, 140, 70, 150)}]")
    ul = A("Underline", "130 170 190 190", f"/C [1 0 0] /QuadPoints [{q(130, 170, 190, 190)}]")
    so = A("StrikeOut", "130 140 190 160", f"/C [0 0 1] /QuadPoints [{q(130, 140, 190, 160)}]")
    sg = A("Squiggly", "20 110 120 130", f"/C [0 0.5 0] /QuadPoints [{q(20, 110, 120, 130)}]")
    page([hl1, hl2, ul, so, sg], "annotation/generated-text-markup", gen, [f"{SPEC} 12.5.6.10; {DOC}: Highlight, Underline, StrikeOut, Squiggly: one shape per /QuadPoints quadrilateral; Highlight is yellow by default and blends with Multiply"],
         [{"subtype": "Highlight", "shapes": [{"kind": "fill", "fill": "rgb(0 1 0)", "bm": "Multiply", "box": box(20, 170, 120, 190)}]},
          {"subtype": "Highlight", "shapes": [{"kind": "fill", "fill": "rgb(1 1 0)", "bm": "Multiply", "min": 2, "max": 2},
                                                {"kind": "fill", "box": box(20, 155, 120, 165)}, {"kind": "fill", "box": box(20, 140, 70, 150)}]},
          {"subtype": "Underline", "shapes": [{"kind": "paint", "stroke": "rgb(1 0 0)", "within": box(130, 170, 190, 190), "min": 1}]},
          {"subtype": "StrikeOut", "shapes": [{"kind": "paint", "stroke": "rgb(0 0 1)", "within": box(130, 140, 190, 160), "min": 1}]},
          {"subtype": "Squiggly", "shapes": [{"kind": "paint", "stroke": "rgb(0 0.5 0)", "within": box(20, 108, 120, 132), "min": 1}]}])
    # ---- Line, with the line endings
    base = lambda le, y: A("Line", f"20 {y - 12} 120 {y + 12}", f"/L [30 {y} 110 {y}] /C [0 0.5 0] /LE [{le}] /BS << /W 1 >>")
    styles = ["/None /None", "/None /Square", "/None /Circle", "/None /Diamond", "/None /OpenArrow", "/None /ClosedArrow", "/None /Butt", "/None /ROpenArrow", "/None /RClosedArrow", "/None /Slash"]
    annots, art = [], []
    for i, st in enumerate(styles):
        y = 185 - 18 * i
        annots.append(base(st, y))
        end = (110, dy(y))
        sh = [{"kind": "paint", "stroke": "rgb(0 0.5 0)", "near": [30, dy(y), 1.0], "min": 1, "max": 1 if st == "/None /None" else 99}]
        sh.append({"kind": "paint", "near": [end[0], end[1], 1.0] if st == "/None /None" else [end[0], end[1], 14.0], "min": 1 if st == "/None /None" else 2})
        art.append({"subtype": "Line", "shapes": sh})
    page(annots, "annotation/generated-line-endings", gen, [f"{SPEC} 12.5.6.7; {DOC}: Line: /L with /LE endings None, Square, Circle, Diamond, OpenArrow, ClosedArrow, Butt, ROpenArrow, RClosedArrow, Slash"], art)
    ll = A("Line", "20 20 120 80", "/L [30 30 110 30] /LL 20 /LLE 5 /LLO 3 /C [0 0 0]")
    page([ll], "annotation/generated-line-leaders", gen, [f"{SPEC} 12.5.6.7; {DOC}: Line: leader lines /LL /LLE /LLO"],
         [{"subtype": "Line", "rect_contains": [30, 30, 110, 30], "shapes": [{"kind": "paint", "stroke": ["rgb(0 0 0)", "gray(0)"], "min": 2}]}])
    # ---- Polygon, PolyLine, Ink, Caret
    pg = A("Polygon", "20 100 110 190", "/Vertices [20 100 110 100 65 190] /C [1 0 0] /IC [1 1 0] /BS << /W 2 >>")
    pl = A("PolyLine", "120 100 190 190", "/Vertices [120 100 150 190 190 100] /C [0 0 1] /LE [/None /None]")
    ink = A("Ink", "20 20 110 90", "/InkList [[22 22 60 88 108 22] [30 60 100 60]] /C [0 0 0] /BS << /W 3 >>")
    cr = A("Caret", "120 20 160 80", "/C [1 0 0] /RD [5 5 5 5]")
    cr2 = A("Caret", "165 20 195 80", "")
    page([pg, pl, ink, cr, cr2], "annotation/generated-shapes", gen, [f"{SPEC} 12.5.6.9, 12.5.6.11; {DOC}: Polygon is closed and filled, PolyLine open; Ink strokes use round caps and joins; Caret is a filled wedge inside /Rect shrunk by /RD, black by default"],
         [{"subtype": "Polygon", "shapes": [{"kind": "paint", "points": [(20, dy(100)), (110, dy(100)), (65, dy(190))], "closed": True, "fill": "rgb(1 1 0)", "stroke": "rgb(1 0 0)"}]},
          {"subtype": "PolyLine", "shapes": [{"kind": "paint", "points": [(120, dy(100)), (150, dy(190)), (190, dy(100))], "stroke": "rgb(0 0 1)"}], "count": {"fill": 0}},
          {"subtype": "Ink", "shapes": [{"kind": "stroke", "points": [(22, dy(22)), (60, dy(88)), (108, dy(22))], "cap": 1, "join": 1, "lw": 3, "stroke": ["gray(0)", "rgb(0 0 0)"]},
                                        {"kind": "stroke", "points": [(30, dy(60)), (100, dy(60))], "cap": 1, "join": 1}], "count": {"stroke": 2}},
          {"subtype": "Caret", "shapes": [{"kind": "fill", "fill": "rgb(1 0 0)", "within": box(125, 25, 155, 75)}]},
          {"subtype": "Caret", "shapes": [{"kind": "fill", "fill": ["gray(0)", "rgb(0 0 0)"], "within": box(165, 20, 195, 80)}]}])
    # ---- Text note icon and FreeText
    notes = [A("Text", "20 120 80 170", "/Name /Note /C [1 0 0]"), A("Text", "100 120 160 170", "/Name /Comment"), A("Text", "20 20 80 70", "/Name /Help /C [0 0 1]"),
             A("Text", "100 20 160 70", "/Name /Other")]
    page(notes, "annotation/generated-text-notes", gen, [f"{SPEC} 12.5.6.4; {DOC}: Text: a 20 by 20 icon at the upper left of the rectangle; Note, Comment and Help have their own shapes; colour /C, yellow by default"],
         [{"subtype": "Text", "all_within": box(20, 150, 40, 170), "shapes": [{"kind": "paint", "min": 1}, {"kind": "paint", "fill": "rgb(1 0 0)"}]},
          {"subtype": "Text", "all_within": box(100, 150, 120, 170), "shapes": [{"kind": "paint", "fill": "rgb(1 1 0)"}]},
          {"subtype": "Text", "all_within": box(20, 50, 40, 70), "shapes": [{"kind": "paint", "fill": "rgb(0 0 1)"}]},
          {"subtype": "Text", "all_within": box(100, 50, 120, 70), "shapes": [{"kind": "paint", "fill": "rgb(1 1 0)"}]}])
    ft1 = A("FreeText", "20 140 120 180", "/C [1 1 0] /DA (/Helv 12 Tf 0 0 1 rg) /Contents (Hello) /Q 0")
    ft2 = A("FreeText", "130 140 190 180", "/C [1 1 0] /DA (/Helv 12 Tf 0 0 1 rg) /Contents (Hello) /Q 1 /BS << /W 2 >>")
    ft3 = A("FreeText", "20 60 120 100", "/DA (/Helv 12 Tf 1 0 0 rg) /Contents (Hello) /Q 2")
    ft4 = A("FreeText", "130 20 190 120", "/DA (/Helv 10 Tf 0 g) /Contents (one two three four five six seven eight nine ten) /Q 0")
    page([ft1, ft2, ft3, ft4], "annotation/generated-freetext", gen, [f"{SPEC} 12.5.6.6; {DOC}: FreeText: background /C, a border only when /BS or /Border is present, colour from /DA, text wrapped and aligned by /Q"],
         [{"subtype": "FreeText", "shapes": [{"kind": "fill", "fill": "rgb(1 1 0)", "box": box(20, 140, 120, 180), "tol": 0.6},
                                              {"kind": "text", "text": "Hello", "fill": "rgb(0 0 1)", "size": 12, "align": {"q": 0, "span": [20, 120], "tol": 6}}], "count": {"stroke": 0}},
          {"subtype": "FreeText", "shapes": [{"kind": "stroke", "min": 1},
                                              {"kind": "text", "text": "Hello", "align": {"q": 1, "span": [130, 190]}}]},
          {"subtype": "FreeText", "shapes": [{"kind": "text", "text": "Hello", "fill": "rgb(1 0 0)", "align": {"q": 2, "span": [20, 120], "tol": 6}}], "count": {"fill": 0, "stroke": 0}},
          {"subtype": "FreeText", "shapes": [{"kind": "text", "text": "one", "x_within": [130, 190], "min": 1}, {"kind": "text", "text": "ten", "x_within": [130, 190], "min": 1}]}])

    # ---- widgets
    W = lambda rect, extra: A("Widget", rect, extra)
    frame = "/MK << /BG [0.9 0.9 0.9] /BC [0 0 1] >> /BS << /W 2 /S /S >>"
    t0 = W("20 160 120 180", f"/FT /Tx /T (a) /V (Hello) /DA (/Helv 12 Tf 1 0 0 rg) {frame}")
    t1 = W("20 130 120 150", "/FT /Tx /T (b) /V (Hello) /DA (/Helv 12 Tf 0 g) /Q 1")
    t2 = W("20 100 120 120", "/FT /Tx /T (c) /V (Hello) /DA (/Helv 12 Tf 0 g) /Q 2")
    t3 = W("20 70 120 90", "/FT /Tx /T (d) /V (Hello) /DA (/Helv 0 Tf 0 g)")
    t4 = W("20 40 60 60", "/FT /Tx /T (e) /V (WWWWWWWW) /DA (/Helv 0 Tf 0 g)")
    t5 = W("130 130 190 180", "/FT /Tx /T (f) /Ff 4096 /V (line one\\rline two) /DA (/Helv 0 Tf 0 g)")
    t6 = W("130 100 190 120", "/FT /Tx /T (g) /Ff 8192 /V (Hello) /DA (/Helv 12 Tf 0 g)")
    page([t0, t1, t2, t3, t4, t5, t6], "annotation/generated-widget-text", gen, [f"{SPEC} 12.7.4.3; {DOC}: Widgets: /MK /BG fills, /MK /BC strokes with the /BS width; text from /V in the /DA colour, aligned by /Q; auto size is three quarters of the inner height, reduced to fit the width, at least 4; "
                                                                           "multi-line wraps at CR/LF; a password shows * per character; text is wrapped in /Tx BMC"],
         [{"subtype": "Widget", "rect": [20, 160, 120, 180], "count": {"begin-mc": 1}, "shapes": [{"kind": "fill", "fill": "rgb(0.9 0.9 0.9)", "box": box(20, 160, 120, 180), "tol": 0.2},
                                                       {"kind": "paint", "stroke": "rgb(0 0 1)", "lw": 2, "within": box(20, 160, 120, 180)},
                                                       {"kind": "text", "text": "Hello", "fill": "rgb(1 0 0)", "size": 12, "align": {"q": 0, "span": [20, 120], "tol": 6}}]},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "Hello", "align": {"q": 1, "span": [20, 120]}}], "count": {"fill": 0, "stroke": 0}},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "Hello", "align": {"q": 2, "span": [20, 120], "tol": 6}}]},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "Hello", "size": 15, "size_tol": 2}]},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "WWW", "x_within": [20, 60], "size": 5.3, "size_tol": 1.5}]},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "line one", "min": 1}, {"kind": "text", "text": "line two", "min": 1}]},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "*****", "min": 1}, {"kind": "text", "text": "H", "max": 0}]}])
    cb = lambda ca, st, rect="20 160 40 180", ff="": W(rect, f"/FT /Btn /T (x{ca}{st}) {ff} /AS /{st} /V /{st} /MK << /CA ({ca}) >> /DA (/ZaDb 0 Tf 0 0 1 rg)")
    marks = ["4", "8", "l", "u", "n"]
    annots, art = [], []
    for i, ca in enumerate(marks):
        r = f"{20 + 30 * i} 160 {40 + 30 * i} 180"
        annots.append(W(r, f"/FT /Btn /T (c{i}) /AS /Yes /V /Yes /MK << /CA ({ca}) >> /DA (/ZaDb 0 Tf 0 0 1 rg)"))
        art.append({"subtype": "Widget", "shapes": [{"kind": "paint", "fill": "rgb(0 0 1)", "within": box(20 + 30 * i, 160, 40 + 30 * i, 180)}], "count": {"text": 0}})
    annots.append(W("20 120 40 140", "/FT /Btn /T (off) /AS /Off /V /Off /MK << /CA (4) >> /DA (/ZaDb 0 Tf 0 g)"))
    art.append({"subtype": "Widget", "count": {"*": 0}})
    annots.append(W("80 120 100 140", "/FT /Btn /T (r) /Ff 32768 /AS /On /V /On /MK << /BC [0 0 0] /CA (l) >> /DA (/ZaDb 0 Tf 0 g)"))
    art.append({"subtype": "Widget", "shapes": [{"kind": "paint", "stroke": ["rgb(0 0 0)", "gray(0)"], "within": box(80, 120, 100, 140), "min": 1}, {"kind": "paint", "fill": ["rgb(0 0 0)", "gray(0)"], "within": box(82, 122, 98, 138)}]})
    annots.append(W("110 120 130 140", "/FT /Btn /T (r2) /Ff 32768 /AS /Off /V /Off /MK << /BC [0 0 0] >> /DA (/ZaDb 0 Tf 0 g)"))
    art.append({"subtype": "Widget", "shapes": [{"kind": "paint", "stroke": ["rgb(0 0 0)", "gray(0)"], "min": 1}], "count": {"fill": 0, "text": 0}})
    annots.append(W("20 80 120 100", "/FT /Btn /T (p) /Ff 65536 /MK << /BG [0.8 0.8 0.8] /BC [0 0 0] /CA (Go) >> /DA (/Helv 0 Tf 0 g)"))
    art.append({"subtype": "Widget", "shapes": [{"kind": "text", "text": "Go", "size": 12, "size_tol": 12, "align": {"q": 1, "span": [20, 120]}}]})
    page(annots, "annotation/generated-widget-buttons", gen, [f"{SPEC} 12.7.4.2; {DOC}: check boxes and radio buttons are drawn when on; the mark of /MK /CA is a vector for the ZapfDingbats check (4), cross (8), circle (l), diamond (u) and square (n) and text for other "
                                                                   "characters; radio buttons use circles; a push button's caption is centred"], art)
    page([W("50 120 70 140", "/FT /Btn /T (z) /AS /Yes /V /Yes /MK << /CA (3) >> /DA (/ZaDb 0 Tf 0 g)")], "annotation/generated-widget-check-text", gen,
         [f"{SPEC} 12.7.4.2; {DOC}: a check box mark that is not one of the vector shapes is drawn as ZapfDingbats text (code 51, the light check mark)"],
         [{"subtype": "Widget", "shapes": [{"kind": "text", "text": "3"}]}], args={"font_provider": "substitutes"}, requires=["interpret:fontprovider"], isolate=True)
    # comb, combo, list, signature
    cm = W("20 160 120 180", "/FT /Tx /T (m) /Ff 16777216 /MaxLen 5 /V (ABC) /DA (/Helv 12 Tf 0 g) /MK << /BC [0 0 0] >>")
    co = W("20 130 120 150", "/FT /Ch /T (o) /Ff 131072 /Opt [[(a) (Apple)] [(b) (Banana)]] /V (b) /DA (/Helv 12 Tf 0 g)")
    li = W("20 60 120 120", "/FT /Ch /T (l) /Opt [(One) (Two) (Three)] /V (Two) /DA (/Helv 0 Tf 0 g)")
    sig = W("130 160 190 180", "/FT /Sig /T (s)")
    page([cm, co, li, sig], "annotation/generated-widget-choice-comb", gen, [f"{SPEC} 12.7.4.3, 12.7.4.4; {DOC}: comb fields (/MaxLen) centre one character per cell and draw cell separators; a combo box shows the display string of the exported value; a list box draws one row per 1.15 x size (size 12 when auto) with the selected rows highlighted; signature fields get nothing"],
         [{"subtype": "Widget", "shapes": [{"kind": "stroke", "vertical_at": [20 + 20 * k for k in (1, 2, 3, 4)], "tol": 1.0}] + [{"kind": "text", "text": c} for c in "ABC"]},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "Banana"}, {"kind": "text", "text": "Apple", "max": 0}]},
          {"subtype": "Widget", "shapes": [{"kind": "text", "text": "One"}, {"kind": "text", "text": "Two"}, {"kind": "text", "text": "Three"}, {"kind": "fill", "height": 13.8, "min": 1}]}],
         n_diag=1)
    # comb fields: the cell separators belong to the border, which exists only with /MK /BC (12.5.6.19) and a width above 0
    comb_ref = (f"{SPEC} 12.5.6.19 (/MK /BC), 12.7.4.3 (Comb); {DOC}: comb fields centre one character per cell; "
                "a field with no border colour has no border, so no separators and no inset of the text clip")
    cell = lambda k, l, r: {"kind": "text", "text": "I", "align": {"q": 1, "span": [l + k * (r - l) / 4, l + (k + 1) * (r - l) / 4], "tol": 1.5}, "min": 1, "max": 1}
    base = box(20, 150, 84, 182)
    comb_plain = W("20 150 84 182", "/FT /Tx /T (n) /Ff 16777216 /MaxLen 4 /V (II) /DA (/Helv 12 Tf 0 g)")
    page([comb_plain], "annotation/generated-comb-no-border", gen, [comb_ref],
         [{"subtype": "Widget", "rect": [20, 150, 84, 182], "count": {"paint": 0, "clip": 2},
           "shapes": [{"kind": "clip", "box": base, "min": 2, "max": 2}, cell(0, 20, 84), cell(1, 20, 84), {"kind": "text", "text": "I", "within": base, "min": 2, "max": 2}]}])
    comb_border = W("20 150 84 182", "/FT /Tx /T (b) /Ff 16777216 /MaxLen 4 /V (II) /DA (/Helv 12 Tf 0 g) /MK << /BC [0 0 1] >>")
    page([comb_border], "annotation/generated-comb-border", gen, [comb_ref],
         [{"subtype": "Widget", "rect": [20, 150, 84, 182],
           "shapes": [{"kind": "paint", "stroke": "rgb(0 0 1)", "lw": 1, "box": box(20.5, 150.5, 83.5, 181.5), "min": 1},
                      {"kind": "stroke", "stroke": "rgb(0 0 1)", "vertical_at": [36, 52, 68], "tol": 1.0, "within": base, "min": 1},
                      {"kind": "clip", "box": box(21, 151, 83, 181), "min": 1}, cell(0, 20, 84), cell(1, 20, 84)]}])
    rot = W("20 100 40 180", "/FT /Tx /T (rot) /V (Hello) /DA (/Helv 12 Tf 0 g) /MK << /R 90 /BC [0 0 0] >>")
    page([rot], "annotation/generated-widget-rotated", gen, [f"{SPEC} 12.7.4.1 (/MK /R); {DOC}: /MK /R rotates the widget's appearance through /Matrix"],
         [{"subtype": "Widget", "rect": [20, 100, 40, 180], "shapes": [{"kind": "text", "text": "Hello", "angle": 90}]}])


def core14(m) -> None:
    """Every standard-14 face, shown without /Widths: the advances come from the Adobe AFM files (Adobe Core 14 AFMs, APAFML notice in SOURCE.md)."""
    Pdf, add = m.Pdf, m.add
    faces = ["Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique", "Helvetica", "Helvetica-Bold", "Helvetica-Oblique",
             "Helvetica-BoldOblique", "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic", "Symbol", "ZapfDingbats"]
    ascii_codes = [c for c in range(32, 127) if c not in (39, 96)]
    hi = [147, 148, 149, 150, 151, 163, 169, 174, 223, 233, 241, 252]
    for face in faces:
        symbolic = face in ("Symbol", "ZapfDingbats")
        pdf = Pdf()
        enc = "" if symbolic else "/Encoding /WinAnsiEncoding"
        f1 = pdf.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{face} {enc} >>")
        codes = list(range(32, 127)) if symbolic else ascii_codes + hi
        parts = [bytes(codes[i:i + 20]).hex() for i in range(0, len(codes), 20)]
        pdf.content = ("BT /F1 8 Tf 10 190 Td 9 TL " + " ".join(f"<{h}> Tj T*" for h in parts) + " ET\n").encode()
        pdf.resources = f"/Font << /F1 {f1} 0 R >>"
        add(f"font/standard14-afm-{face.lower()}", "interpret.font.standard14",
            [f"{SPEC_FONT}: a standard-14 font with no /Widths takes the advances of the Adobe Core 14 AFM file of its face", "Adobe Core 14 AFM files (Core14_AFMs.zip), APAFML licence"],
            pdf, mask=["glyph_ids"] + (["unicode"] if symbolic else []))
    # a font that is not standard 14 and not embedded: widths from /Widths, a missing width from /MissingWidth, glyphs scaled to the widths
    pdf = Pdf()
    fd = pdf.add("<< /Type /FontDescriptor /FontName /NotAStandardFont /Flags 32 /FontBBox [0 0 1000 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /MissingWidth 444 >>")
    f1 = pdf.add(f"<< /Type /Font /Subtype /TrueType /BaseFont /NotAStandardFont /FirstChar 65 /LastChar 69 /Widths [300 400 500 600 900] /FontDescriptor {fd} 0 R /Encoding /WinAnsiEncoding >>")
    pdf.content = b"BT /F1 20 Tf 10 150 Td (ABCDE FGH) Tj ET\n"
    pdf.resources = f"/Font << /F1 {f1} 0 R >>"
    add("font/nonstandard-widths", "interpret.font.standard14", [f"{SPEC_FONT}: a font that is neither embedded nor standard 14 is drawn with the widths of /Widths (a code outside the range takes /MissingWidth) and a substitute scaled to them"],
        pdf, mask=["glyph_ids"])


SPEC_FONT = "ISO 32000-2 9.6.2.2 (the standard 14 fonts), 9.7.4.3 (widths)"
