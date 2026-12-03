"""Cases of the `layout` suite: objects inside a line of text (row `layouttext.inline`).

Kit Mono at 10 pt: ascent 8, descent 2. A line holds "AB" at 20 pt (12 per letter, ascent 16, descent 4, so the line is 20 high with its
baseline 16 below the top) followed by an object in the 10 pt block style. Rules: onepdf-csharp docs/layout.md (Inline objects) and
layout-text.md (Inline objects).
"""

from __future__ import annotations

from .layout_box import BLUE, GREY, RED
from .layout_common import COL, N, case, doc, fill, once, page, std_fonts, text
from .layout_text import TX, tc

DOC = "onepdf-csharp docs/layout-text.md, Inline objects"
ROW = "layouttext.inline"
BLOCK = [["font_size", 10], ["line_height", 1.0]]


def line(*parts, w=None, **kw):
    node = {"text": {"spans": list(parts), "format": BLOCK}}
    if w:
        kw.setdefault("decorate", []).append(("width", w))
    return N(**node, **kw)


def big(t="AB"):
    return {"span": t, "format": [["font_size", 20]]}


def canvas(w, h, *fmt, paint=None):
    pw, ph = paint or (w, h)
    return {"inline_canvas": {"width": w, "height": h, "ops": [["set_fill_rgb", 1, 0, 0], ["rectangle", 0, 0, pw, ph], ["fill"]]}, "format": [list(f) if isinstance(f, (list, tuple)) else [f] for f in fmt]}


def red(x, top, w, h, **kw):
    return fill((x, top, x + w, top + h), RED, **kw)


