"""Cases of the `layout` suite: line breaking, hyphenation, justification and the paragraph engine on its own
(rows `layouttext.linebreak.*`, `layouttext.hyphenation`, `layouttext.justify.letterspacing`, `layouttext.engine`, `layouttext.align`).

The engine cases use `layout_paragraph`: Kit Mono at 10 pt advances 6 per character (a space too), so every width is
arithmetic. A line's `text` is compared without its trailing spaces (they hang past the edge).
"""

from __future__ import annotations

from .layout_common import N, case, pa, spans, std_fonts, text
from .layout_text import DR, TX, tc

MONO = {"families": ["Kit Mono"], "size": 10}
SH = "\u00ad"
HY = "\u2010"


def L(t, **kw):
    return {"text": t, **kw}


def eng(path, row, refs, t, width, lines, style=None, **kw):
    expect = {"lines": lines}
    expect.update(kw.pop("expect", {}))
    return pa(path, row, refs, [(t, style or MONO)] if isinstance(t, str) else t, width, expect, **kw)


def cases():
    from . import layout_kp
    return greedy() + engine() + hyphenation() + justify() + layout_kp.cases()


def greedy():
    out = []
    g = [f"{DR}, Pipeline: opportunities are UAX #14; a line takes the last opportunity at which its content, without trailing spaces, fits; trailing spaces hang"]
    row = "layouttext.linebreak.greedy"
    out.append(eng("break/greedy/exact-fit", row, g, "aa bb cc", 30, [L("aa bb", width=30), L("cc", width=12)]))
    out.append(eng("break/greedy/one-point-short", row, g, "aa bb cc", 29.9, [L("aa"), L("bb"), L("cc")]))
    out.append(eng("break/greedy/last-fitting-opportunity", row, g, "aa bb cc dd", 40, [L("aa bb", width=30), L("cc dd", width=30)]))
    out.append(eng("break/greedy/trailing-spaces-hang", row, g, "aa      bb", 14, [L("aa", width=12), L("bb")]))
    out.append(eng("break/greedy/break-after-a-hyphen", row, g + ["UAX #14 LB21: a break is allowed after a hyphen-minus"], "ab-cd", 18, [L("ab-", width=18), L("cd")]))
    out.append(eng("break/greedy/compound-word", row, g, "well-known", 30, [L("well-", width=30), L("known")]))
    out.append(eng("break/greedy/no-break-space-holds-words-together", row, g + ["UAX #14 LB12: no break after a no-break space"], "aa\u00a0bb cc", 30, [L("aa\u00a0bb", width=30), L("cc")]))
    out.append(eng("break/greedy/no-break-space-overflows", row, g, "aa\u00a0bb cc", 20, [L("aa\u00a0bb", overflows=True), L("cc")]))
    out.append(eng("break/greedy/piece-wider-than-the-line-stays-whole", row, g + [f"{DR}, Pipeline: if no opportunity fits the piece up to the next one stays whole and the line has Overflows"],
                   "abcdefgh ij", 24, [L("abcdefgh", width=48, overflows=True), L("ij", overflows=False)]))
    out.append(eng("break/greedy/line-ends-at-a-newline", row, g, "aa\nbb", 100, [L("aa", paragraph_end=True), L("bb", paragraph_end=True)]))
    out.append(eng("break/greedy/wrapped-line-is-not-a-paragraph-end", row, g, "aa bb", 12, [L("aa", paragraph_end=False), L("bb", paragraph_end=True)]))
    # Ideographs break between characters (UAX #14 LB, class ID); the CJK subset advances 1000 units for these characters.
    cj = std_fonts([{"input": "cjk", "family": "Kit CJK"}])
    st = {"families": ["Kit CJK"], "size": 10}
    out.append(eng("break/greedy/ideographs-break-between-characters", row, g + ["UAX #14 LB: ideographs (class ID) allow a break between any two"], "\u65e5\u672c\u8a9e\u4e00\u4e8c\u4e09", 30,
                   [L("\u65e5\u672c\u8a9e", width=30), L("\u4e00\u4e8c\u4e09", width=30)], style=st, fonts=cj))
    out.append(eng("break/greedy/kana-break-between-characters", row, g, "\u3042\u3044\u3046\u3048\u304a", 25, [L("\u3042\u3044", width=20), L("\u3046\u3048", width=20), L("\u304a")], style=st, fonts=cj))
    # A layout Text built on the engine: the same breaks, drawn.
    out.append(tc("break/greedy/text-wraps-at-the-box-width", row, g, TX("aa bb cc", decorate=[("width", 30)]), [text("aa bb", 0, 8, line=True, x1=30), text("cc", 0, 18)]))
    out.append(tc("break/greedy/text-option-is-greedy-by-default", row, g + [f"{DR}, Knuth-Plass: greedy stays the default"], TX("aa bb cc", ["greedy_line_breaks"], decorate=[("width", 30)]), [text("aa bb", 0, 8, line=True), text("cc", 0, 18)]))
    return out


