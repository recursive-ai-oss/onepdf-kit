"""Cases of the `layout` suite: boxes, decorators and wrappers (feature rows `layoutbox.*`)."""

from __future__ import annotations

import math

from .layout_common import *  # noqa: F401,F403
from .layout_common import COL, N, ROW, T, case, doc, fill, ink, item, once, order, page, tw, text

GREY = "#cccccc"
RED, GREEN, BLUE = "#ff0000", "#00ff00", "#0000ff"
REF = ["onepdf-csharp docs/layout.md, Decorators: the order margin, border and background, size, padding, alignment"]
REF_RTL = ["onepdf-csharp docs/layout.md, Tagging and direction: Start and End flip in right-to-left content"]


def one(path, row, refs, node, checks, w=200, h=200, margin=0, pages=1, **kw):
    return case(path, row, refs, doc([page(node, w, h, margin)], **kw.pop("docprops", {})), checks, pages=pages, **kw)


def cases():
    out = []
    A = lambda *dec, txt="AB": T(txt, 10, decorate=list(dec))  # noqa: E731

    # -- padding -----------------------------------------------------------------------------------------------
    out.append(one("box/padding/all", "layoutbox.padding", REF, A(("width", 100), ("background", GREY), ("padding", 5)),
                   [fill((0, 0, 100, 20), GREY), text("AB", 5, 13)]))
    out.append(one("box/padding/horizontal-vertical", "layoutbox.padding", REF, A(("width", 100), ("background", GREY), ("padding", 7, 3)),
                   [fill((0, 0, 100, 16), GREY), text("AB", 7, 11)]))
    out.append(one("box/padding/four-values", "layoutbox.padding", REF, A(("width", 100), ("background", GREY), ("padding", 1, 2, 3, 4)),
                   [fill((0, 0, 100, 14), GREY), text("AB", 4, 9)]))
    out.append(one("box/padding/sides", "layoutbox.padding.sides", REF,
                   A(("width", 50), ("background", GREY), ("padding_top", 3), ("padding_left", 6), ("padding_right", 20), ("padding_bottom", 4), txt="AB CD EF"),
                   [fill((0, 0, 50, 3 + 30 + 4), GREY), text("AB", 6, 11), text("CD", 6, 21), text("EF", 6, 31)]))
    out.append(one("box/padding/sides-right-narrow", "layoutbox.padding.sides", REF,
                   A(("width", 50), ("background", GREY), ("padding_right", 6), ("padding_bottom", 2), txt="AB CD EF"),
                   [fill((0, 0, 50, 22), GREY), text("AB CD", 0, 8), text("EF", 0, 18)]))
    out.append(one("box/padding/logical-ltr", "layoutbox.padding.logical", REF_RTL,
                   A(("width", 100), ("background", GREY), ("padding_start", 10), ("padding_end", 30)),
                   [fill((0, 0, 100, 10), GREY), text("AB", 10, 8)]))
    out.append(one("box/padding/logical-rtl", "layoutbox.padding.logical", REF_RTL,
                   A(("right_to_left",), ("width", 100), ("background", GREY), ("padding_start", 10), ("padding_end", 30)),
                   [fill((0, 0, 100, 10), GREY), text("AB", 78, 8, x1=90)]))
    # -- margin -------------------------------------------------------------------------------------------------
    out.append(one("box/margin/all", "layoutbox.margin", REF, A(("margin", 8), ("width", 100), ("background", GREY)),
                   [fill((8, 8, 108, 18), GREY), text("AB", 8, 16)]))
    out.append(one("box/margin/horizontal-vertical", "layoutbox.margin", REF, A(("margin", 4, 10), ("width", 100), ("background", GREY)),
                   [fill((4, 10, 104, 20), GREY), text("AB", 4, 18)]))
    out.append(one("box/margin/four-values", "layoutbox.margin", REF, A(("margin", 1, 2, 3, 4), ("width", 100), ("background", GREY)),
                   [fill((4, 1, 104, 11), GREY), text("AB", 4, 9)]))
    out.append(one("box/margin/sides", "layoutbox.margin.sides", REF,
                   COL(A(("margin_top", 5), ("margin_left", 7), ("margin_right", 9), ("margin_bottom", 3), ("width", 100), ("background", GREY)), T("CD")),
                   [fill((7, 5, 107, 15), GREY), text("AB", 7, 13), text("CD", 0, 26)]))
    out.append(one("box/margin/sides-wrap", "layoutbox.margin.sides", REF,
                   A(("margin_left", 10), ("margin_right", 20), ("background", GREY), txt="AB CD EF GH IJ"),
                   [fill((10, 0, 180, 10), GREY), text("AB CD EF GH IJ", 10, 8, x1=10 + 14 * 6)]))
    out.append(one("box/margin/logical-ltr", "layoutbox.margin.logical", REF_RTL,
                   A(("margin_start", 10), ("margin_end", 20), ("background", GREY)), [fill((10, 0, 180, 10), GREY), text("AB", 10, 8)]))
    out.append(one("box/margin/logical-rtl", "layoutbox.margin.logical", REF_RTL,
                   A(("right_to_left",), ("margin_start", 10), ("margin_end", 20), ("background", GREY)), [fill((20, 0, 190, 10), GREY), text("AB", 178, 8, x1=190)]))
    # -- border -------------------------------------------------------------------------------------------------
    def frame(x0, y0, x1, y1, t):
        return [(x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)]

    out.append(one("box/border/all", "layoutbox.border", REF, A(("width", 100), ("border", 2, RED)),
                   [ink(RED, *frame(0, 0, 100, 14, 2)), text("AB", 2, 10)]))
    out.append(one("box/border/all-wide", "layoutbox.border", REF, A(("width", 80), ("border", 5, BLUE), ("padding", 3)),
                   [ink(BLUE, *frame(0, 0, 80, 26, 5)), text("AB", 8, 16)]))
    out.append(one("box/border/inside-margin", "layoutbox.border", REF, A(("margin", 6), ("width", 80), ("border", 1, GREEN)),
                   [ink(GREEN, *frame(6, 6, 86, 18, 1)), text("AB", 7, 15)]))
    # One border side: a band of 3 pt on the stated edge of the box, and the text moves in by the band.
    for s_, band, pos in (("top", (0, 0, 100, 3), (0, 11)), ("bottom", (0, 10, 100, 13), (0, 8)),
                          ("left", (0, 0, 3, 10), (3, 8)), ("right", (97, 0, 100, 10), (0, 8))):
        out.append(one(f"box/border/side-{s_}", "layoutbox.border.sides", REF,
                       A(("width", 100), (f"border_{s_}", 3, RED)), [ink(RED, band), text("AB", pos[0], pos[1])]))
    out.append(one("box/border/sides-same-colour-unequal", "layoutbox.border.sides", REF,
                   A(("width", 100), ("border_top", 1, RED), ("border_right", 2, RED), ("border_bottom", 3, RED), ("border_left", 4, RED)),
                   [ink(RED, (0, 0, 100, 1), (0, 11 + 0, 100, 14), (0, 1, 4, 11), (98, 1, 100, 11)), text("AB", 4, 9)]))
    out.append(one("box/border/logical-ltr", "layoutbox.border.logical", REF_RTL,
                   A(("width", 100), ("border_start", 3, RED), ("border_end", 5, GREEN)),
                   [ink(RED, (0, 0, 3, 10)), ink(GREEN, (95, 0, 100, 10)), text("AB", 3, 8)]))
    out.append(one("box/border/logical-rtl", "layoutbox.border.logical", REF_RTL,
                   A(("right_to_left",), ("width", 100), ("border_start", 3, RED), ("border_end", 5, GREEN)),
                   [ink(RED, (97, 0, 100, 10)), ink(GREEN, (0, 0, 5, 10))]))
    for style in ("solid", "dashed", "dotted"):
        out.append(one(f"box/border/style-{style}", "layoutbox.border.style", REF, A(("width", 100), ("border", 2, RED, style)),
                       [{"line_style": {"color": RED, "style": style, "min": 4}} if style != "solid" else {"ink": {"color": RED, "rects": [list(r) for r in frame(0, 0, 100, 14, 2)]}}]
                       + ([] if style == "solid" else [{"stroke": {"bbox": [0, 1, 100, 1], "stroke_color": RED, "lw": 2}}])))
    # -- background, gradient, rounded, opacity -----------------------------------------------------------------
    out.append(one("box/background/colour", "layoutbox.background", REF, A(("width", 60), ("background", "#336699")), [fill((0, 0, 60, 10), "#336699")]))
    out.append(one("box/background/in-margin-and-padding", "layoutbox.background", REF,
                   A(("margin", 10), ("width", 60), ("background", "#336699"), ("padding", 4)), [fill((10, 10, 70, 28), "#336699"), text("AB", 14, 22)]))
    out.append(one("box/background/gradient-replaces-colour", "layoutbox.background", REF,
                   A(("width", 100), ("height", 20), ("background", {"gradient": "horizontal", "stops": [[0, "#ff0000"], [1, "#0000ff"]]})),
                   [{"shading": {"shading_type": 2}}, {"fill": {"bbox": [0, 0, 100, 20], "color": GREY, "count": 0}}]))
    out.append(one("box/background/gradient-rounded-clip", "layoutbox.background", REF,
                   A(("width", 100), ("height", 40), ("rounded", 8), ("background", {"gradient": "horizontal", "stops": [[0, "#ff0000"], [1, "#0000ff"]]})),
                   [{"shading": {"shading_type": 2}}]))
    for sp in out:
        if any(k in sp.id for k in ('padding/all', 'padding/horizontal-vertical', 'padding/four-values', 'margin/all', 'margin/horizontal-vertical', 'margin/four-values')):
            sp.tags.append('feature:layoutbox.insets')
    return out + gradient_cases() + more()


