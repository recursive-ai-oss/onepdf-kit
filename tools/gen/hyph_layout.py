"""Cases of the `hyphenation` suite that lay a paragraph out with a hyphenator (feature row `hyphenation.layout`).

A custom hyphenator answers a point list per word; the paragraph must break at those points and nowhere else inside the
word. The expected lines are worked out from the documented line-filling rule (layout-text.md, Pipeline step 6) with the
test font's fixed advance: opportunities are the places after spaces and, where the text offers none, the hyphenator's
points; a line takes the last opportunity at which its content without trailing spaces fits, a hyphenation point adding
the hyphen's width; trailing spaces hang. The points of the standard words come from the Liang reference.
"""

from __future__ import annotations

from .casegen import Spec
from .layout_common import FONT_FILES, doc, page, std_fonts, T, N, COL
from . import hyph_ref as ref

DR = "onepdf-csharp docs/layout-text.md (Pipeline: Break, Fill; Hyphenation patterns)"
ADV = 6.0          # Kit Mono regular at 10 pt
HY = "\u00ad"      # the hyphen's text in the output (the engine maps the drawn hyphen to a soft hyphen)
PROV = {"generator": "tools/gen/hyph_layout.py: the document, the hyphenator's table and the expected lines are written by the generator",
        "witness": "construction: the test font's fixed advance (tools/record/layout_fonts.py) and the documented line-filling rule; the points of ordinary words come from tools/gen/hyph_ref.py (Liang's algorithm); "
                   "the output is read back with the kit's own reader"}


def lines_of(text: str, table: dict, width: float) -> list[str]:
    """Greedy first fit over the opportunities, as the documentation states."""
    # opportunities: (offset after which the line may end, is_hyphenation_point)
    opps = []
    pos = 0
    words = text.split(" ")
    for wi, w in enumerate(words):
        for p in table.get(w, []):
            opps.append((pos + p, True))
        pos += len(w)
        if wi < len(words) - 1:
            pos += 1
            opps.append((pos, False))           # after the space
    opps.append((len(text), False))
    out, start = [], 0
    while start < len(text):
        best = None
        for o, hy in opps:
            if o <= start:
                continue
            content = text[start:o].rstrip(" ")
            w = ADV * len(content) + (ADV if hy else 0)
            if w <= width + 1e-9:
                best = (o, hy)
            else:
                if best is None:
                    best = (o, hy)           # nothing fits: the piece stays whole
                break
        o, hy = best
        out.append(text[start:o].rstrip(" ") + (HY if hy else ""))
        start = o
    return out


def lcase(path, refs, text, table, width, extra_text_fmt=(), w=200):
    lines = lines_of(text, table, width)
    fmt = [["font_size", 10], ["line_height", 1.0], ["hyphenator", {"words": table}]] + [list(x) for x in extra_text_fmt]
    node = N(text={"content": text, "format": fmt}, decorate=[["width", width]])
    d = doc([page(node, w, 200, 0)])
    files = {k: {"path": FONT_FILES[k]} for k in ("mono", "mono_b", "mono_i", "mono_bi")}
    return Spec(id=f"own:hyphenation/layout/{path}", suite="hyphenation", refs=[DR] + refs, expect={"status": "ok", "pages": 1, "checks": [{"lines": {"texts": lines}}]},
                args={"document": d}, op="layout", tags=["feature:hyphenation.layout"], provenance=PROV, operation_extra={"inputs": files})


def cases() -> list:
    en = ref.bundled("en-us")
    pts = {w: en.breaks(w) for w in ("hyphenation", "international", "typography", "understanding", "mathematics", "extraordinary", "communication")}
    out = []
    out.append(lcase("one-word-breaks-at-the-points", [], "hyphenation", pts, 40))
    out.append(lcase("hyphen-width-counts-exactly-fits", [], "hyphenation", {"hyphenation": [2, 6]}, 42))
    out.append(lcase("hyphen-width-counts-one-short", [], "hyphenation", {"hyphenation": [2, 6]}, 41))
    out.append(lcase("only-the-given-points-are-used", [], "international", {"international": [5]}, 60))
    out.append(lcase("no-points-no-breaks-in-the-word", [], "international", {}, 200))
    out.append(lcase("word-after-words", [], "the international typography understanding", pts, 90))
    out.append(lcase("several-words-narrow", [], "extraordinary communication mathematics", pts, 54))
    out.append(lcase("space-break-preferred-when-it-fits", [], "aa hyphenation bb", pts, 78))
    return out