def engine():
    out = []
    e = [f"{DR}, Pipeline: normalise: \\r\\n, \\r, U+2028 and U+2029 become \\n; tabs become spaces; other control characters are dropped; U+00AD is removed and remembered"]
    row = "layouttext.engine"
    for name, src in (("crlf", "aa\r\nbb"), ("cr", "aa\rbb"), ("line-separator", "aa\u2028bb"), ("paragraph-separator", "aa\u2029bb"), ("lf", "aa\nbb")):
        out.append(eng(f"engine/normalise/{name}", row, e, src, 100, [L("aa", paragraph_end=True), L("bb")], expect={"text": "aa\nbb"}))
    out.append(eng("engine/normalise/tab-becomes-a-space", row, e, "aa\tbb", 100, [L("aa bb", width=30)], expect={"text": "aa bb"}))
    out.append(eng("engine/normalise/control-characters-are-dropped", row, e, "a\u0001b\u007fc", 100, [L("abc", width=18)], expect={"text": "abc"}))
    out.append(eng("engine/normalise/soft-hyphen-leaves-the-text", row, e, f"ab{SH}cd", 100, [L("abcd", width=24)], expect={"text": "abcd"}))
    d = [f"{DR}, Measure: TextParagraph.DefaultStyle is the style of spans that give none (default 11 pt, default family, black); a span that gives a style uses that style"]
    out.append(pa("engine/default-style/applies-to-spans-without-a-style", row, d, [("ab", None)], 100, {"max_content": 24, "height": 20}, paragraph={"default_style": {"families": ["Kit Mono"], "size": 20}}))
    out.append(pa("engine/default-style/a-span-with-its-own-style-ignores-it", row, d, [("ab", {"families": ["Kit Mono"], "size": 10})], 100, {"max_content": 12, "height": 10}, paragraph={"default_style": {"families": ["Kit Mono"], "size": 20}}))
    out.append(pa("engine/default-style/own-style-starts-from-the-library-defaults", row, d, [("ab", {"families": ["Kit Mono"], "letter_spacing": 2})], 100, {"max_content": 17.2}, paragraph={"default_style": {"families": ["Kit Mono"], "size": 20}}))
    # Content widths.
    c = [f"{DR}, Measure: MinContentWidth is the widest piece between break opportunities, MaxContentWidth the longest line with nothing wrapped"]
    out.append(eng("engine/content/min-and-max", row, c, "aa bbbb c", 100, [L("aa bbbb c")], expect={"min_content": 24, "max_content": 54}))
    out.append(eng("engine/content/min-counts-a-hyphenation-hyphen", row, c, f"abc{SH}def", 100, [L("abcdef")], expect={"min_content": 24, "max_content": 36}))
    out.append(eng("engine/content/max-follows-hard-breaks", row, c, "aa\nbbbb", 100, [L("aa"), L("bbbb")], expect={"max_content": 24}))
    out.append(eng("engine/content/max-includes-the-first-line-indent", row, c, "aa bb", 100, [L("aa bb", x=10)], paragraph={"first_line_indent": 10}, expect={"max_content": 40}))
    # Line boxes: ascent 8, descent 2.
    h = [f"{DR}, Pipeline: line boxes: each item contributes the ascent and descent of its font at its size; with LineHeight set the box is that tall; the tallest span decides"]
    out.append(eng("engine/lines/font-height", row, h, "aa bb", 12, [L("aa", top=0, height=10, baseline=8), L("bb", top=10, height=10, baseline=8)], expect={"height": 20}))
    out.append(eng("engine/lines/line-height-in-em", row, h, "aa bb", 12, [L("aa", top=0, height=15, baseline=10.5), L("bb", top=15, height=15, baseline=10.5)], style={**MONO, "line_height": 1.5}))
    out.append(eng("engine/lines/tallest-span-decides", row, h, [("aa ", MONO), ("bb", {**MONO, "size": 20})], 100, [L("aa bb", height=20, baseline=16)]))
    out.append(eng("engine/lines/empty-line-has-the-font-height", row, h, "aa\n\nbb", 100, [L("aa", height=10), L("", height=10, top=10), L("bb", height=10, top=20)]))
    # Split: any boundary between two lines is a place to split.
    sp = [f"{DR}, Measure: Split(n) returns the first n lines and a continuation holding the rest exactly as an unsplit layout laid them out, moved up to the top"]
    ex = pa("engine/split/first-two-lines", row, sp, [("aa bb cc dd", MONO)], 12,
            {"lines": [L("aa", top=0), L("bb", top=10), L("cc", top=20), L("dd", top=30)], "split_first": [L("aa", top=0), L("bb", top=10)],
             "split_rest": [L("cc", top=0, baseline=8), L("dd", top=10, baseline=8)]}, split=2)
    out.append(ex)
    out.append(pa("engine/split/at-the-first-line", row, sp, [("aa bb", MONO)], 12, {"split_first": [L("aa", top=0)], "split_rest": [L("bb", top=0)]}, split=1))
    # Limits.
    out.append(pa("engine/limits/paragraph-of-more-than-sixteen-million-characters", row, [f"{DR}, Limits and behaviour: a paragraph holds at most 2^24 characters"],
                  [("a", MONO)], 100, {"status": "error"}, repeat=16777217))
    # Alignment through the engine (the layout cases are in text/align).
    al = [f"{DR}, Pipeline: Start/End follow the direction of the paragraph, Left/Right do not; Justify adds equal extra width to every stretchable space (U+0020, U+00A0, U+3000)"]
    row_a = "layouttext.align"
    for name, a, x in (("left", "left", 0), ("right", "right", 82), ("center", "center", 41), ("start", "start", 0), ("end", "end", 82)):
        out.append(eng(f"engine/align/{name}", row_a, al, "abc", 100, [L("abc", x=x, width=18)], paragraph={"alignment": a}))
    out.append(eng("engine/align/justify-spreads-the-extra-over-the-spaces", row_a, al, "aa bb cc dd", 40,
                   [L("aa bb", width=40), L("cc dd", width=30)], paragraph={"alignment": "justify"}))
    out.append(eng("engine/align/justify-two-spaces-share-equally", row_a, al, "a b c dd", 36, [L("a b c", width=36), L("dd")], paragraph={"alignment": "justify"}))
    out.append(eng("engine/align/justify-stretches-no-break-spaces", row_a, al, "a\u00a0b c dd", 36, [L("a\u00a0b c", width=36), L("dd")], paragraph={"alignment": "justify"}))
    out.append(eng("engine/align/justify-does-not-stretch-the-last-line", row_a, al, "aa bb cc", 40, [L("aa bb", width=40), L("cc", width=12)], paragraph={"alignment": "justify"}))
    out.append(eng("engine/align/justify-leaves-a-line-without-spaces", row_a, al, "abcdef gh", 40, [L("abcdef", width=36), L("gh")], paragraph={"alignment": "justify"}))
    out.append(eng("engine/indent/first-line-indent-start", "layouttext.indent", [f"{DR}, Pipeline: the first-line indent is on the start side and shrinks the width of the first line"], "aa bb cc", 40,
                   [L("aa", x=20, width=12), L("bb cc", x=0, width=30)], paragraph={"first_line_indent": 20}))
    out.append(eng("engine/indent/first-line-indent-rtl", "layouttext.indent", [f"{DR}, Pipeline: the first-line indent is on the start side (the right in a right-to-left paragraph)"], "aa bb cc", 40,
                   [L("aa", x=8, width=12), L("bb cc", x=10, width=30)], paragraph={"first_line_indent": 20, "direction": "right_to_left", "alignment": "start"}))
    return out