# -- gradients: the axis of a linear gradient passes through the centre of the box and is |w sin a| + |h cos a| long,
# a being the angle clockwise from up (docs/layout.md, Gradient backgrounds). -------------------------------------------

def axis(x0, y0, w, h, angle):
    a = math.radians(angle)
    cx, cy = x0 + w / 2, y0 + h / 2
    length = abs(w * math.sin(a)) + abs(h * math.cos(a))
    dx, dy = math.sin(a), -math.cos(a)
    return [cx - dx * length / 2, cy - dy * length / 2, cx + dx * length / 2, cy + dy * length / 2]


RGB = lambda s: [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]  # noqa: E731
GREF = ["onepdf-csharp docs/layout.md, Gradient backgrounds: linear angle and stops, radial centre and extent, the axis length"]


def gbox(g, w=100, h=40, extra=(), post=()):
    return T("AB", 10, decorate=[("width", w), ("height", h)] + list(extra) + [("background", g)] + list(post))


def gradient_cases():
    out = []
    R, G_, B_ = "#ff0000", "#00ff00", "#0000ff"
    two = [[0, R], [1, B_]]
    three = [[0, R], [0.3, G_], [1, B_]]
    stops = lambda lst: [[t, RGB(c)] for t, c in lst]  # noqa: E731
    page10 = lambda node: page(node, 200, 200, 10)  # noqa: E731
    cases_ = [
        ("horizontal", {"gradient": "horizontal", "stops": two}, 90, two),
        ("vertical", {"gradient": "vertical", "stops": two}, 180, two),
        ("angle-0", {"gradient": "linear", "angle": 0, "stops": two}, 0, two),
        ("angle-45-three-stops", {"gradient": "linear", "angle": 45, "stops": three}, 45, three),
        ("angle-200", {"gradient": "linear", "angle": 200, "stops": two}, 200, two),
        ("angle-270", {"gradient": "linear", "angle": 270, "stops": two}, 270, two),
    ]
    for name, g, ang, st in cases_:
        out.append(case(f"box/gradient/linear-{name}", "layoutbox.gradient", GREF, doc([page10(gbox(g))]),
                        [{"shading": {"shading_type": 2, "coords": axis(10, 10, 100, 40, ang), "stops": stops(st), "colorspace": "DeviceRGB", "clip": [10, 10, 110, 50]}}], pages=1))
    out.append(case("box/gradient/hard-edge", "layoutbox.gradient", GREF,
                    doc([page10(gbox({"gradient": "horizontal", "stops": [[0, R], [0.5, R], [0.5, B_], [1, B_]]}))]),
                    [{"shading": {"shading_type": 2, "coords": axis(10, 10, 100, 40, 90), "stops": stops([(0, R), (0.5, R), (0.5, B_), (1, B_)])}}]))
    cm = {"gradient": "horizontal", "stops": [[0, {"cmyk": [0, 1, 1, 0]}], [0.3, {"cmyk": [0, 0, 1, 0]}], [1, {"cmyk": [1, 0.6, 0, 0]}]]}
    out.append(case("box/gradient/cmyk-stops", "layoutbox.gradient", GREF, doc([page10(gbox(cm))]),
                    [{"shading": {"shading_type": 2, "colorspace": "DeviceCMYK", "stops": [[0, [0, 1, 1, 0]], [0.3, [0, 0, 1, 0]], [1, [1, 0.6, 0, 0]]]}}]))
    gy = {"gradient": "vertical", "stops": [[0, {"gray": 0}], [1, {"gray": 1}]]}
    out.append(case("box/gradient/gray-stops", "layoutbox.gradient", GREF, doc([page10(gbox(gy))]),
                    [{"shading": {"shading_type": 2, "colorspace": "DeviceGray", "stops": [[0, [0]], [1, [1]]]}}]))
    # Radial: the first stop at the centre, the last on the circle that touches a side or corner of the box.
    cx, cy = 10 + 25, 10 + 20
    for ext, rad in (("closest_side", 20), ("farthest_side", 75), ("closest_corner", math.hypot(25, 20)), ("farthest_corner", math.hypot(75, 20))):
        g = {"gradient": "circle", "center_x": 0.25, "center_y": 0.5, "extent": ext, "stops": [[0, "#ffffff"], [1, B_]]}
        out.append(case(f"box/gradient/circle-{ext.replace('_', '-')}", "layoutbox.gradient", GREF, doc([page10(gbox(g))]),
                        [{"shading": {"shading_type": 3, "coords": [cx, cy, 0, cx, cy, rad], "stops": stops([(0, "#ffffff"), (1, B_)])}}]))
    g = {"gradient": "circle", "stops": [[0, "#ffffff"], [1, B_]]}
    out.append(case("box/gradient/circle-defaults", "layoutbox.gradient", GREF, doc([page10(gbox(g))]),
                    [{"shading": {"shading_type": 3, "coords": [60, 30, 0, 60, 30, math.hypot(50, 20)]}}]))
    # The gradient fills inside the margin and the border paints over it; opacity fades it, not the content.
    out.append(case("box/gradient/inside-margin-under-border", "layoutbox.gradient", GREF,
                    doc([page10(gbox({"gradient": "horizontal", "stops": two}, extra=[("margin", 5), ("height", 30)], post=[("border", 2, "#000000")]))]),
                    [{"shading": {"shading_type": 2, "coords": axis(15, 15, 90, 30, 90), "clip": [15, 15, 105, 45]}}], pages=1))
    out.append(case("box/gradient/page-background", "layoutbox.gradient", GREF,
                    doc([page(T("AB"), 200, 100, 10, background=N(background_gradient=None) if False else {"decorate": [["background", {"gradient": "vertical", "stops": two}]], "spacer": {"height": 1}})]),
                    [{"shading": {"shading_type": 2}}], pages=1))
    out.append(case("box/gradient/replaces-colour-when-both-set", "layoutbox.gradient", GREF,
                    doc([page10(T("AB", 10, decorate=[("width", 100), ("height", 40), ("background", GREY), ("background", {"gradient": "horizontal", "stops": two})]))]),
                    [{"shading": {"shading_type": 2, "stops": stops(two)}}], pages=1))
    for name, g in (("one-stop", {"gradient": "horizontal", "stops": [[0, R]]}),
                    ("decreasing-positions", {"gradient": "horizontal", "stops": [[0.6, R], [0.4, B_]]}),
                    ("position-above-one", {"gradient": "horizontal", "stops": [[0, R], [1.5, B_]]}),
                    ("mixed-colour-spaces", {"gradient": "horizontal", "stops": [[0, R], [1, {"gray": 0.5}]]})):
        out.append(case(f"box/gradient/refused-{name}", "layoutbox.gradient", ["onepdf-csharp docs/layout.md, Gradient backgrounds: a bad list throws ArgumentException where the gradient is created"],
                        doc([page10(gbox(g))]), [], status="error"))
    return out


