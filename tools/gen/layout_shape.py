"""Cases of the `layout` suite: shaping, script fallback chains and bidirectional paragraphs (rows `layouttext.shaping`,
`layouttext.fallback`, `layouttext.bidi`).

Glyph advances and offsets of the Noto subsets come from HarfBuzz (tools/record/layout_shape.py, recorded in
tools/gen/data/layout_shape.json); the Kit fonts' metrics are round numbers (tools/record/layout_fonts.py). A shaped
sample is judged as the origin of every glyph the library draws: the pen position plus the glyph's offset.
"""

from __future__ import annotations

import json
from pathlib import Path

from .layout_common import COL, N, case, doc, pa, page, std_fonts, text
from .layout_text import DL, DR, LOCL, SYM, TX, tc

HB = json.loads((Path(__file__).parent / "data" / "layout_shape.json").read_text(encoding="utf-8"))
FAMILY = {"arabic": "Noto Sans Arabic", "deva": "Noto Sans Devanagari", "bengali": "Noto Sans Bengali", "tamil": "Noto Sans Tamil", "hebrew": "Noto Sans Hebrew", "thai": "Noto Sans Thai",
          "mark": "Kit Mark", "serif": "Kit Serif"}
SIZE = 10


def origins(sample: str, x0: float = 0.0, size: float = SIZE) -> list:
    """Glyph origins [x, dy] at `size` from HarfBuzz's visual-order glyph list: pen + offset; a positive y offset raises the glyph."""
    s = HB["samples"][sample]
    k = size / s["upem"]
    pen, out = x0, []
    for _name, _cluster, xa, _ya, xo, yo in s["glyphs"]:
        out.append([pen + xo * k, -yo * k])
        pen += xa * k
    return out


def width_of(sample: str, size: float = SIZE) -> float:
    s = HB["samples"][sample]
    return sum(g[2] for g in s["glyphs"]) * size / s["upem"]


def fonts_for(*keys):
    extra = [{"input": k, "family": FAMILY[k]} for k in keys]
    return std_fonts(extra)


# pdftotext restores logical order for these; it reverses a ligature or a mark cluster, so those are judged by glyph origins only.
LOGICAL_BY_POPPLER = {"bn-word", "ta-word", "ar-word", "ar-two-words", "ar-forms", "ar-isolated", "he-word", "deva-plain", "thai-plain", "serif-av", "serif-fi"}


def shaped(path, row, sample, refs, **kw):
    s = HB["samples"][sample]
    fam = FAMILY[s["font"]]
    checks = [{"glyph_origins": {"font_contains": "", "origins": origins(sample)}}]
    if sample in LOGICAL_BY_POPPLER:
        checks.append({"pdftotext": {"tokens": [s["text"]]}})
    return tc(path, row, refs, TX(s["text"], ["font_family", fam], ["align_left"]), checks, fonts=fonts_for(s["font"]), extra_expect={"overlap_ok": True}, **kw)


def cases():
    return shaping() + fallback() + bidi()


