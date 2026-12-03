"""Cases of the `layout` suite: paragraphs, spans, fonts, shaping, line breaking (feature rows `layouttext.*`).

Test fonts (tools/record/layout_fonts.py), at 10 pt: Kit Mono advances 6 (regular), 7 (bold), 5 (italic), 8 (bold italic);
Kit Serif 5, with a 7-wide 'fi' ligature, 'AV' kerning of -2 and a 3-wide sups form of '2'; Kit Sym 4 (Greek, Cyrillic,
Hebrew). Ascent 8, descent 2, so a line of lh 1 is 10 high with its baseline 8 below the top.
"""

from __future__ import annotations

from .layout_common import *  # noqa: F401,F403
from .layout_common import COL, N, ROW, T, case, doc, fill, item, once, order, pa, page, spans, std_fonts, text
from .layout_box import GREY, RED, GREEN, BLUE

DR = "onepdf-csharp docs/layout-text.md"
DL = "onepdf-csharp docs/layout.md"
SERIF = {"input": "serif", "family": "Kit Serif"}
SYM = {"input": "sym", "family": "Kit Sym"}
LOCL = {"input": "locl", "family": "Kit Locl"}
DSTYLE = [["font_size", 10], ["line_height", 1]]


def pg(content, w=200, h=200, fonts=None, **kw):
    return doc([page(content, w, h, 0)], fonts=fonts, **kw)


def tc(path, rows, refs, content, checks, w=200, h=200, fonts=None, pages=1, **kw):
    """One page holding `content`; fonts default to the four Kit Mono faces."""
    docprops = kw.pop("docprops", {})
    d = pg(content, w, h, fonts, **docprops)
    return case(path, rows, refs, d, checks, pages=pages, **kw)


def TX(t, *fmt, size=10, lh=1.0, **kw):
    return T(t, size, lh, *fmt, **kw)


def cases():
    return (basic() + align_indent() + decoration_script() + spans_cases() + fonts_cases() + shaping_cases() + break_cases() + engine_cases() + inline_cases())


# -- text, alignment, indent -------------------------------------------------------------------------------------------

def basic():
    out = []
    r = [f"{DL}, Text: Text(string) with FontSize, Bold, Italic, FontColor, LineHeight"]
    for size, x1, bl in ((10, 12, 8), (20, 24, 16), (5, 6, 4), (12.5, 15, 10)):
        out.append(tc(f"text/basic/size-{size}", "layouttext.text", r, TX("AB", size=size), [text("AB", 0, bl, x1=x1, size=size)]))
    for name, fmt, x1, font in (("regular", [], 12, "Regular"), ("bold", [["bold"]], 14, "Bold"), ("weight-700", [["weight", 700]], 14, "Bold"),
                                ("weight-500-takes-the-nearer-face", [["weight", 500]], 12, "Regular"), ("weight-600-takes-the-nearer-face", [["weight", 600]], 14, "Bold"),
                                ("weight-900-takes-bold", [["weight", 900]], 14, "Bold"), ("weight-100-takes-regular", [["weight", 100]], 12, "Regular"),
                                ("italic", [["italic"]], 10, "Italic"), ("bold-italic", [["bold"], ["italic"]], 16, "Bold-Italic")):
        out.append(tc(f"text/basic/face-{name}", "layouttext.text", r + [f"{DR}, Fonts: the face of a family is the one with the right italic flag, then the nearest width class, then the nearest weight"],
                      TX("AB", *fmt), [text("AB", 0, 8, x1=x1, font_contains=font)]))
    for name, col in (("hex", "#336699"), ("named", "red")):
        want = "#336699" if name == "hex" else "#ff0000"
        out.append(tc(f"text/basic/colour-{name}", "layouttext.text", r, TX("AB", ["font_color", col]), [text("AB", 0, 8, color=want)]))
    for lh, base in ((1.5, [10.5, 25.5, 40.5]), (2.0, [13, 33, 53]), (0.8, [7, 15, 23]), (1.0, [8, 18, 28])):
        out.append(tc(f"text/basic/line-height-{lh}", ["layouttext.text", "layouttext.lineheight"], [f"{DR}, Pipeline: with LineHeight set (em of the style's size) the box is that tall, extra space split above and below"],
                      N(**{"text": {"content": "aa bb cc", "format": [["font_size", 10], ["line_height", lh]]}}, decorate=[("width", 12)]),
                      [text(w, 0, b) for w, b in zip(("aa", "bb", "cc"), base)], extra_expect={"overlap_ok": lh < 1}))
    out.append(tc("text/basic/line-height-in-the-tallest-span", "layouttext.lineheight", [f"{DR}, Pipeline: the tallest span decides the line height"],
                  spans([("a", [["font_size", 10], ["line_height", 1]]), ("b", [["font_size", 10], ["line_height", 2]])], 10, 1.0),
                  [text("a", 0, 13), text("b", 6, 13)]))
    # Palette: kit-color.ttf draws 'A' as two layers (palette entries 0 and 1) under one ActualText span.
    cf = std_fonts([{"input": "color", "family": "Kit Color"}])
    pal = lambda *fmt, **dp: tc("x", "x", [], TX("A", ["font_family", "Kit Color"], *fmt, size=20), [], fonts=cf, docprops=dp)  # noqa: E731
    for name, fmt, dp, c1, c2 in (("default", [], {}, "#ff0000", "#00ff00"), ("dark", [["palette", "dark"]], {}, "#0000ff", "#ffff00"),
                                  ("light-without-light-palette-is-default", [["palette", "light"]], {}, "#ff0000", "#00ff00"),
                                  ("index-1", [["palette", {"index": 1}]], {}, "#0000ff", "#ffff00"), ("index-beyond-is-default", [["palette", {"index": 9}]], {}, "#ff0000", "#00ff00"),
                                  ("document-option", [], {"options": {"color_palette": "dark"}}, "#0000ff", "#ffff00"),
                                  ("text-overrides-document-option", [["palette", "default"]], {"options": {"color_palette": "dark"}}, "#ff0000", "#00ff00")):
        out.append(tc(f"text/palette/{name}", "layouttext.text", [f"{DR}, Colour glyphs: Palette picks CPAL palette 0, the light or dark one, or an index; LayoutOptions.ColorPalette is the default"],
                      TX("A", ["font_family", "Kit Color"], *fmt, size=20), [text("A", 0, 16, run=True, color=c1), text("", 0, 16, run=True, color=c2), once("A")],
                      fonts=cf, docprops=dp, extra_expect={"overlap_ok": True}))
    return out