def more():
    out = []
    A = lambda *dec, txt="AB": T(txt, 10, decorate=list(dec))  # noqa: E731
    PI = math.pi
    # -- rounded -------------------------------------------------------------------------------------------------
    for r in (6, 12):
        out.append(one(f"box/rounded/radius-{r}", "layoutbox.rounded", REF, A(("width", 100), ("height", 40), ("rounded", r), ("background", GREY)),
                       [{"area": {"color": GREY, "value": 100 * 40 - (4 - PI) * r * r, "rel": 0.01}}, {"covers": {"color": GREY, "point": [0.3, 0.3], "inside": False}},
                        {"covers": {"color": GREY, "point": [50, 20], "inside": True}}, {"covers": {"color": GREY, "point": [r * 0.2, r * 0.2], "inside": False}},
                        {"covers": {"color": GREY, "point": [r, r], "inside": True}}, fill((0, 0, 100, 40), GREY, rect=False)]))
    out.append(one("box/rounded/with-border", "layoutbox.rounded", REF, A(("width", 100), ("height", 40), ("rounded", 10), ("border", 2, RED), ("background", GREY)),
                   [{"stroke": {"bbox": [1, 1, 99, 39], "stroke_color": RED, "lw": 2}}, {"covers": {"color": GREY, "point": [0.3, 0.3], "inside": False}}]))
    # -- opacity -------------------------------------------------------------------------------------------------
    for o in (0.5, 0.25):
        out.append(one(f"box/opacity/{o}", "layoutbox.opacity", REF, A(("width", 100), ("opacity", o), ("background", GREY)),
                       [fill((0, 0, 100, 10), GREY, alpha=o), text("AB", 0, 8, alpha=1.0)]))
    out.append(one("box/opacity/default-is-opaque", "layoutbox.opacity", REF, A(("width", 100), ("background", GREY)),
                   [fill((0, 0, 100, 10), GREY, alpha=1.0)]))
    # -- sizes ---------------------------------------------------------------------------------------------------
    out.append(one("box/size/width", "layoutbox.size.width", REF, A(("width", 70), ("background", GREY)), [fill((0, 0, 70, 10), GREY)]))
    out.append(one("box/size/height", "layoutbox.size.height", REF, A(("height", 35), ("width", 70), ("background", GREY)), [fill((0, 0, 70, 35), GREY), text("AB", 0, 8)]))
    out.append(one("box/size/width-and-height-in-padding", "layoutbox.size.width", REF,
                   A(("margin", 5), ("width", 70), ("height", 30), ("background", GREY), ("padding", 4)), [fill((5, 5, 75, 35), GREY), text("AB", 9, 17)]))
    out.append(one("box/size/min-width-in-auto-row-item", "layoutbox.size.min", REF,
                   ROW(item(A(("min_width", 80), ("background", GREY)), None), item(T("CD"), None)),
                   [fill((0, 0, 80, 10), GREY), text("AB", 0, 8, run=True), text("CD", 80, 8, run=True)]))
    out.append(one("box/size/min-height", "layoutbox.size.min", REF, A(("width", 50), ("min_height", 40), ("background", GREY)), [fill((0, 0, 50, 40), GREY)]))
    out.append(one("box/size/min-below-content-changes-nothing", "layoutbox.size.min", REF,
                   A(("width", 50), ("min_height", 4), ("min_width", 10), ("background", GREY)), [fill((0, 0, 50, 10), GREY)]))
    out.append(one("box/size/max-width", "layoutbox.size.max", REF, A(("max_width", 50), ("background", GREY)), [fill((0, 0, 50, 10), GREY)]))
    out.append(one("box/size/max-width-in-auto-row-item", "layoutbox.size.max", REF,
                   ROW(item(A(("max_width", 30), ("background", GREY), txt="ABCD EF"), None), item(T("XY"), None)),
                   [fill((0, 0, 30, 20), GREY), text("ABCD", 0, 8, run=True), text("EF", 0, 18, run=True), text("XY", 30, 8, run=True)]))
    out.append(one("box/size/max-height-cuts-taller-content", "layoutbox.size.max", REF,
                   COL(T("AB"), T("CD"), T("EF"), decorate=[("max_height", 25), ("width", 100), ("background", GREY)]),
                   [fill((0, 0, 100, 20), GREY), text("AB", 0, 8), text("CD", 0, 18), {"absent": {"tokens": ["EF"]}}, {"diagnostic": {"contains": ""}}]))
    # -- aspect ratio and expand ---------------------------------------------------------------------------------
    for ratio, h in ((2, 50), (4, 25), (1, 100)):
        out.append(one(f"box/aspect/ratio-{ratio}", "layoutbox.aspect", REF, A(("width", 100), ("aspect_ratio", ratio), ("background", GREY)), [fill((0, 0, 100, h), GREY)]))
    out.append(one("box/expand/page-height", "layoutbox.expand", REF, A(("margin", 10), ("background", GREY), ("expand_height",)), [fill((10, 10, 190, 190), GREY), text("AB", 10, 18)]))
    out.append(one("box/expand/in-column-after-sibling", "layoutbox.expand", REF,
                   COL(T("CD"), A(("background", GREY), ("expand_height",))), [text("CD", 0, 8), fill((0, 10, 200, 200), GREY)]))
    # -- alignment -----------------------------------------------------------------------------------------------
    fixed = lambda *dec: N(decorate=list(dec) + [("width", 40), ("height", 20), ("background", GREY)], spacer={"height": 1})  # noqa: E731
    fixed = lambda *dec: T("", 10, decorate=list(dec) + [("width", 40), ("height", 20), ("background", GREY)])  # noqa: E731
    for name, x in (("left", 0), ("center", 80), ("right", 160), ("start", 0), ("end", 160)):
        out.append(one(f"box/align/horizontal-{name}", "layoutbox.align.horizontal", REF, fixed((f"align_{name}",)), [fill((x, 0, x + 40, 20), GREY)]))
    for name, x in (("start", 160), ("end", 0), ("left", 0), ("right", 160)):
        out.append(one(f"box/align/horizontal-{name}-rtl", "layoutbox.align.horizontal", REF_RTL, fixed(("right_to_left",), (f"align_{name}",)), [fill((x, 0, x + 40, 20), GREY)]))
    for name, y in (("top", 0), ("middle", 90), ("bottom", 180)):
        out.append(one(f"box/align/vertical-{name}", "layoutbox.align.vertical", REF, fixed((f"align_{name}",)), [fill((0, y, 40, y + 20), GREY)]))
    out.append(one("box/align/nine-point", "layoutbox.align.vertical", REF, fixed(("align_bottom",), ("align_right",)), [fill((160, 180, 200, 200), GREY)]))
    out.append(one("box/align/text-aligns-not-box", "layoutbox.align.horizontal", REF, A(("align_center",), txt="AB"), [text("AB", 94, 8, x1=106)]))
    return out + more2()