def shaping():
    out = []
    hbref = "HarfBuzz 15.0.0 (hb-shape equivalent through uharfbuzz 0.57.0): glyph advances and offsets for the sample, recorded in tools/gen/data/layout_shape.json"
    arab = [f"{DR}, Pipeline: runs of one bidi level and one shaping group are shaped together, so Arabic joining continues across spans", hbref]
    for k, why in (("ar-word", "joining forms of a word"), ("ar-lam-alef", "the lam-alef ligature is one glyph"), ("ar-two-words", "two words and the space between"),
                   ("ar-forms", "initial, medial and final forms of one letter"), ("ar-isolated", "an isolated form"),
                   ("ar-marks", "vowel marks are zero-advance glyphs positioned by mark attachment"), ("ar-digits", "Arabic-Indic digits")):
        out.append(shaped(f"shaping/arabic/{k[3:]}", "layouttext.shaping", k, arab + [why]))
    dev = [f"{DR}, Pipeline: Indic shaping (reordering, half forms, conjuncts, reph)", hbref]
    for k, why in (("deva-conjunct", "a conjunct and a vowel sign"), ("deva-hindi", "a pre-base matra and a half form"), ("deva-ksha", "the ksha conjunct is one glyph"),
                   ("deva-matra", "the short i matra is drawn before its consonant"), ("deva-reph", "reph moves above the following consonant"), ("deva-plain", "plain consonants")):
        out.append(shaped(f"shaping/devanagari/{k[5:]}", "layouttext.shaping", k, dev + [why]))
    ind = [f"{DR}, Pipeline: Indic shaping covers the Indic scripts (reordering, conjuncts, split vowels)", hbref]
    for k, why in (("bn-word", "Bengali: vowel signs and anusvara"), ("bn-conjunct", "Bengali: the ksha conjunct"), ("bn-matra", "Bengali: the pre-base i matra"),
                   ("ta-word", "Tamil: a vowel sign and a virama (pulli)"), ("ta-split-vowel", "Tamil: a two-part vowel sign surrounds its consonant")):
        out.append(shaped(f"shaping/indic/{k}", "layouttext.shaping", k, ind + [why]))
    th = [f"{DR}, Pipeline: Thai is shaped with its mark positioning and breaks only at spaces and punctuation", hbref]
    out.append(shaped("shaping/thai/consonants", "layouttext.shaping", "thai-plain", th))
    out.append(shaped("shaping/thai/word-with-marks", "layouttext.shaping", "thai-word", th))
    out.append(shaped("shaping/hebrew/word", "layouttext.shaping", "he-word", [f"{DR}, Pipeline: Hebrew with kerning, drawn right to left", hbref]))
    out.append(shaped("shaping/latin/mark-attachment", "layouttext.shaping", "mark-acute", [f"{DR}, Pipeline: GPOS mark positioning for Latin", hbref]))
    out.append(shaped("shaping/latin/kerning-and-ligature-pair", "layouttext.shaping", "serif-av", [f"{DR}, Pipeline: GPOS kerning", hbref]))
    out.append(shaped("shaping/latin/ligature", "layouttext.shaping", "serif-fi", [f"{DR}, Pipeline: GSUB ligatures", hbref]))
    # Shaping continues across spans of different colour and size (one shaping group).
    ar = HB["samples"]["ar-word"]["text"]
    out.append(tc("shaping/arabic/joining-continues-across-spans", "layouttext.shaping", arab + ["a change of colour does not break a join"],
                  N(text={"spans": [{"span": ar[:2], "format": [["font_color", "#ff0000"]]}, {"span": ar[2:]}],
                          "format": [["font_size", 10], ["line_height", 1], ["font_family", FAMILY["arabic"]], ["align_left"]]}),
                  [{"glyph_origins": {"origins": origins("ar-word")}}, {"pdftotext": {"tokens": [ar]}}], fonts=fonts_for("arabic"), extra_expect={"overlap_ok": True}))
    # Extraction returns logical order: the text of an RTL run is the logical string, drawn in display order (ISO 32000-2 14.8.2.3.3).
    out.append(tc("shaping/logical-order/arabic-text-layer", "layouttext.shaping", arab + [f"{DR}, Drawing: right-to-left runs are drawn in display order; the text given with each run is in logical order"],
                  TX(ar, ["font_family", FAMILY["arabic"]], ["align_left"]), [{"pdftotext": {"tokens": [ar]}}], fonts=fonts_for("arabic"), extra_expect={"overlap_ok": True}))
    # Latin with Greek and Cyrillic from one family: no shaping group boundary, plain advances.
    out.append(tc("shaping/greek-and-cyrillic", "layouttext.shaping", [f"{DR}, Fonts: Kit Sym covers Greek, Cyrillic and Hebrew at 400 units"],
                  TX("\u03b1\u03b2 \u0430\u0431", ["font_family", "Kit Sym"], ["align_left"]), [{"visual": {"baseline": 8, "chars": "\u03b1\u03b2 \u0430\u0431", "x": [0, 4, 8, 12, 16]}}], fonts=std_fonts([SYM])))
    return out