def align_indent():
    out = []
    r = [f"{DR}, Pipeline: Start and End follow the direction of the paragraph, Left and Right do not; Justify adds equal extra width to every stretchable space"]
    W = ("width", 100)
    for al, x in (("left", 0), ("center", 44), ("right", 88), ("start", 0), ("end", 88)):
        out.append(tc(f"text/align/{al}", "layouttext.align", r, TX("AB", [f"align_{al}"], decorate=[W]), [text("AB", x, 8)]))
    for al, x in (("start", 88), ("end", 0), ("left", 0), ("right", 88)):
        out.append(tc(f"text/align/{al}-in-a-right-to-left-document", "layouttext.align", r, TX("AB", [f"align_{al}"], decorate=[W]), [text("AB", x, 8)], docprops={"direction": "rtl"}))
    out.append(tc("text/align/centre-each-line", "layouttext.align", r, TX("AB CDEF", ["align_center"], decorate=[("width", 40)]), [text("AB", 14, 8), text("CDEF", 8, 18)]))
    out.append(tc("text/align/justify-stretches-spaces", "layouttext.align", r, TX("AA BB CC DD EE", ["justify"], decorate=[("width", 40)]),
                  [{"glyph_x": {"run_text": "AA BB", "xs": [0, 6, 12, 28, 34]}}, {"glyph_x": {"run_text": "CC DD", "xs": [0, 6, 12, 28, 34]}}, text("EE", 0, 28)]))
    out.append(tc("text/align/justify-leaves-the-last-line", "layouttext.align", r, TX("AA BB CC", ["justify"], decorate=[("width", 40)]),
                  [text("AA BB", 0, 8, x1=40), text("CC", 0, 18, x1=12)]))
    out.append(tc("text/align/justify-never-stretches-before-a-line-end", "layouttext.align", r, TX("AA BB\nCC", ["justify"], decorate=[("width", 40)]),
                  [text("AA BB", 0, 8, x1=30), text("CC", 0, 18)]))
    out.append(tc("text/align/justify-a-line-without-a-space-stays-put", "layouttext.align", r, TX("ABCD EFGH", ["justify"], decorate=[("width", 40)]),
                  [text("ABCD", 0, 8, x1=24), text("EFGH", 0, 18)]))
    i = [f"{DR}, Pipeline: the first-line indent is on the start side and shrinks the width of the first line"]
    out.append(tc("text/indent/first-line", "layouttext.indent", i, TX("aa bb cc dd", ["first_line_indent", 20], decorate=[("width", 60)]),
                  [text("aa bb", 20, 8), text("cc dd", 0, 18)]))
    out.append(tc("text/indent/first-line-shrinks-the-width", "layouttext.indent", i, TX("aa bb cc", ["first_line_indent", 40], decorate=[("width", 60)]),
                  [text("aa", 40, 8), text("bb cc", 0, 18)]))
    out.append(tc("text/indent/right-to-left-starts-on-the-right", "layouttext.indent", i, TX("aa bb cc dd", ["first_line_indent", 20], decorate=[("width", 60)]),
                  [text("aa bb", 10, 8, x1=40), text("cc dd", 30, 18, x1=60)], docprops={"direction": "rtl"}))
    out.append(tc("text/indent/zero-changes-nothing", "layouttext.indent", i, TX("aa bb", ["first_line_indent", 0], decorate=[("width", 60)]), [text("aa bb", 0, 8)]))
    return out