def hyphenation():
    out = []
    row = "layouttext.hyphenation"
    h = [f"{DR}, Pipeline: opportunities are UAX #14 plus soft hyphens and IHyphenator points, used only where UAX #14 offers no break; at a hyphenation point the hyphen's width counts"]
    hy = {"words": {"abcdefgh": [3, 6]}}
    out.append(eng("hyphenation/soft-hyphen-breaks-a-word", row, h, f"abc{SH}defgh", 30, [L("abc", ends_with_hyphen=True, width=24), L("defgh", ends_with_hyphen=False, width=30)]))
    out.append(eng("hyphenation/soft-hyphen-unused-when-the-word-fits", row, h, f"abc{SH}def", 100, [L("abcdef", ends_with_hyphen=False)]))
    out.append(eng("hyphenation/hyphen-width-counts", row, h, f"xx abc{SH}def", 36, [L("xx", ends_with_hyphen=False), L("abcdef", ends_with_hyphen=False)]))
    out.append(eng("hyphenation/hyphen-fits-exactly", row, h, f"abc{SH}def", 24, [L("abc", ends_with_hyphen=True, width=24), L("def", width=18)]))
    out.append(eng("hyphenation/hyphen-at-the-limit", row, h, f"abcd{SH}efgh", 30, [L("abcd", overflows=False, ends_with_hyphen=True, width=30), L("efgh")]))
    out.append(eng("hyphenation/latest-point-that-fits", row, h, f"ab{SH}cd{SH}efghij", 36, [L("abcd", ends_with_hyphen=True, width=30), L("efghij", width=36)]))
    out.append(eng("hyphenation/hook-supplies-points", row, h + ["IHyphenator.GetBreaks(word, language): offsets in characters from the start of the word"], "abcdefgh", 30,
                   [L("abc", ends_with_hyphen=True), L("defgh")], paragraph={"hyphenator": hy}))
    out.append(eng("hyphenation/hook-points-in-the-second-word", row, h, "xx abcdefgh", 42, [L("xx abc", ends_with_hyphen=True), L("defgh")], paragraph={"hyphenator": hy}))
    out.append(eng("hyphenation/hook-unknown-word-is-left-whole", row, h, "abcdefghij", 30, [L("abcdefghij", overflows=True)], paragraph={"hyphenator": hy}))
    out.append(eng("hyphenation/hook-point-not-used-where-uax14-breaks", row, h, "abc-defgh", 30, [L("abc-", width=24, ends_with_hyphen=False), L("defgh")], paragraph={"hyphenator": {"words": {"abc-defgh": [2, 5]}}}))
    out.append(eng("hyphenation/min-content-counts-the-hyphen", row, h, f"abc{SH}defgh", 100, [L("abcdefgh")], expect={"min_content": 30}))
    # The Text element: the line-end hyphen is the font's hyphen glyph mapped to U+00AD in the text layer.
    out.append(tc("hyphenation/text-draws-the-hyphen", row, h + [f"{DR}, Drawing: a line-end hyphen is the font's hyphen glyph (U+2010 if the font has it, else -) mapped to U+00AD (ISO 32000-2 14.8.2.2.3)"],
                  TX(f"abc{SH}defgh", decorate=[("width", 30)]), [text(f"abc{SH}", 0, 8, line=True, x1=24), text("defgh", 0, 18)]))
    out.append(tc("hyphenation/text-hook", row, h, TX("abcdefgh", ["hyphenator", hy], decorate=[("width", 30)]), [text(f"abc{SH}", 0, 8, line=True, x1=24), text("defgh", 0, 18)]))
    out.append(tc("hyphenation/descriptor-hook-applies-to-its-spans", row, h, N(text={"spans": [{"span": "abcdefgh"}], "format": [["font_size", 10], ["line_height", 1], ["hyphenator", hy]]}, decorate=[("width", 30)]),
                  [text(f"abc{SH}", 0, 8, line=True, x1=24), text("defgh", 0, 18)]))
    return out


def justify():
    out = []
    row = "layouttext.justify.letterspacing"
    j = [f"{DR}, Pipeline: a line with no space stays at the start edge unless JustifyWithLetterSpacing spreads the extra between characters"]
    out.append(eng("justify/letter-spacing-spreads-a-line-without-spaces", row, j, "abcd efgh", 40,
                   [L("abcd", width=40), L("efgh", width=24)], paragraph={"alignment": "justify", "justify_with_letter_spacing": True}))
    out.append(eng("justify/off-by-default", row, j, "abcd efgh", 40, [L("abcd", width=24), L("efgh")], paragraph={"alignment": "justify"}))
    out.append(eng("justify/spaces-are-stretched-first", row, j, "aa bb cc", 40, [L("aa bb", width=40), L("cc")], paragraph={"alignment": "justify", "justify_with_letter_spacing": True}))
    out.append(eng("justify/letter-spacing-ignored-for-left-alignment", row, j, "abcd efgh", 40, [L("abcd", width=24), L("efgh")], paragraph={"alignment": "left", "justify_with_letter_spacing": True}))
    return out