def cases():
    out = []
    r = [f"{DOC}: the object is one character, as wide as the object; objects against the baseline or the text come first and raise the line's ascent and descent as far as they reach; objects aligned to the top then add what they lack below the baseline, objects aligned to the bottom what they lack above it"]
    # A 6-high object in a 20-high line (baseline at 16; the object's font is the 10 pt block style: ascent 8, descent 2).
    for name, fmt, top in (("baseline", [], 10), ("top", ["align_top"], 0), ("middle", ["align_middle"], 10), ("text-top", ["align_text_top"], 8),
                           ("text-bottom", ["align_text_bottom"], 12), ("bottom", ["align_bottom"], 14)):
        out.append(tc(f"inline/align/{name}", ROW, r, line(big(), canvas(10, 6, *fmt)), [red(24, top, 10, 6), text("AB", 0, 16, size=20)]))
    out.append(tc("inline/align/baseline-offset-raises-the-object", ROW, r + ["InlineDescriptor.Baseline: the object's own baseline sits on the line's baseline, raised by the offset"],
                  line(big(), canvas(10, 6, ["baseline", 3])), [red(24, 7, 10, 6)]))
    out.append(tc("inline/align/negative-baseline-offset-lowers-it", ROW, r, line(big(), canvas(10, 6, ["baseline", -3])), [red(24, 13, 10, 6)]))
    out.append(tc("inline/align/inner-baseline-for-baseline-alignment", ROW, r + ["InlineDescriptor.InnerBaseline: the distance from the object's bottom edge up to its own baseline"],
                  line(big(), canvas(10, 6, ["inner_baseline", 2])), [red(24, 12, 10, 6)]))
    # Line growth.
    g = [f"{DOC}: Line box: objects against the baseline raise the line's ascent; with GrowsLine false (FixedLineHeight) the object is placed by the same rules but changes nothing"]
    out.append(tc("inline/line/tall-baseline-object-grows-the-line", ROW, g, COL(line(canvas(10, 20)), TX("Z")), [red(0, 0, 10, 20), text("Z", 0, 30)]))
    out.append(tc("inline/line/short-object-keeps-the-line", ROW, g, COL(line(canvas(10, 5)), TX("Z")), [red(0, 3, 10, 5), text("Z", 0, 18)]))
    out.append(tc("inline/line/top-aligned-object-adds-below-the-baseline", ROW, g, COL(line(canvas(10, 14, "align_top")), TX("Z")), [red(0, 0, 10, 14), text("Z", 0, 22)]))
    out.append(tc("inline/line/bottom-aligned-object-adds-above-the-baseline", ROW, g, COL(line(canvas(10, 14, "align_bottom")), TX("Z")), [red(0, 0, 10, 14), text("Z", 0, 22)]))
    out.append(tc("inline/line/fixed-line-height-changes-nothing", ROW, g, COL(line(canvas(10, 20, "fixed_line_height")), TX("Z")), [red(0, -12, 10, 20), text("Z", 0, 18)], extra_expect={"invariants": False}))
    # Size.
    s = [f"{DOC}: a picture or canvas has the size you give; Width, Height and MaxWidth override"]
    out.append(tc("inline/size/canvas-advances-by-its-width", ROW, s, line({"span": "A"}, canvas(10, 6), {"span": "B"}), [text("A", 0, 8), red(6, 2, 10, 6), text("B", 16, 8)]))
    out.append(tc("inline/size/image", ROW, s, line({"span": "A"}, {"inline_image": {"input": "red", "width": 8, "height": 8}}, {"span": "B"}),
                  [{"image": {"bbox": [6, 0, 14, 8]}}, text("B", 14, 8)], extra_inputs=("red",)))
    out.append(tc("inline/size/image-with-alt-text-and-alignment", ROW, s + ["the alt text is the ActualText of an invisible space before the object"],
                  line(big(), {"inline_image": {"input": "red", "width": 8, "height": 8}, "format": [["alt_text", "Company logo"], ["align_top"]]}),
                  [{"image": {"bbox": [24, 0, 32, 8]}}, text("Company logo", 24, 16)], extra_inputs=("red",)))
    # Breaks and neighbours.
    b = [f"{DOC}: the object has line break class CB: a break is allowed before and after it (UAX #14 LB20); KeepWithNeighbours clears the two opportunities"]
    out.append(tc("inline/break/a-break-is-allowed-after-the-object", ROW, b, line({"span": "aa"}, canvas(10, 6), {"span": "bb"}, w=30),
                  [text("aa", 0, 8), red(12, 2, 10, 6), text("bb", 0, 18)]))
    out.append(tc("inline/break/keep-with-neighbours", ROW, b, line({"span": "aa"}, canvas(10, 6, "keep_with_neighbours"), {"span": "bb"}, w=30),
                  [text("aa", 0, 8), red(12, 2, 10, 6), text("bb", 22, 8)]))
    # Links and structure.
    l = [f"{DOC}: Hyperlink and LinkToAnchor on the descriptor link the object's box; Artifact marks it as pagination or decoration"]
    out.append(tc("inline/link/hyperlink", ROW, l, line(big(), canvas(10, 6, ["hyperlink", "https://example.com/i"])), [{"link": {"uri": "https://example.com/i", "rect": [24, 10, 34, 16]}}, {"links": {"n": 1}}]))
    out.append(tc("inline/link/link-to-an-anchor", ROW, l, COL(line(canvas(10, 6, ["link_to_anchor", "there"])), N(page_break={}), N(decorate=[("anchor", "there")], **TX("target"))),
                  [{"link": {"page": 0, "dest_page": 1}}], pages=2))
    out.append(tc("inline/structure/canvas-without-alt-text-is-an-artifact", ROW, l + ["onepdf-csharp docs/layout.md, Tagging: a Canvas without AltText is an artifact"], line(big(), canvas(10, 6)), [red(24, 10, 10, 6, artifact=True)]))
    out.append(tc("inline/structure/alt-text-makes-it-content", ROW, l + ["onepdf-csharp docs/layout.md, Tagging: AltText on a figure"], line(big(), canvas(10, 6, ["alt_text", "A square"])),
                  [red(24, 10, 10, 6, artifact=False), {"struct": {"type": "Figure", "count": 1}}]))
    out.append(tc("inline/structure/artifact-flag-on-an-object-with-alt-text", ROW, l, line(big(), canvas(10, 6, ["alt_text", "A square"], "artifact")), [red(24, 10, 10, 6, artifact=True)]))
    # Element in the line.
    e = [f"{DOC}: an Inline element takes its content's widest natural width (no wrapping) and the height that gives; Width, Height and MaxWidth override; with a MaxWidth the content wraps inside it"]
    elem = lambda t, *fmt: {"inline": N(decorate=[("background", GREY)], **TX(t)), "format": [list(f) if isinstance(f, (list, tuple)) else [f] for f in fmt]}  # noqa: E731
    out.append(tc("inline/element/natural-size", ROW, e, line({"span": "A"}, elem("NEW"), {"span": "B"}), [fill((6, 0, 24, 10), GREY), text("NEW", 6, 8), text("B", 24, 8)]))
    out.append(tc("inline/element/max-width-wraps-inside", ROW, e, line({"span": "A"}, elem("aa bb", ["max_width", 12]), {"span": "B"}),
                  [fill((6, 0, 18, 20), GREY), text("aa", 6, 8), text("bb", 6, 18), text("B", 18, 8)]))
    out.append(tc("inline/element/width-override", ROW, e, line({"span": "A"}, elem("x", ["width", 30])), [fill((6, 0, 36, 10), GREY)]))
    out.append(tc("inline/element/stays-whole-across-a-break", ROW, e, line({"span": "A"}, elem("aaaa"), w=20), [text("A", 0, 8), text("aaaa", 0, 18)], extra_expect={"overlap_ok": True}))
    return out