# -- decoration and script ---------------------------------------------------------------------------------------------

def decoration_script():
    out = []
    r = [f"{DR}, Drawing: underline and strike-through are filled rectangles in the text colour at the position and thickness of post and OS/2, at least 0.25 pt thick"]
    # Kit fonts: underlinePosition -100, thickness 50; yStrikeoutPosition 300, size 50 (units per 1000 em). The top of an
    # underline is at the baseline + 0.1 em, a strike-through is 0.3 em above it.
    def deco(path, row, fmt, size, color, kind):
        y_base = 0.8 * size
        top = y_base + 0.1 * size
        return tc(path, row, r, TX("AB", *fmt, size=size), [fill((0, top, 1.2 * size, top + max(0.05 * size, 0.25)), color, tol=0.02)] if kind == "underline" else [{"fill": {"x0": 0, "x1": 1.2 * size, "color": color, "bbox_h": max(0.05 * size, 0.25), "y_centre": y_base - 0.3 * size + max(0.05 * size, 0.25) / 2}}])
    out.append(deco("text/decoration/underline", "layouttext.decoration", [["underline"]], 10, "#000000", "underline"))
    out.append(deco("text/decoration/underline-20", "layouttext.decoration", [["underline"]], 20, "#000000", "underline"))
    out.append(deco("text/decoration/underline-minimum-thickness", "layouttext.decoration", [["underline"]], 4, "#000000", "underline"))
    out.append(deco("text/decoration/underline-in-the-text-colour", "layouttext.decoration", [["underline"], ["font_color", "#ff0000"]], 10, "#ff0000", "underline"))
    out.append(deco("text/decoration/strike", "layouttext.decoration", [["strike"]], 10, "#000000", "strike"))
    out.append(deco("text/decoration/strike-minimum-thickness", "layouttext.decoration", [["strike"]], 4, "#000000", "strike"))
    out.append(tc("text/decoration/span-underline-covers-only-the-span", "layouttext.decoration", r,
                  spans(["AB", ("CD", [["underline"]]), "EF"]), [fill((12, 9.0, 24, 9.5), "#000000")]))
    out.append(tc("text/decoration/span-strike-covers-only-the-span", "layouttext.decoration", r,
                  spans(["AB", ("CD", [["strike"]]), "EF"]), [{"fill": {"x0": 12, "x1": 24, "color": "#000000", "bbox_h": 0.5, "y_centre": 5.25}}]))
    out.append(tc("text/decoration/both-on-one-text", "layouttext.decoration", r, TX("AB", ["underline"], ["strike"]), [{"count": {"n": 2, "color": "#000000", "ops": ["fill"]}}]))
    s = [f"{DR}, Pipeline: superscript and subscript use the font's sups and subs forms when they differ, else the text is scaled to 0.65 and shifted by ySuperscriptYOffset and ySubscriptYOffset"]
    out.append(tc("text/script/superscript-synthesised", "layouttext.script", s, spans(["x", ("2", [["superscript"]]), "y"]),
                  [text("x", 0, 8), text("2", 6, 4, size=6.5, x1=9.9), text("y", 9.9, 8)]))
    out.append(tc("text/script/subscript-synthesised", "layouttext.script", s, spans(["x", ("2", [["subscript"]]), "y"]),
                  [text("2", 6, 9.5, size=6.5, x1=9.9), text("y", 9.9, 8)]))
    fs = std_fonts([SERIF])
    out.append(tc("text/script/superscript-uses-the-fonts-own-form", "layouttext.script", s, spans(["x", ("2", [["superscript"]]), "y"], 10, 1.0, ["font_family", "Kit Serif"]),
                  [text("x", 0, 8, x1=5), text("2", 5, 8, size=10, x1=8), text("y", 8, 8)], fonts=fs))
    out.append(tc("text/script/subscript-uses-the-fonts-own-form", "layouttext.script", s, spans(["x", ("2", [["subscript"]]), "y"], 10, 1.0, ["font_family", "Kit Serif"]),
                  [text("2", 5, 8, size=10, x1=8), text("y", 8, 8)], fonts=fs))
    out.append(tc("text/script/line-height-set-keeps-the-line-box", "layouttext.script", s, COL(spans(["a", ("b", [["superscript"]])]), TX("Z")),
                  [text("Z", 0, 18)]))
    return out