def fallback():
    out = []
    fr = [f"{DR}, Fonts: characters a family lacks come from the later families of the style, then from the registry's FallbackFamilies; OneFont picks the face per grapheme cluster"]
    fs = std_fonts([SYM])
    out.append(tc("fallback/span-chain-takes-the-second-family", "layouttext.fallback", fr, TX("A\u03b1B", ["font_family", "Kit Mono", "Kit Sym"]),
                  [{"visual": {"baseline": 8, "chars": "A\u03b1B", "x": [0, 6, 10]}}, {"text": {"text": "A", "x0": 0, "font_contains": "Kit-Mono", "run": True}}, {"text": {"text": "\u03b1", "x0": 6, "font_contains": "Kit-Sym", "run": True}}], fonts=fs))
    out.append(tc("fallback/chain-order-first-family-wins", "layouttext.fallback", fr, TX("\u03b1", ["font_family", "Kit Sym", "Kit Mono"]),
                  [{"text": {"text": "\u03b1", "x0": 0, "x1": 4, "font_contains": "Kit-Sym", "run": True}}], fonts=fs))
    out.append(tc("fallback/chain-per-span", "layouttext.fallback", fr,
                  N(text={"spans": [{"span": "A\u03b1", "format": [["font_family", "Kit Mono", "Kit Sym"]]}, {"span": "\u0430B", "format": [["font_family", "Kit Sym", "Kit Mono"]]}],
                          "format": [["font_size", 10], ["line_height", 1]]}),
                  [{"visual": {"baseline": 8, "chars": "A\u03b1\u0430B", "x": [0, 6, 10, 14]}}], fonts=fs))
    out.append(tc("fallback/hebrew-and-cyrillic-from-the-chain", "layouttext.fallback", fr, TX("a \u05d0 \u0431", ["font_family", "Kit Mono", "Kit Sym"], ["align_left"]),
                  [{"once": {"tokens": ["\u05d0", "\u0431"]}}], fonts=fs))
    out.append(pa("fallback/character-in-no-family-is-reported", "layouttext.fallback", fr + [f"{DR}, Fonts: a character no face has is drawn as the first face's missing-glyph box and reported in ShapedParagraph.Warnings"],
                  [("A\u4e2dB", {"families": ["Kit Mono", "Kit Sym"], "size": 10})], 100, {"warnings": True, "max_content": 18}, fonts=fs))
    out.append(pa("fallback/complete-chain-has-no-warning", "layouttext.fallback", fr, [("A\u03b1B", {"families": ["Kit Mono", "Kit Sym"], "size": 10})], 100, {"warnings": False, "max_content": 16}, fonts=fs))
    return out