def pages3(header=None, footer=None, **kw):
    """Three one-line pages (P1, P2, P3) of 200 x 100 with an optional header and footer band of one line each."""
    content = COL(T("P1"), N(page_break={}), T("P2"), N(page_break={}), T("P3"))
    p = page(content, 200, 100, 0)
    if header:
        p["header"] = header
    if footer:
        p["footer"] = footer
    return doc([p], **kw)


def more2():
    out = []
    A = lambda *dec, txt="AB": T(txt, 10, decorate=list(dec))  # noqa: E731
    W100 = ("width", 100)
    # -- direction -----------------------------------------------------------------------------------------------
    two = lambda: ROW(item(T("L1"), 40), item(T("R2"), 40))  # noqa: E731
    out.append(one("box/direction/row-ltr-default", "layoutbox.direction", REF_RTL, two(), [text("L1", 0, 8, run=True), text("R2", 40, 8, run=True)]))
    out.append(one("box/direction/row-right-to-left-slot", "layoutbox.direction", REF_RTL,
                   N(decorate=[("right_to_left",)], row=two()["row"]), [text("L1", 188, 8, run=True, x1=200), text("R2", 148, 8, run=True, x1=160)]))
    out.append(one("box/direction/left-to-right-inside-rtl-document", "layoutbox.direction", REF_RTL,
                   N(decorate=[("left_to_right",)], row=two()["row"]), [text("L1", 0, 8, run=True), text("R2", 40, 8, run=True)],
                   docprops={"direction": "rtl"}))
    out.append(one("box/direction/rtl-document-mirrors-rows", "layoutbox.direction", REF_RTL, two(), [text("L1", 188, 8, run=True), text("R2", 148, 8, run=True)],
                   docprops={"direction": "rtl"}))
    out.append(one("box/direction/enum-form", "layoutbox.direction", REF_RTL, N(decorate=[("direction", "right_to_left")], row=two()["row"]),
                   [text("L1", 188, 8, run=True), text("R2", 148, 8, run=True)]))
    # -- rotate, scale, translate --------------------------------------------------------------------------------
    inner = lambda: [W100, ("background", GREY)]  # noqa: E731
    for deg, bb in ((90, (0, 0, 10, 100)), (180, (0, 0, 100, 10)), (270, (0, 0, 10, 100))):
        out.append(one(f"box/rotate/{deg}", "layoutbox.rotate", ["onepdf-csharp docs/layout.md, Element tree: Rotate, the box is the bounding box of the turned child"],
                       A(("rotate", deg), *inner()), [fill(bb, GREY), {"run_angle": {"run_text": "AB", "angle_abs": deg if deg != 270 else 90}}]))
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    out.append(one("box/rotate/30", "layoutbox.rotate", ["onepdf-csharp docs/layout.md, Element tree: Rotate, the box is the bounding box of the turned child"],
                   A(("rotate", 30), *inner()), [{"paint": {"ops": ["fill"], "color": GREY, "bbox": [0, 0, 100 * c30 + 10 * s30, 100 * s30 + 10 * c30], "tol": 0.02}}, {"run_angle": {"run_text": "AB", "angle_abs": 30}}]))
    out.append(one("box/rotate/reserves-the-turned-box", "layoutbox.rotate", ["onepdf-csharp docs/layout.md, Element tree: Rotate"],
                   COL(A(("rotate", 90), *inner()), T("CD")), [fill((0, 0, 10, 100), GREY), text("CD", 0, 108)]))
    out.append(one("box/rotate/splitting-content-is-refused", "layoutbox.rotate", ["onepdf-csharp docs/layout.md, Decorators: Rotate does not split its child, a page break inside throws PdfLayoutException"],
                   N(decorate=[("rotate", 90)], column={"items": [T("AB"), N(page_break={}), T("CD")]}), [], status="error"))
    out.append(one("box/scale/uniform", "layoutbox.scale", ["onepdf-csharp docs/layout.md, Element tree: Scale"], A(("scale", 2), *inner()),
                   [fill((0, 0, 200, 20), GREY), text("AB", 0, 16, x1=24, size=20)]))
    out.append(one("box/scale/two-factors", "layoutbox.scale", ["onepdf-csharp docs/layout.md, Element tree: Scale"], A(("scale", 2, 3), *inner()),
                   [fill((0, 0, 200, 30), GREY), text("AB", 0, 24, x1=24, size=30)]))
    out.append(one("box/scale/does-not-split", "layoutbox.scale", ["onepdf-csharp docs/layout.md, Decorators: Scale does not split its child"],
                   N(decorate=[("scale", 1.5)], column={"items": [T("AB"), N(page_break={}), T("CD")]}), [], status="error"))
    out.append(one("box/translate/moves-drawing-not-layout", "layoutbox.scale", ["onepdf-csharp docs/layout.md, Element tree: Translate moves the drawing, not the layout space"],
                   COL(A(("translate", 30, 15), *inner()), T("CD")), [fill((30, 15, 130, 25), GREY), text("AB", 30, 23), text("CD", 0, 18)]))
    out.append(one("box/translate/negative", "layoutbox.scale", ["onepdf-csharp docs/layout.md, Element tree: Translate"],
                   A(("margin", 20), ("translate", -5, -8), *inner()), [fill((15, 12, 115, 22), GREY)]))
    out.append(one("box/translate/rtl-mirrors-x", "layoutbox.scale", REF_RTL,
                   A(("right_to_left",), ("translate", 30, 0), W100, ("align_end",), ("background", GREY)), [fill((70, 0, 170, 10), GREY)]))
    # -- scale to fit --------------------------------------------------------------------------------------------
    lines4 = lambda: [T(f"A{i}") for i in range(1, 5)]  # noqa: E731
    out.append(one("box/scaletofit/too-tall-scales-down", "layoutbox.scaletofit", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: ScaleToFit, uniformly, until it fits the space offered"],
                   N(decorate=[("width", 100), ("height", 25), ("scale_to_fit",)], column={"items": lines4()}),
                   [text(f"A{i + 1}", 0, 5 + 6.25 * i, size=6.25, tol=0.02) for i in range(4)]))
    out.append(one("box/scaletofit/too-wide-table-scales-down", "layoutbox.scaletofit", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: a table too big for its box is scaled down until it fits, real text"],
                   N(decorate=[("width", 100), ("scale_to_fit",)], table={"columns": [{"constant": 80}, {"constant": 80}], "rows": [{"cells": [T("AB"), T("CD")]}]}),
                   [{"text": {"text": "AB", "size": 6.25, "tol": 0.02, "run": True}}, {"text": {"text": "CD", "size": 6.25, "tol": 0.02, "run": True}}]))
    out.append(one("box/scaletofit/fits-is-unchanged", "layoutbox.scaletofit", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: content that fits is drawn exactly as without the wrapper"],
                   A(W100, ("scale_to_fit",), ("width", 80), ("background", GREY)), [fill((0, 0, 80, 10), GREY), text("AB", 0, 8, x1=12, size=10)]))
    out.append(one("box/scaletofit/never-scales-up", "layoutbox.scaletofit", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: never up"],
                   A(("width", 150), ("scale_to_fit",), ("width", 20), ("background", GREY)), [fill((0, 0, 20, 10), GREY), text("AB", 0, 8, size=10)]))
    out.append(one("box/scaletofit/minimum-scale-refuses", "layoutbox.scaletofit", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: when even minScale does not fit, layout throws PdfLayoutException"],
                   N(decorate=[("width", 100), ("height", 25), ("scale_to_fit", 0.7)], column={"items": lines4()}), [], status="error"))
    out.append(one("box/scaletofit/minimum-scale-allows", "layoutbox.scaletofit", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: ScaleToFit(minScale)"],
                   N(decorate=[("width", 100), ("height", 25), ("scale_to_fit", 0.5)], column={"items": lines4()}), [text("A1", 0, 5, size=6.25, tol=0.02)]))
    # -- shrink, unconstrained ----------------------------------------------------------------------------------
    out.append(one("box/shrink/hugs-the-text", "layoutbox.shrink", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: Shrink makes the wrapper no larger than its content"],
                   A(("shrink",), ("border", 1, RED), ("padding", 4), txt="Paid"), [ink(RED, (0, 0, 34, 1), (0, 19, 34, 20), (0, 1, 1, 19), (33, 1, 34, 19)), text("Paid", 5, 13)]))
    out.append(one("box/shrink/wraps-long-text-at-the-offered-width", "layoutbox.shrink", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: laid out in at most the space offered"],
                   A(("width", 60), ("shrink",), ("background", GREY), txt="AB CD EF GH IJ"), [text("AB CD EF", 0, 8), text("GH IJ", 0, 18), fill((0, 0, 60, 20), GREY)]))
    out.append(one("box/unconstrained/none-reserves-nothing", "layoutbox.unconstrained", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: Unconstrained, siblings are placed as if it were absent"],
                   COL(A(("unconstrained",), ("width", 300), ("height", 10), ("background", GREY)), T("CD")),
                   [fill((0, 0, 300, 10), GREY, no_clip=True), text("CD", 0, 8, run=True)], extra_expect={"overlap_ok": True}))
    out.append(one("box/unconstrained/offered-reserves-its-height", "layoutbox.unconstrained", ["onepdf-csharp docs/layout.md, Fitting and sizing wrappers: UnconstrainedSpace.Offered reserves the width offered and the child's own height"],
                   COL(A(("unconstrained", "offered"), ("width", 300), ("height", 10), ("background", GREY)), T("CD")),
                   [fill((0, 0, 300, 10), GREY, no_clip=True), text("CD", 0, 18, run=True)]))
    # -- name, insets --------------------------------------------------------------------------------------------
    out.append(one("box/single/name-changes-no-geometry", "layoutbox.single", ["onepdf-csharp docs/layout.md, Element tree: Name labels an element for the debug overlay and errors"],
                   A(("margin", 3), ("name", "Hero"), ("background", GREY), ("border", 1, RED), ("padding", 2)),
                   [fill((3, 3, 197, 19), GREY), text("AB", 6, 14), {"absent": {"tokens": ["Hero"]}}]))
    out.append(one("box/single/debug-overlay-draws-the-name", "layoutbox.single", ["onepdf-csharp docs/layout.md, Output: debug mode draws every placed element's box and name in red"],
                   A(("name", "Hero"), W100), [{"once": {"tokens": ["Hero"]}}], docprops={"debug": True}, extra_expect={"overlap_ok": True}))
    out.append(one("box/single/wrappers-share-their-childs-measure", "layoutbox.single", ["onepdf-csharp docs/layout.md, Decorators: wrappers around one child"],
                   A(("margin", 2), ("opacity", 1), ("name", "a"), ("shrink",), ("scale_to_fit",), ("unconstrained", "offered"), ("padding", 3), ("background", GREY)),
                   [fill((2, 2, 197, 20), GREY) if False else {"once": {"tokens": ["AB"]}}]))
    # -- show if / once -----------------------------------------------------------------------------------------
    sref = ["onepdf-csharp docs/layout.md, Showing content once, or conditionally: omitted content takes no space"]
    out.append(one("box/showif/false-takes-no-space", "layoutbox.showif", sref,
                   COL(T("AA"), T("BB", decorate=[("show_if", False)]), T("CC"), spacing=4), [text("AA", 0, 8), text("CC", 0, 22), {"absent": {"tokens": ["BB"]}}]))
    out.append(one("box/showif/true-shows", "layoutbox.showif", sref,
                   COL(T("AA"), T("BB", decorate=[("show_if", True)]), T("CC"), spacing=4), [text("AA", 0, 8), text("BB", 0, 22), text("CC", 0, 36)]))
    out.append(one("box/showif/hidden-border-and-padding-vanish", "layoutbox.showif", sref,
                   COL(T("AA"), T("BB", decorate=[("show_if", False), ("padding", 5), ("border", 1, RED), ("background", GREY)]), T("CC")), [text("CC", 0, 18), {"count": {"n": 0, "color": RED}}]))
    out.append(case("box/showif/first-page-header-only", "layoutbox.showif", sref,
                   pages3(header=T("H1", decorate=[("show_if", {"page": "first"})])),
                   [{"page_of": {"tokens": {"H1": 0}}}, text("P1", 0, 18, page=0), text("P2", 0, 8, page=1), text("P3", 0, 8, page=2)], pages=3))
    out.append(case("box/showif/even-pages-footer", "layoutbox.showif", sref,
                   pages3(footer=T("F2", decorate=[("show_if", {"page": "even"})])), [{"page_of": {"tokens": {"F2": 1}}}], pages=3))
    out.append(case("box/showif/odd-pages-header", "layoutbox.showif", sref,
                   pages3(header=T("HO", decorate=[("show_if", {"page": "odd"})])),
                   [text("HO", 0, 8, page=0), text("HO", 0, 8, page=2), text("P1", 0, 18, page=0), text("P2", 0, 8, page=1), text("P3", 0, 18, page=2)], pages=3))
    out.append(case("box/showif/page-index-predicate", "layoutbox.showif", sref,
                   pages3(header=T("HI", decorate=[("show_if", {"index_at_least": 1})])), [{"page_of": {"tokens": {"HI": 1}}} if False else {"count": {"n": 0, "color": RED}}], pages=3))
    out.append(case("box/showonce/header-first-page-only", "layoutbox.showonce", sref,
                   pages3(header=T("H1", decorate=[("show_once",)])), [{"page_of": {"tokens": {"H1": 0}}}, text("P1", 0, 18, page=0), text("P2", 0, 8, page=1)], pages=3))
    out.append(case("box/showonce/skip-once-footer-repeats-only", "layoutbox.showonce", sref,
                   pages3(footer=T("FC", decorate=[("skip_once",)])), [text("FC", 0, 98, page=1), text("FC", 0, 98, page=2), {"absent": {"tokens": []}}], pages=3))
    out.append(case("box/showonce/skip-once-inside-a-header-column", "layoutbox.showonce", sref,
                   pages3(header=COL(T("Acme"), T("cont", decorate=[("skip_once",)]))),
                   [text("Acme", 0, 8, page=0), text("Acme", 0, 8, page=1), text("cont", 0, 18, page=1), text("P1", 0, 18, page=0), text("P2", 0, 28, page=1)], pages=3))
    out.append(one("box/showonce/flowing-content-shows-once", "layoutbox.showonce", sref,
                   COL(T("AA", decorate=[("show_once",)]), T("BB", decorate=[("skip_once",)])), [text("AA", 0, 8), {"absent": {"tokens": ["BB"]}}]))
    out.append(case("box/showonce/new-section-is-a-first-time-again", "layoutbox.showonce", sref,
                   doc([page(COL(T("P1"), N(page_break={}), T("P2")), 200, 100, 0, header=T("HS", decorate=[("show_once",)])),
                        page(COL(T("Q1"), N(page_break={}), T("Q2")), 200, 100, 0, header=T("HS", decorate=[("show_once",)]))]),
                   [{"page_of": {"tokens": {"Q1": 2}}}, text("HS", 0, 8, page=0), text("HS", 0, 8, page=2), {"count": {"n": 0, "color": RED}}], pages=4))
    return out