# -- spans, span style, links, features --------------------------------------------------------------------------------

def spans_cases():
    out = []
    r = [f"{DL}, Text: Text(t => ...) builds rich text from Span and Line; a span has the same formatting methods"]
    out.append(tc("text/spans/styles-in-a-line", "layouttext.spans", r, spans(["Ab", ("Cd", [["bold"]]), ("Ef", [["italic"], ["font_color", "#ff0000"]])]),
                  [text("Ab", 0, 8, x1=12), text("Cd", 12, 8, x1=26, font_contains="Bold"), text("Ef", 26, 8, x1=36, color="#ff0000", font_contains="Italic")]))
    out.append(tc("text/spans/size-per-span-and-the-tallest-line", "layouttext.spans", r, spans(["a", ("b", [["font_size", 20]])]),
                  [text("a", 0, 16, size=10), text("b", 6, 16, size=20, x1=18)]))
    out.append(tc("text/spans/line-forces-a-break", "layouttext.spans", r, spans([("line", "ab"), "cd"]), [text("ab", 0, 8), text("cd", 0, 18)]))
    out.append(tc("text/spans/line-then-style", "layouttext.spans", r, spans([("line", "ab", [["bold"]]), ("cd", [["italic"]])]),
                  [text("ab", 0, 8, x1=14, font_contains="Bold"), text("cd", 0, 18, x1=10, font_contains="Italic")]))
    out.append(tc("text/spans/wrap-across-spans", "layouttext.spans", r, N(decorate=[("width", 40)], **spans(["AA ", ("BB ", [["bold"]]), "CC"])),
                  [text("AA BB", 0, 8, line=True, x1=32), text("BB", 18, 8, font_contains="Bold"), text("CC", 0, 18)]))
    out.append(tc("text/spans/descriptor-settings-are-the-default-for-its-spans", "layouttext.spans", r,
                  spans(["a", ("b", [["bold"]])], 10, 1.0, ["font_color", "#00ff00"]), [text("a", 0, 8, color="#00ff00"), text("b", 6, 8, color="#00ff00", font_contains="Bold")]))
    sr = [f"{DL}, Text: a span has Italic, LetterSpacing, LineHeight, Kerning, Ligatures, Feature, FontFamily and Language"]
    fs = std_fonts([SERIF])
    ser = lambda t, *fmt: TX(t, ["font_family", "Kit Serif"], *fmt)  # noqa: E731
    sp = lambda parts, *fmt: spans(parts, 10, 1.0, ["font_family", "Kit Serif"], *fmt)  # noqa: E731
    kw = dict(fonts=fs)
    out.append(tc("text/spanstyle/italic-span", "layouttext.spanstyle", sr, spans(["AB", ("CD", [["italic"]])]), [text("AB", 0, 8, x1=12), text("CD", 12, 8, x1=22, font_contains="Italic")]))
    out.append(tc("text/spanstyle/letter-spacing", "layouttext.spanstyle", sr, spans(["AB", ("CD", [["letter_spacing", 2]])]), [{"visual": {"baseline": 8, "chars": "ABCD", "x": [0, 6, 12, 20]}}]))
    out.append(tc("text/spanstyle/negative-letter-spacing", "layouttext.spanstyle", sr, spans([("ABCD", [["letter_spacing", -1]])]), [{"visual": {"baseline": 8, "chars": "ABCD", "x": [0, 5, 10, 15]}}], extra_expect={"overlap_ok": True}))
    out.append(tc("text/spanstyle/line-height-of-a-span", "layouttext.spanstyle", sr, spans(["a", ("b", [["line_height", 2]])], 10, 1.0), [text("a", 0, 13)]))
    out.append(tc("text/spanstyle/kerning-on-by-default", "layouttext.spanstyle", sr, ser("AV"), [text("AV", 0, 8, x1=8)], extra_expect={"overlap_ok": True}, **kw))
    out.append(tc("text/spanstyle/kerning-off", "layouttext.spanstyle", sr, sp([("AV", [["kerning", False]])]), [text("AV", 0, 8, x1=10)], **kw))
    out.append(tc("text/spanstyle/ligature-on-by-default", "layouttext.spanstyle", sr, ser("fi"), [text("fi", 0, 8, x1=7), {"once": {"tokens": ["fi"]}}], **kw))
    out.append(tc("text/spanstyle/ligatures-off", "layouttext.spanstyle", sr, sp([("fi", [["ligatures", False]])]), [text("fi", 0, 8, x1=10), {"glyph_codes": {"run_text": "fi", "glyphs": 2}}], **kw))
    out.append(tc("text/spanstyle/ligature-keeps-the-text", "layouttext.spanstyle", sr, ser("office fine"), [once("office fine")], **kw))
    out.append(tc("text/spanstyle/feature-by-tag-off", ["layouttext.spanstyle", "layouttext.features"], sr, sp([("fi", [["feature", "liga", False]])]), [text("fi", 0, 8, x1=10)], **kw))
    out.append(tc("text/spanstyle/feature-on", ["layouttext.spanstyle", "layouttext.features"], sr, sp([("tt", [["feature", "dlig", True]])]), [text("tt", 0, 8, x1=8)], **kw))
    out.append(tc("text/spanstyle/feature-with-a-value-picks-an-alternate", ["layouttext.spanstyle", "layouttext.features"], sr, sp([("a", [["feature", "salt", 2]])]), [text("a", 0, 8, x1=3)], **kw))
    out.append(tc("text/spanstyle/feature-value-one", ["layouttext.spanstyle", "layouttext.features"], sr, sp([("a", [["feature", "salt", 1]])]), [text("a", 0, 8, x1=4)], **kw))
    out.append(tc("text/spanstyle/feature-the-font-lacks-is-ignored", ["layouttext.spanstyle", "layouttext.features"], sr, sp([("ab", [["feature", "smcp", True]])]), [text("ab", 0, 8, x1=10)], **kw))
    out.append(tc("text/spanstyle/feature-sups-on-uses-the-form-at-full-size", ["layouttext.spanstyle", "layouttext.features"], sr, sp([("x2", [["feature", "sups", True]])]), [text("x2", 0, 8, x1=8, size=10)], **kw))
    out.append(tc("text/spanstyle/later-feature-replaces-an-earlier-one", "layouttext.spanstyle", sr, sp([("fi", [["feature", "liga", False], ["feature", "liga", True]])]), [text("fi", 0, 8, x1=7)], **kw))
    out.append(tc("text/spanstyle/font-family-of-a-span", "layouttext.spanstyle", sr, spans(["AB", ("AB", [["font_family", "Kit Serif"]])]), [text("AB", 12, 8, x1=22, font_contains="Kit-Serif")], **kw))
    lf = std_fonts([LOCL])
    lr_ = sr + ["OpenType: the language selects the language system of the script (DEU for German) and so its locl substitutions"]
    out.append(tc("text/spanstyle/language-selects-localized-forms", "layouttext.spanstyle", lr_,
                  spans([("ss", [["font_family", "Kit Locl"]]), ("ss", [["font_family", "Kit Locl"], ["language", "de-DE"]])]),
                  [{"visual": {"baseline": 8, "chars": "ssss", "x": [0, 5, 10, 13]}}], fonts=lf))
    out.append(tc("text/spanstyle/language-without-a-system-uses-the-default", "layouttext.spanstyle", lr_,
                  spans([("ss", [["font_family", "Kit Locl"], ["language", "fr-FR"]])]), [{"visual": {"baseline": 8, "chars": "ss", "x": [0, 5]}}], fonts=lf))
    br = [f"{DL}, Text: Text has Italic, LetterSpacing, Kerning, Ligatures, Feature, FontFamily and Language on the whole block"]
    out.append(tc("text/blockstyle/italic", "layouttext.blockstyle", br, TX("AB", ["italic"]), [text("AB", 0, 8, x1=10)]))
    out.append(tc("text/blockstyle/letter-spacing", "layouttext.blockstyle", br, TX("AB", ["letter_spacing", 2]), [text("AB", 0, 8, x1=14), {"visual": {"baseline": 8, "chars": "AB", "x": [0, 8]}}]))
    out.append(tc("text/blockstyle/kerning-off", "layouttext.blockstyle", br, ser("AV", ["kerning", False]), [text("AV", 0, 8, x1=10)], **kw))
    out.append(tc("text/blockstyle/ligatures-off", "layouttext.blockstyle", br, ser("fi", ["ligatures", False]), [text("fi", 0, 8, x1=10)], **kw))
    out.append(tc("text/blockstyle/feature", ["layouttext.blockstyle", "layouttext.features"], br, ser("a", ["feature", "salt", 2]), [text("a", 0, 8, x1=3)], **kw))
    out.append(tc("text/blockstyle/feature-off", ["layouttext.blockstyle", "layouttext.features"], br, ser("fi", ["feature", "liga", False]), [text("fi", 0, 8, x1=10)], **kw))
    out.append(tc("text/blockstyle/font-family", "layouttext.blockstyle", br, ser("AB"), [text("AB", 0, 8, x1=10, font_contains="Kit-Serif")], **kw))
    out.append(tc("text/blockstyle/language", "layouttext.blockstyle", br + ["OpenType: the language system selects locl substitutions"], TX("ss", ["font_family", "Kit Locl"], ["language", "de"]),
                  [{"visual": {"baseline": 8, "chars": "ss", "x": [0, 3]}}], fonts=lf))
    out.append(tc("text/blockstyle/spans-inherit-the-block-style", "layouttext.blockstyle", br, spans(["AB", ("AB", [["italic"]])], 10, 1.0, ["letter_spacing", 1]),
                  [{"visual": {"baseline": 8, "chars": "ABAB", "x": [0, 7, 14, 20]}}]))
    out.append(tc("text/blockstyle/default-text-style", "layouttext.blockstyle", [f"{DL}, Default text style: inheritance is field by field"],
                     N(**{"text": {"content": "AB", "format": [["line_height", 1]]}}), [text("AB", 0, 16, x1=24, size=20, color="#ff0000")],
                     docprops={"default_text_style": [["font_size", 20], ["font_color", "#ff0000"]]}))
    out.append(tc("text/blockstyle/own-setting-beats-the-default", "layouttext.blockstyle", [f"{DL}, Default text style: an explicit setting always wins"],
                  TX("AB", ["font_color", "#0000ff"], size=10), [text("AB", 0, 8, x1=12, size=10, color="#0000ff")],
                  docprops={"default_text_style": [["font_size", 20], ["font_color", "#ff0000"]]}))
    # Links
    lr = [f"{DL}, Text: a link on a span covers exactly its glyphs, one annotation rectangle per line it wraps over; each is the annotation's /Contents"]
    out.append(tc("text/spanlinks/uri", "layouttext.spanlinks", lr, spans(["AB ", ("CD", [["hyperlink", "https://example.com/a"]]), " EF"]),
                  [{"link": {"uri": "https://example.com/a", "rect": [18, 0, 30, 10], "contents": "CD"}}, {"links": {"n": 1}}]))
    out.append(tc("text/spanlinks/one-rectangle-per-line", "layouttext.spanlinks", lr, N(decorate=[("width", 30)], **spans(["AA ", ("BB CC", [["hyperlink", "https://example.com/b"]])])),
                  [{"link": {"uri": "https://example.com/b", "rect": [18, 0, 30, 10]}}, {"link": {"uri": "https://example.com/b", "rect": [0, 10, 12, 20]}}, {"links": {"n": 2}}]))
    out.append(tc("text/spanlinks/link-to-an-anchor", "layouttext.spanlinks", lr + [f"{DL}, Pages, numbers, links: anchors are named destinations at the top of their child's first piece"],
                  COL(spans([("go", [["link_to_anchor", "here"]])]), N(page_break={}), N(decorate=[("anchor", "here")], **TX("target"))),
                  [{"link": {"page": 0, "rect": [0, 0, 12, 10], "dest_page": 1}}], pages=2))
    return out


