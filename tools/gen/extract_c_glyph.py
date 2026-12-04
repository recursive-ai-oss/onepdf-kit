"""Glyphs: text state, colours, marked content, fonts, geometry; invisible text; /ActualText."""

from __future__ import annotations

from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, char_font, Doc, R_9_10, R_9_4, R_9_3, groups
from .extract_expect import Bk, Ln, glyph_extras, glyph_json
from .extract_pdf import Name, Raw, Ref, pt
from .extract_sim import Content, SimpleFont, helvetica, mul

H = helvetica()
T = helvetica("F2", base="Times-Roman")
ALL_EXTRAS = ()


def glyph_only(c, opts=None, extras=False):
    """Only the glyph list and the glyph count."""
    e = {"glyphs": glyph_list(c, opts, extras=extras), "glyph_count": len([1 for _ in glyph_list(c, opts)])}
    return e


def build():
    # ---- the text state ----------------------------------------------------------------------------------------
    def f(c):
        c.bt(); c.tf(H, 10); c.Td(20, 180)
        c.Tj("plain")
        c.Tc(2); c.Td(0, -14); c.Tj("Tc two")
        c.Tc(0); c.Tw(8); c.Td(0, -14); c.Tj("Tw eight x")
        c.Tw(0); c.Tz(50); c.Td(0, -14); c.Tj("Tz fifty")
        c.Tz(100); c.Ts(4); c.Td(0, -14); c.Tj("Ts rise")
        c.Ts(0); c.TL(14); c.Td(0, -14); c.Tj("TL"); c.Tstar(); c.Tj("T star"); c.quote("quote")
        c.dquote(3, 1, "dq a b")
        c.Tc(0); c.Tw(0)
        c.Td(0, -14); c.TJ(["TJ", -500, "adj", 300, "ust"])
        c.et()
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    add("glyph/text-state", ["glyph"], [R_9_3 + " (Tc, Tw, Tz, Ts, TL); 9.4.3 (Td, T*, ', \", TJ adjustments)", "ISO 32000-2 9.4.4 (text space details: Trm)"], pdf,
        {"page_count": 1, "pages": [glyph_only(c)]})

    # Tm and cm: scale, rotation and shear reach the glyph matrix; the glyph box is the matrix applied to the em box
    def f(c):
        c.bt(); c.tf(H, 1); c.Tm(12, 0, 0, 12, 20, 170); c.Tj("Tm scaled"); c.et()
        c.q(); c.cm(0.8, 0, 0, 0.8, 0, 0)
        c.bt(); c.tf(H, 15); c.Td(25, 190); c.Tj("cm scaled"); c.et()
        c.Q()
        c.bt(); c.tf(H, 12); c.Tm(0.866, 0.5, -0.5, 0.866, 40, 40); c.Tj("rotated"); c.et()
        c.bt(); c.tf(H, 12); c.Tm(12, 0, 4, 12, 150, 60); c.Tj("sheared"); c.et()
        c.bt(); c.tf(H, 12); c.Tm(-12, 0, 0, 12, 280, 120); c.Tj("mirror"); c.et()
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    add("glyph/matrices", ["glyph"], [R_9_4 + " (Tm); 8.3.4 (cm); 9.4.4 (the text rendering matrix); docs/extraction-json.md (matrix maps glyph space in em to page space)"], pdf,
        {"page_count": 1, "pages": [glyph_only(c, {"includeClippedAndOffPage": True})]}, args=opt_args({"includeClippedAndOffPage": True}))

    # the members the JSON leaves out: ascent, descent, origin, quad, clipped, fill colour
    def f(c):
        c.bt(); c.tf(H, 20); c.Tm(0.866, 0.5, -0.5, 0.866, 50, 40); c.rgb(1, 0, 0); c.Tj("Quad"); c.et()
        c.bt(); c.tf(H, 14); c.Td(150, 150); c.gray(0.5); c.Tj("Ab"); c.et()
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    add("glyph/copy-with-text", ["glyph", "actualtext"], ["PdfTextGlyph.WithText: a copy with other text and the same geometry (XML documentation)"], pdf,
        {"page_count": 1, "pages": [{"glyphs": [{"copy_text": "*"} for _ in c.glyphs]}]}, args={"withText": True})
    add("glyph/members-origin-quad", ["glyph"], ["docs/text-layout.md (the producer: matrix, ascent 0.9, descent -0.2, quad corners bottom-left, bottom-right, top-right, top-left before the matrix)", R_9_4],
        pdf, {"page_count": 1, "pages": [{"glyphs": glyph_list(c, extras=True), "glyph_count": len(c.glyphs)}]})

    # ---- colour ----------------------------------------------------------------------------------------------------
    def f(c):
        c.bt(); c.tf(H, 12); c.Td(20, 170)
        c.Tj("default ")
        c.rgb(1, 0, 0); c.Tj("red ")
        c.rgb(0, 0.5019607843137255, 0); c.Tj("g ")
        c.gray(0); c.Tj("black ")
        c.gray(1); c.Tj("white ")
        c.cmyk(0, 0, 0, 1); c.Tj("K ")
        c.cmyk(0, 0, 0, 0); c.Tj("none ")
        c.cmyk(1, 0, 0, 0); c.Tj("cyan ")
        c.cmyk(0, 1, 0, 0); c.Tj("magenta ")
        c.et()
        c.bt(); c.tf(H, 12); c.Td(20, 140)
        c.fill_unknown("/Pattern cs /P1 scn")
        c.Tj("pattern ")
        c.fill_unknown("/CS0 cs 50 20 -30 sc")
        c.Tj("lab")
        c.et()
    from .extract_cases import Doc
    d = Doc()
    c = Content([0, 0, 300, 200])
    f(c)
    pat = d.pdf.stream({"Type": Name("Pattern"), "PatternType": 1, "PaintType": 1, "TilingType": 1, "BBox": [0, 0, 4, 4], "XStep": 4, "YStep": 4, "Resources": {}}, b"0 0 2 2 re f")
    d.page(c, res_extra={"Pattern": {"P1": Ref(pat)}, "ColorSpace": {"CS0": [Name("Lab"), {"WhitePoint": [0.9505, 1, 1.089]}]}})
    pdf = d.finish()
    add("glyph/colors", ["glyph"], ["ISO 32000-2 8.6 (colour spaces); docs/text-layout.md (colour is 0xRRGGBB for gray, RGB and CMYK, absent for patterns and Lab; extreme CMYK values give the same RGB under every conversion)"], pdf,
        {"page_count": 1, "pages": [glyph_only(c, extras=True)]})

    # ---- marked content ids ----------------------------------------------------------------------------------------------
    def f(c):
        c.bt(); c.tf(H, 12); c.Td(20, 170)
        c.Tj("none ")
        c.bmc("P", {"MCID": 0}); c.Tj("zero "); c.emc()
        c.bmc("P", {"MCID": 7}); c.Tj("seven ")
        c.bmc("Span", {"MCID": 12}); c.Tj("inner ")
        c.bmc("Span", {"Lang": "en"}); c.Tj("lang "); c.emc()
        c.emc()
        c.Tj("back ")
        c.emc()
        c.bmc("Artifact"); c.Tj("art "); c.emc()
        c.Tj("end")
        c.et()
    pdf, c = one_page(f, box=(0, 0, 400, 200))
    add("glyph/marked-content-ids", ["glyph"], ["ISO 32000-2 14.6 (marked content, MCID); docs/text-layout.md (MarkedContentId is the innermost /MCID)"], pdf,
        {"page_count": 1, "pages": [glyph_only(c)]})

    # ---- fonts: names, subset tags, ids -----------------------------------------------------------------------------------
    sub = helvetica("F3", base="ABCDEF+Helvetica-Bold")
    def f(c):
        c.bt(); c.tf(H, 12); c.Td(20, 170); c.Tj("Helvetica "); c.tf(T, 12); c.Tj("Times "); c.tf(sub, 12); c.Tj("Subset "); c.tf(H, 12); c.Tj("again"); c.et()
        c.bt(); c.tf(T, 9); c.Td(20, 150); c.Tj("small times"); c.et()
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    add("glyph/fonts", ["glyph"], ["ISO 32000-2 9.6 (fonts); docs/extraction-json.md (font: the BaseFont without a subset tag; fontId: one per font of the document)"], pdf,
        {"page_count": 1, "pages": [glyph_only(c)]})

    # ---- invisible text ---------------------------------------------------------------------------------------------------
    d = Doc()
    c = Content([0, 0, 300, 400])
    labels = ["fill", "stroke", "both", "invisible", "fillclip", "strokeclip", "bothclip", "clip"]
    for m, name in enumerate(labels):
        c.q(); c.bt(); c.tf(H, 12); c.Tr(m); c.Td(20, 380 - 30 * m)
        i0 = len(c.glyphs)
        c.Tj(f"mode {m} {name}")
        c.et(); c.Q()
    # words by hand: "mode", "<m>", "<name>"
    c.blk = []
    k = 0
    for m, name in enumerate(labels):
        n1, n2, n3 = 4, 1, len(name)
        base = k
        words = [list(range(base, base + 4)), [base + 5], list(range(base + 7, base + 7 + n3))]
        c.blk.append(Bk([Ln(words)]))
        k += 7 + n3
    d.page(c)
    pdf = d.finish()
    e = page_expect(c, c.blk)
    add("invisible/render-modes", ["invisible", "glyph", "word"], ["ISO 32000-2 9.3.6 (text rendering mode: 3 and 7 paint nothing); docs/text-layout.md (IsVisible false in render modes 3 and 7); docs/extraction-json.md (visible, renderMode)"], pdf,
        {"page_count": 1, "pages": [e]}, witness={"words": "all"})

    # opacity: a fill opacity of 0 hides what only the fill paints; a stroke-painting mode with stroke opacity 1 stays visible
    d = Doc()
    c = Content([0, 0, 300, 200])
    c.gs("G0", ca=0.0, CA=1.0)
    c.q(); c.gs("G0")
    for k, (mode, label) in enumerate(((0, "fill"), (1, "stroke"), (2, "both"))):
        c.bt(); c.tf(H, 12); c.Tr(mode); c.Td(20, 170 - 20 * k); c.Tj(f"zero {label}"); c.et()
    c.Q()
    c.q(); c.gs("G1", ca=1.0, CA=0.0)
    for k, (mode, label) in enumerate(((0, "fill"), (1, "stroke"))):
        c.bt(); c.tf(H, 12); c.Tr(mode); c.Td(20, 100 - 20 * k); c.Tj(f"stroke zero {label}"); c.et()
    c.Q()
    c.blk = []
    k = 0
    for text in ("zero fill", "zero stroke", "zero both", "stroke zero fill", "stroke zero stroke"):
        ws, i = [], k
        for w in text.split(" "):
            ws.append(list(range(i, i + len(w)))); i += len(w) + 1
        c.blk.append(Bk([Ln(ws)])); k += len(text)
    d.page(c, res_extra={"ExtGState": {"G0": {"Type": Name("ExtGState"), "ca": 0, "CA": 1}, "G1": {"Type": Name("ExtGState"), "ca": 1, "CA": 0}}})
    pdf = d.finish()
    add("invisible/opacity", ["invisible", "glyph", "word"], ["ISO 32000-2 11.6.4.4 (ca and CA); docs/text-layout.md (IsVisible is false when the opacity of everything the mode paints is 0)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk)]})

    # an OCR-style layer: a scanned page's invisible words are text of the page, flagged invisible
    def f(c):
        c.raw("q 300 0 0 200 0 0 cm 0.9 g 0 0 1 1 re f Q")
        c.bt(); c.tf(H, 12); c.Tr(3); c.Td(20, 150); c.Tj("recognised words"); c.Td(0, -15); c.Tj("under the image"); c.et()
        c.blk = [Bk([Ln([list(range(0, 10)), list(range(11, 16))]), Ln([list(range(16, 21)), list(range(22, 25)), list(range(26, 31))])])]
    pdf, c = one_page(f)
    # the exact word lists are computed from glyph positions: "recognised words" has 16 glyphs, "under the image" 15
    c.blk = [Bk([Ln([list(range(0, 10)), list(range(11, 16))]), Ln([list(range(16, 21)), list(range(22, 25)), list(range(26, 31))])])]
    add("invisible/ocr-layer", ["invisible", "word", "block"], ["ISO 32000-2 9.3.6 (render mode 3); docs/extraction-json.md (visible)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk)]}, witness={"words": "all"})

    # ---- /ActualText -----------------------------------------------------------------------------------------------------
    def actual(label, rows, refs, body, args=None, opts=None, witness=None):
        def f(c):
            body(c)
        pdf, c = one_page(f, box=(0, 0, 400, 200))
        e = page_expect(c, c.blk, opts)
        for b in e["blocks"]:
            for l in b["lines"]:
                for w in l["words"]:
                    w["glyph_set"] = sorted(w.pop("glyphs"))        # the replacement text sits on one glyph: where it sorts inside the word is not judged
        e["glyphs"] = glyph_list(c, opts, extras=True, drop=["ascent", "descent", "origin", "quad", "fillColor", "clipped"])
        full = [dict(g) for g in e["glyphs"]]
        for g in e["glyphs"]:
            if g["span"]:
                # the box of a span's glyphs is judged in actualtext/span-glyph-geometry; these cases judge text and spans
                for k in ("matrix", "advance", "bounds", "applied"):
                    g.pop(k)
        add(label, rows, refs, pdf, {"page_count": 1, "pages": [e]}, args=opt_args(opts) if opts else None, witness=witness)
        return pdf, c, full

    def body(c):
        c.bt(); c.tf(H, 12); c.Td(20, 170)
        i0 = len(c.glyphs)
        c.Tj("a ")
        c.bmc("Span", {}, actual="Hello"); c.Tj("xyz"); c.emc()
        c.Tj(" b")
        c.et()
        c.blk = [Bk([Ln([[0], [2, 3, 4], [6]])])]
    pdf0, c0, full0 = actual("actualtext/replaces-span", ["actualtext", "glyph", "word"], ["ISO 32000-2 14.9.4 (replacement text: /ActualText); docs/text-layout.md (clean-up 3: the first glyph carries the string, the rest carry empty text)"], body)

    # docs/text-layout.md (clean-up 3): in a replaced span the first glyph carries the string and a box covering the whole span;
    # the rest carry empty text and zero advance at the first glyph's origin (so a mark or a neighbouring part never opens a word
    # gap, and Arabic and Devanagari words stay whole). Their own boxes are not documented, so they are not judged.
    gl = []
    first = None
    for g in full0:
        span = g.get("span")
        g = {k: v for k, v in g.items() if k in ("text", "matrix", "advance", "bounds", "size")}
        if span:
            if first is None:
                first = [dict(x) for x in full0 if x.get("span") == span]
                x0 = min(x["bounds"][0] for x in first)
                x1 = max(x["bounds"][2] for x in first)
                g.pop("advance")          # the first glyph's advance is not documented
                g["bounds"] = [x0, g["bounds"][1], x1, g["bounds"][3]]
            else:
                g["matrix"] = list(first[0]["matrix"])
                g["advance"] = 0.0
                g.pop("bounds")
        gl.append(g)
    add("actualtext/span-glyph-geometry", ["actualtext", "glyph"], ["docs/text-layout.md (clean-up 3: in a span the first glyph carries the string and a box covering the whole span; the rest carry empty text and zero advance at the first glyph's origin)", "docs/extraction-json.md (a glyph inside an /ActualText span carries the replacement text (first glyph) or empty text)"], pdf0,
        {"page_count": 1, "pages": [{"glyphs": gl}]})

    def body(c):
        c.bt(); c.tf(H, 12); c.Td(20, 170)
        c.bmc("Span", {"MCID": 4}, actual="\u00e9t\u00e9"); c.Tj("ete"); c.emc()
        c.Tj(" ")
        c.bmc("Span", {}, actual="plain ascii", actual_raw=b"plain ascii"); c.Tj("12"); c.emc()
        c.Tj(" ")
        c.bmc("Span", {}, actual="\U0001f600"); c.Tj("x"); c.emc()
        c.et()
        c.blk = [Bk([Ln([[0, 1, 2], [4, 5], [7]])])]
    actual("actualtext/encodings", ["actualtext", "glyph", "word"], ["ISO 32000-2 14.9.4; 7.9.2.2 (text strings: UTF-16BE with a byte-order mark, or PDFDocEncoding); 14.6 (marked-content ids stay on the glyphs)"], body)

    def body(c):
        c.bt(); c.tf(H, 12); c.Td(20, 170)
        c.bmc("Span", {}, actual="outer text"); c.Tj("ab")
        c.bmc("Span", {}, actual="inner"); c.Tj("cd"); c.emc()
        c.Tj("ef"); c.emc()
        c.Tj(" ")
        c.bmc("Span", {}, actual="one"); c.Tj("12"); c.emc()
        c.bmc("Span", {}, actual="two"); c.Tj("34"); c.emc()
        c.et()
        c.blk = [Bk([Ln([[0, 1, 2, 3, 4, 5], [7, 8, 9, 10]])])]
    actual("actualtext/nested-and-adjacent", ["actualtext", "glyph", "word"], ["docs/text-layout.md (the producer: the outermost marked-content sequence with /ActualText forms the span; ActualTextSpan is the same number across a span and differs between spans)"], body)

    # ActualText does not hide the glyphs when extraction keeps the structure: the glyph count is the glyphs shown
    def body(c):
        c.bt(); c.tf(H, 12); c.Td(20, 170)
        c.bmc("Span", {}, actual="f\ufb01 fi"); c.Tj("ffi"); c.emc()
        c.et()
        c.blk = [Bk([Ln([[0, 1, 2]])])]
    actual("actualtext/then-ligature-rule", ["actualtext", "glyph", "option.ligatures"], ["docs/text-layout.md (clean-up: ActualText replacement first, then ligatures are decomposed in the replacement text)"], body)