def bidi():
    out = []
    br = [f"{DR}, Pipeline: runs of one bidi level (UAX #9); the base direction of a layout text is the direction of its position (document, page or element); Start and End follow it, Left and Right do not"]
    fs = std_fonts([SYM])
    FAM = ["font_family", "Kit Mono", "Kit Sym"]
    W = ("width", 100)
    RTL = {"direction": "rtl"}
    he = "\u05d0\u05d1\u05d2"
    # Logical "ab <alef bet gimel> cd" in a left-to-right paragraph: the Hebrew word reverses in place.
    out.append(tc("bidi/ltr-paragraph-reverses-the-hebrew-run", "layouttext.bidi", br, TX(f"ab {he} cd", FAM, ["align_left"], decorate=[W]),
                  [{"visual": {"baseline": 8, "chars": f"ab {he[::-1]} cd", "x": [0, 6, 12, 18, 22, 26, 30, 36, 42]}}, {"pdftotext": {"tokens": [he]}}], fonts=fs))
    out.append(tc("bidi/rtl-document-orders-runs-from-the-right", "layouttext.bidi", br + ["UAX #9 L2: reorder by level"], TX(f"{he[:2]} cd", FAM, decorate=[W]),
                  [{"visual": {"baseline": 8, "chars": f"cd {he[:2][::-1]}", "x": [74, 80, 86, 92, 96]}}, {"pdftotext": {"tokens": [he[:2], "cd"]}}], fonts=fs, docprops=RTL))
    out.append(tc("bidi/rtl-document-aligns-start-on-the-right", "layouttext.bidi", br, TX(he, FAM, ["align_start"], decorate=[W]),
                  [{"visual": {"baseline": 8, "chars": he[::-1], "x": [88, 92, 96]}}], fonts=fs, docprops=RTL))
    out.append(tc("bidi/rtl-document-left-alignment-stays-left", "layouttext.bidi", br, TX(he, FAM, ["align_left"], decorate=[W]),
                  [{"visual": {"baseline": 8, "chars": he[::-1], "x": [0, 4, 8]}}], fonts=fs, docprops=RTL))
    out.append(tc("bidi/numbers-keep-their-order-in-rtl-text", "layouttext.bidi", br + ["UAX #9 W2-W7, I1: European numbers inside right-to-left text are level 2"],
                  TX(f"{he[:2]} 12", FAM, decorate=[W]), [{"visual": {"baseline": 8, "chars": f"12 {he[:2][::-1]}", "x": [74, 80, 86, 92, 96]}}], fonts=fs, docprops=RTL))
    out.append(tc("bidi/rtl-document-with-latin-text", "layouttext.bidi", br, TX("ab cd", FAM, ["align_start"], decorate=[W]),
                  [{"visual": {"baseline": 8, "chars": "ab cd", "x": [70, 76, 82, 88, 94]}}], fonts=fs, docprops=RTL))
    out.append(tc("bidi/element-direction-rtl-in-an-ltr-document", "layouttext.bidi", br, N(decorate=[W, ("right_to_left",)], **TX(he, FAM, ["align_start"])),
                  [{"visual": {"baseline": 8, "chars": he[::-1], "x": [88, 92, 96]}}], fonts=fs))
    out.append(tc("bidi/each-line-is-its-own-paragraph", "layouttext.bidi", br + [f"{DR}, Pipeline: each \\n-separated line is its own bidi paragraph"],
                  TX(f"ab {he}\n{he} ab", FAM, ["align_left"], decorate=[W]),
                  [{"visual": {"baseline": 8, "chars": f"ab {he[::-1]}", "x": [0, 6, 12, 18, 22, 26]}},
                   {"visual": {"baseline": 18, "chars": f"{he[::-1]} ab", "x": [0, 4, 8, 12, 18, 24]}}], fonts=fs))
    out.append(tc("bidi/wrapped-rtl-lines-start-on-the-right", "layouttext.bidi", br,
                  TX(f"{he} {he} {he}", ["font_family", "Kit Sym"], ["align_start"], decorate=[("width", 30)]),
                  [{"visual": {"baseline": 8, "chars": he[::-1] + " " + he[::-1], "x": [2, 6, 10, 14, 18, 22, 26]}},
                   {"visual": {"baseline": 18, "chars": he[::-1], "x": [18, 22, 26]}}], fonts=fs, docprops=RTL))
    # The paragraph engine: Auto takes the first strong character; LeftToRight and RightToLeft force the base direction.
    er = [f"{DR}, Pipeline: Start and End follow the direction of that bidi paragraph, forced or taken from the first strong character (UAX #9 P2, P3)"]
    for name, para_, text_, x in (("auto-hebrew-is-right-to-left", {"direction": "auto", "alignment": "start"}, f"{he}", 88), ("auto-latin-is-left-to-right", {"direction": "auto", "alignment": "start"}, "abc", 0),
                                  ("forced-left-to-right-over-hebrew", {"direction": "left_to_right", "alignment": "start"}, he, 0),
                                  ("forced-right-to-left-over-latin", {"direction": "right_to_left", "alignment": "start"}, "abc", 82),
                                  ("auto-skips-leading-neutrals", {"direction": "auto", "alignment": "start"}, f"1 {he}", 84),
                                  ("end-in-an-rtl-paragraph-is-the-left", {"direction": "right_to_left", "alignment": "end"}, he, 0)):
        w_ = 4 * 3 if text_ == he else (18 if text_ == "abc" else 4 * 3 + 6 + 6)
        out.append(pa(f"bidi/engine/{name}", "layouttext.bidi", er, [(text_, {"families": ["Kit Mono", "Kit Sym"], "size": 10})], 100,
                      {"lines": [{"text": text_, "x": x if text_ != f"1 {he}" else 100 - w_}]}, paragraph=para_, fonts=fs))
    return out