# -- fonts -------------------------------------------------------------------------------------------------------------

def fonts_cases():
    out = []
    rr = [f"{DR}, Fonts: a registry holds faces by family, weight, width class and italic; a style asks for families in order"]
    wts = lambda extra=(): {"add": [{"input": "w300", "family": "Kit Weights", "weight": 300}, {"input": "w500", "family": "Kit Weights", "weight": 500},
                                     {"input": "w900", "family": "Kit Weights", "weight": 900}] + list(extra), "default_family": "Kit Weights"}  # noqa: E731
    wi = ("w300", "w500", "w900")
    for req, adv in ((300, 4), (400, 5.5), (450, 5.5), (500, 5.5), (600, 5.5), (700, 9), (800, 9), (900, 9), (100, 4), (950, 9)):
        # 400 lies between 300 and 500 at equal distance; the rule for ties only says a heavier face wins from 500 up.
        if req == 400:
            continue
        out.append(tc(f"fonts/register/weight-{req}", "layouttext.fonts.register", rr + [f"{DR}, Fonts: nearest weight; an equally near heavier face wins for a requested weight of 500 or more"],
                      TX("AB", ["weight", req]), [text("AB", 0, 8, x1=2 * adv)], fonts=wts()))
    wd = lambda w300, w900: {"add": [{"input": "w300", "family": "Kit Weights", "weight": 400, "width": w300}, {"input": "w900", "family": "Kit Weights", "weight": 400, "width": w900}]}  # noqa: E731
    for req, want_adv, name in ((3, 4, "narrow"), (4, 4, "nearer-the-narrow"), (6, 9, "nearer-the-wide"), (7, 9, "wide"), (9, 9, "beyond-the-widest")):
        out.append(pa(f"fonts/register/width-class-{req}-takes-the-{name}-face", "layouttext.fonts.register", rr + [f"{DR}, Fonts: the face of a family is the one with the right italic flag, then the nearest width class"],
                      [("ab", {"families": ["Kit Weights"], "size": 10, "width": req})], 100, {"max_content": 2 * want_adv}, fonts=wd(3, 7)))
    out.append(tc("fonts/register/italic-falls-back-to-upright", "layouttext.fonts.register", rr + [f"{DR}, Fonts: weights are never synthesized"], TX("AB", ["italic"], ["weight", 300]), [text("AB", 0, 8, x1=8)], fonts=wts()))
    out.append(tc("fonts/register/face-index-of-a-collection", "layouttext.fonts.register", rr + ["OpenType: a TrueType Collection holds several fonts; faceIndex picks one"],
                     COL(TX("AB", ["font_family", "Face One"]), TX("AB", ["font_family", "Face Zero"])),
                     [text("AB", 0, 8, x1=14, font_contains="Bold"), text("AB", 0, 18, x1=12, font_contains="Regular")],
                     fonts={"add": [{"input": "ttc", "family": "Face Zero", "face_index": 0}, {"input": "ttc", "family": "Face One", "face_index": 1}], "default_family": "Face Zero"}))
    out.append(tc("fonts/register/alias", "layouttext.fonts.register", rr, TX("AB", ["font_family", "Body"]), [text("AB", 0, 8, x1=10, font_contains="Kit-Serif")],
                  fonts={**std_fonts([SERIF]), "aliases": {"Body": "Kit Serif"}}))
    out.append(tc("fonts/register/default-family-serves-unregistered-names", "layouttext.fonts.register", rr + [f"{DL}, Which package: the default family is used when a style names no family, or a family that is not registered"],
                  COL(TX("AB"), TX("AB", ["font_family", "No Such Family"])), [text("AB", 0, 8, x1=10), text("AB", 0, 18, x1=10)],
                  fonts={**std_fonts([SERIF]), "default_family": "Kit Serif"}))
    out.append(tc("fonts/register/fallback-families", "layouttext.fonts.register", rr + [f"{DR}, Fonts: characters a family lacks come from the later families of the style, then from the registry's FallbackFamilies"],
                  TX("A\u03b1B"), [text("A\u03b1B", 0, 8, x1=16, line=True), {"visual": {"baseline": 8, "chars": "A\u03b1B", "x": [0, 6, 10]}}],
                  fonts={**std_fonts([SYM]), "fallback_families": ["Kit Sym"]}))
    out.append(tc("fonts/register/fallback-order-first-family-wins", "layouttext.fonts.register", rr,
                  TX("A\u03b1", ["font_family", "Kit Serif"]), [{"visual": {"baseline": 8, "chars": "A\u03b1", "x": [0, 5]}}],
                  fonts={**std_fonts([SERIF, SYM]), "fallback_families": ["Kit Sym"]}))
    def lib(x1, font, tol=0.02, x0=0, count=1):
        return {"text": {"text": "AB", "x0": x0, "x1": x1, "tol": tol, "font_contains": font, "run": True, "count": count}}
    out.append(tc("fonts/default/liberation-families", "layouttext.fonts.default", [f"{DR}, Fonts: CreateDefault registers the Liberation faces and the aliases Sans, Serif, Mono, Monospace; Liberation is metric-compatible with Arial, Times New Roman and Courier New (Adobe Core 14 AFM widths: Helvetica A 667 B 667, Times-Roman A 722 B 667, Courier 600)"],
                     COL(TX("AB", ["font_family", "Sans"]), TX("AB", ["font_family", "Serif"]), TX("AB", ["font_family", "Mono"]), TX("AB", ["font_family", "Monospace"]), TX("AB")),
                     [lib(13.34, "LiberationSans", count=2), lib(13.89, "LiberationSerif"), lib(12.0, "LiberationMono", count=2)],
                     fonts={}, extra_expect={"overlap_ok": True}))
    out.append(tc("fonts/default/bold-and-italic-faces", "layouttext.fonts.default", [f"{DR}, Fonts: the twelve Liberation faces (Arimo-compatible widths: Bold A 722 B 722)"],
                  COL(TX("AB", ["bold"]), TX("AB", ["italic"])), [lib(14.44, "LiberationSans-Bold"), lib(13.34, "LiberationSans-Italic")], fonts={}))
    out.append(tc("fonts/default/standard-14-names-are-not-embedded", "layouttext.fonts.default", [f"{DR}, Fonts: standard-14 names select the unshaped path, drawn with the PDF standard font and not embedded (ISO 32000-2 9.6.2.2)"],
                  COL(TX("AB", ["font_family", "Helvetica"]), TX("AB", ["font_family", "Times-Roman"])),
                  [{"text": {"text": "AB", "x0": 0, "font_contains": "Helvetica", "run": True}}, {"text": {"text": "AB", "x0": 0, "font_contains": "Times-Roman", "run": True}},
                   {"unembedded_fonts": {"names": ["Helvetica", "Times-Roman"]}}], fonts={}, extra_expect={"overlap_ok": True}))
    out.append(tc("fonts/default/embedded-as-a-subset", "layouttext.fonts.default", [f"{DR}, Fonts: text is shaped and embedded as a subset of the glyphs used (ISO 32000-2 9.6.4, a six-letter tag and a plus sign)"],
                  TX("AB"), [{"subset_fonts": {"names": ["LiberationSans"]}}], fonts={}))
    sysr = [f"{DR}, Fonts: system fonts are consulted only after UseSystemFonts(provider); family names that are not registered are then looked up in the provider"]
    out.append(tc("fonts/system/unregistered-family-does-not-reach-system-fonts", "layouttext.fonts.system", sysr,
                  TX("AB", ["font_family", "Kit Serif"]), [text("AB", 0, 8, x1=12, font_contains="Kit-Mono")]))
    out.append(tc("fonts/system/provider-answers-an-unregistered-family", "layouttext.fonts.system", sysr,
                  TX("AB", ["font_family", "Kit Serif"]), [text("AB", 0, 8, x1=10, font_contains="Kit-Serif")], fonts={**std_fonts([]), "use_system_fonts": {"Kit Serif": "serif"}}, extra_inputs=("serif",)))
    out.append(tc("fonts/system/registered-family-wins-over-the-provider", "layouttext.fonts.system", sysr,
                  TX("AB", ["font_family", "Kit Mono"]), [text("AB", 0, 8, x1=12, font_contains="Kit-Mono")], fonts={**std_fonts([]), "use_system_fonts": {"Kit Mono": "serif"}}, extra_inputs=("serif",)))
    out.append(tc("fonts/system/provider-has-no-such-family", "layouttext.fonts.system", sysr,
                  TX("AB", ["font_family", "No Such"]), [text("AB", 0, 8, x1=12, font_contains="Kit-Mono")], fonts={**std_fonts([]), "use_system_fonts": {"Kit Serif": "serif"}}, extra_inputs=("serif",)))
    sh = [f"{DR}, Fonts: TextFontRegistry.Shared holds the default faces and serves documents that set no registry of their own"]
    out.append(case("fonts/shared/document-without-a-registry-uses-the-default-faces", ["layouttext.fonts.register", "layouttext.fonts.default"], sh,
                    {"pages": [page(TX("AB", ["bold"]), 200, 200, 0)]}, [{"text": {"text": "AB", "x0": 0, "x1": 14.44, "tol": 0.02, "font_contains": "LiberationSans-Bold", "run": True}}, {"subset_fonts": {"names": ["LiberationSans"]}}], pages=1))
    return out


# -- shaping, fallback, bidi -------------------------------------------------------------------------------------------

def shaping_cases():
    return []


def break_cases():
    return []


def engine_cases():
    return []


def inline_cases():
    return []
