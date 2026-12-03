"""Reading order: columns, rotated and skewed text, page boxes, tables."""

from __future__ import annotations

import math

from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, char_font, Doc, R_9_10
from .extract_expect import Bk, Ln
from .extract_sim import Content, helvetica, page_transform

H = helvetica()
R_BLOCKS = "docs/text-layout.md (Blocks: XY-cut on fragments)"

WORDS = ("the quick brown fox jumps over a lazy dog while seven small birds sing near an old stone wall "
         "and every child laughs at clouds that drift above quiet hills before night falls on the valley").split()


def sentence(seed: int, n_chars: int) -> list[str]:
    """Deterministic running text of about n_chars characters per line, as lines."""
    out, k = [], seed
    while True:
        line = ""
        while True:
            w = WORDS[k % len(WORDS)]
            k += 7
            if len(line) + len(w) + (1 if line else 0) > n_chars:
                break
            line += (" " if line else "") + w
        out.append(line)
        if len(out) >= 40:
            return out


def lines_of(seed: int, n_lines: int, n_chars: int) -> list[str]:
    return sentence(seed, n_chars)[:n_lines]


def interleaved(c: Content, cols: list, size, leading, y0):
    """Write the columns' lines row by row across the page, so content order is not reading order. cols is a list of
    (x, [lines]); returns the blocks, one per column."""
    from .extract_cases import emit_line
    rows = max(len(l) for _, l in cols)
    made = [[] for _ in cols]
    for r in range(rows):
        for k, (x, lines) in enumerate(cols):
            if r < len(lines):
                made[k].append(emit_line(c, x, y0 - r * leading, lines[r], H, size))
    return [Bk(m) for m in made]


def build():
    # ---- columns ------------------------------------------------------------------------------------------------
    def f(c):
        c.blk = interleaved(c, [(20, lines_of(0, 8, 32)), (260, lines_of(3, 8, 32))], 12, 15, 270)
    pdf, c = one_page(f, box=(0, 0, 480, 300))
    add("columns/two", ["order.columns", "block"], [R_BLOCKS + " (vertical cut at an empty stripe of 1.25 em)", "docs/extraction-json.md"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})

    def f(c):
        c.blk = interleaved(c, [(20, lines_of(0, 8, 28)), (230, lines_of(2, 8, 28)), (440, lines_of(5, 8, 28))], 12, 15, 270)
    pdf, c = one_page(f, box=(0, 0, 640, 300))
    add("columns/three", ["order.columns", "block"], [R_BLOCKS], pdf, {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})

    # paragraphs inside columns: each column's paragraphs are read before the next column
    def f(c):
        a1 = lines_of(0, 3, 24); a2 = lines_of(11, 3, 24); b1 = lines_of(4, 4, 24)
        left1 = Bk([emit_line(c, 20, 270 - 15 * k, t, H, 12) for k, t in enumerate(a1)])
        right1 = Bk([emit_line(c, 220, 270 - 15 * k, t, H, 12) for k, t in enumerate(b1)])
        left2 = Bk([emit_line(c, 20, 270 - 15 * 3 - 25 - 15 * k, t, H, 12) for k, t in enumerate(a2)])
        c.blk = [left1, left2, right1]
    pdf, c = one_page(f, box=(0, 0, 400, 300))
    add("columns/paragraphs-in-columns", ["order.columns", "block"], [R_BLOCKS + " (the vertical cut comes first; a region of columns is cut by paragraph gaps afterwards)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})

    # a full-width title and a full-width note around two columns
    def f(c):
        title = Bk([emit_line(c, 20, 280, "A Title Across The Whole Page Width", H, 18)])
        cols = interleaved(c, [(20, lines_of(0, 6, 32)), (260, lines_of(3, 6, 32))], 12, 15, 240)
        note = Bk([emit_line(c, 20, 100, "A note under both columns that spans the full width", H, 10)])
        c.blk = [title] + cols + [note]
    pdf, c = one_page(f, box=(0, 0, 480, 300))
    add("columns/title-and-note", ["order.columns", "block"], [R_BLOCKS + " (a full-width title is separated by the horizontal cut)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})

    # narrow gutter: no 1.25 em stripe; an empty stripe of 0.9 em through 12 lines, each column at least 12 em wide
    def f(c):
        size = 10
        l1 = lines_of(0, 12, 28); l2 = lines_of(9, 12, 28)
        # fix the column width: pad every line's start so the second column begins 0.9 em after the first one's longest line
        w = max(len(t) for t in l1) * 5
        c.blk = interleaved(c, [(20, l1), (20 + w + 9, l2)], size, 12.5, 270)
    pdf, c = one_page(f, box=(0, 0, 400, 300))
    add("columns/narrow-gutter", ["order.columns", "block"], ["docs/text-layout.md (Blocks, narrow gutters: an empty stripe of at least 0.5 em through at least 10 lines, five lines and 12 em per column)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})

    # a gutter crossed by a few glyphs: 34 lines per column, a stray character reaches into the gutter on two lines
    def f(c):
        size = 10
        l1 = lines_of(0, 34, 28); l2 = lines_of(9, 34, 28)
        w = max(len(t) for t in l1) * 5
        x2 = 20 + w + 9
        made = [[], []]
        for r in range(34):
            made[0].append(emit_line(c, 20, 395 - r * 11.5, l1[r], H, size))
            made[1].append(emit_line(c, x2, 395 - r * 11.5, l2[r], H, size))
        c.blk = [Bk(made[0]), Bk(made[1])]
        # a mark in the gutter on two lines (a footnote sign set between the columns)
        c.bt(); c.tf(H, size); c.Td(20 + w + 2, 395 - 5 * 11.5); c.Tj("*"); c.et()
        c.bt(); c.tf(H, size); c.Td(20 + w + 2, 395 - 20 * 11.5); c.Tj("*"); c.et()
    pdf, c = one_page(f, box=(0, 0, 400, 420))
    # the two marks are glyphs of their own in the gutter: where they land is not judged, the order of the columns is
    l1 = lines_of(0, 34, 28); l2 = lines_of(9, 34, 28)
    add("columns/gutter-crossed-by-marks", ["order.columns", "block"], ["docs/text-layout.md (Blocks: a gutter crossed by a few glyphs is still a column cut, glyphs inside the stripe stay with the text before them on their line)"], pdf,
        {"page_count": 1, "pages": [{"width": 400, "height": 420, "in_order": [l1[0], l1[10], l1[33], l2[0], l2[10], l2[33]]}]})

    # the first column goes on below the second one's end
    def f(c):
        size = 12
        top1 = lines_of(0, 5, 24); top2 = lines_of(6, 3, 24); more = lines_of(12, 4, 24)
        a = Bk([emit_line(c, 20, 270 - 15 * k, t, H, size) for k, t in enumerate(top1)])
        b = Bk([emit_line(c, 220, 270 - 15 * k, t, H, size) for k, t in enumerate(top2)])
        y = 270 - 15 * 4 - 15 - 6
        m = Bk([emit_line(c, 20, y - 15 * k, t, H, size) for k, t in enumerate(more)])
        # the column's text goes on in reading order: the first column in full, then the second
        c.blk = [a, m, b]
    pdf, c = one_page(f, box=(0, 0, 400, 300))
    add("columns/first-continues-below-second", ["order.columns", "block"], ["docs/text-layout.md (Column continuation: a band with no gutter of its own stays with the two columns above)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})

    # ---- rotated pages, boxes and skew ---------------------------------------------------------------------------------
    def body(c):
        a = para(c, 30, 160, ["Rotation keeps", "the words intact"], H, 12, leading=15)
        b = para(c, 30, 160 - 15 - 25, ["Second paragraph", "also two lines"], H, 12, leading=15)
        c.blk = [a, b]
    for rot in (0, 90, 180, 270):
        c = Content([0, 0, 300, 200], rotate=rot)
        body(c)
        d = Doc(); d.page(c, mediabox=[0, 0, 300, 200]); pdf = d.finish()
        add(f"rotated/page-rotate-{rot}", ["order.rotated", "glyph", "block"], ["ISO 32000-2 7.7.3.3 (/Rotate; page space is the page as a viewer shows it); docs/extraction-json.md (upright page space)"], pdf,
            {"page_count": 1, "pages": [page_expect(c, c.blk)]}, witness={"words": "all"})

    # the page is turned and the text is turned back: upright text on a rotated page
    for rot in (90, 270):
        c = Content([0, 0, 300, 200], rotate=rot)
        w, h = c.size
        # upright lines in the displayed page: a content matrix that undoes the page rotation
        P = c.P
        inv = [P[3], -P[1], -P[2], P[0], 0, 0]            # rotation matrices: transpose is the inverse
        det = P[0] * P[3] - P[1] * P[2]
        inv = [P[3] / det, -P[1] / det, -P[2] / det, P[0] / det, 0, 0]
        ex = -(P[4] * inv[0] + P[5] * inv[2]); ey = -(P[4] * inv[1] + P[5] * inv[3])
        inv[4], inv[5] = ex, ey
        c.q(); c.cm(*inv)
        a = para(c, 30, 160, ["Upright on a turned", "page of text"], H, 12, leading=15)
        c.Q()
        c.blk = [a]
        d = Doc(); d.page(c, mediabox=[0, 0, 300, 200]); pdf = d.finish()
        add(f"rotated/compensated-{rot}", ["order.rotated", "glyph", "block"], ["ISO 32000-2 7.7.3.3 (/Rotate)"], pdf,
            {"page_count": 1, "pages": [page_expect(c, c.blk)]}, witness={"words": "all"})

    # a crop box: coordinates are relative to the box, and text outside it is off the page
    c = Content([50, 40, 350, 260])
    c.blk = [para(c, 60, 200, ["Inside the crop box", "second line inside"], H, 12, leading=15)]
    out = para(c, 360, 150, ["outside to the right"], H, 12)
    out2 = para(c, 100, 20, ["below the crop box"], H, 12)
    d = Doc(); d.page(c, mediabox=[0, 0, 400, 300], cropbox=[50, 40, 350, 260]); pdf = d.finish()
    add("rotated/crop-box-origin", ["order.rotated", "glyph", "option.clipped"], ["ISO 32000-2 14.11.2 (page boundaries: the crop box is the page); docs/text-layout.md (glyphs more than 1 pt outside the page are dropped)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk)]})

    # a slightly turned text layer (a scan placed with a skew): lines stay lines
    th = math.radians(1.0)
    cs, sn = math.cos(th), math.sin(th)
    def f(c):
        lines1 = ["Skewed text layer over", "a scanned page image", "keeps its lines whole"]
        lines2 = ["Second paragraph of", "the same skewed page"]
        def put(x, y, t):
            c.bt(); c.tf(H, 12)
            c.Tm(cs, sn, -sn, cs, x, y)
            i0 = len(c.glyphs)
            c.Tj(t)
            c.et()
            words, cur = [], []
            for i in range(i0, len(c.glyphs)):
                if c.glyphs[i].text == " ":
                    if cur: words.append(cur)
                    cur = []
                else:
                    cur.append(i)
            words.append(cur)
            return Ln(words)
        def at(x, y, k, lead):
            # a point `k` lines down a baseline turned by th
            return x + k * lead * sn, y - k * lead * cs
        b1 = Bk([put(*at(40, 250, k, 15), t) for k, t in enumerate(lines1)])
        b2 = Bk([put(*at(40, 250 - 3 * 15 - 20, k, 15), t) for k, t in enumerate(lines2)])
        c.blk = [b1, b2]
    pdf, c = one_page(f, box=(0, 0, 300, 300))
    add("rotated/skewed-lines", ["order.rotated", "line", "block"], ["docs/text-layout.md (Skewed pages: a class turned by the median glyph angle is laid out in its own frame; lines whose angles differ by a few tenths of a degree stay whole)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False, geometry=False)]})

    # ---- tables -----------------------------------------------------------------------------------------------------------
    def f(c):
        rows = [["Name", "Qty", "Price"], ["Apples", "12", "3.40"], ["Pears", "7", "2.95"], ["Plums", "20", "5.10"]]
        xs = [20, 110, 190]
        lns = []
        for r, row in enumerate(rows):
            y = 170 - 15 * r
            i0 = len(c.glyphs)
            words = []
            for x, cell in zip(xs, row):
                j0 = len(c.glyphs)
                c.line(x, y, cell, H, 12)
                words.append(list(range(j0, len(c.glyphs))))
            lns.append(Ln(words, cells=[0, 1, 2]))
        c.blk = [Bk(lns, table=True)]
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    add("tables/grid", ["tables", "block", "line"], ["docs/text-layout.md (Blocks, step 2: at least 3 rows, 60% of them with fragments in more than one column, median fragment at most 10 em; cells are separated by a tab)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})

    # cells with several words: CellStarts names the word that starts each cell
    def f(c):
        rows = [["New York", "United States", "8.3"], ["Los Angeles", "United States", "3.9"], ["Buenos Aires", "Argentina", "3.1"], ["Rio de Janeiro", "Brazil", "6.7"]]
        xs = [20, 130, 240]
        lns = []
        for r, row in enumerate(rows):
            y = 170 - 15 * r
            words, cells = [], []
            for x, cell in zip(xs, row):
                cells.append(len(words))
                i0 = len(c.glyphs)
                c.line(x, y, cell, H, 12)
                cur = []
                for i in range(i0, len(c.glyphs)):
                    if c.glyphs[i].text == " ":
                        words.append(cur); cur = []
                    else:
                        cur.append(i)
                words.append(cur)
            lns.append(Ln(words, cells=cells))
        c.blk = [Bk(lns, table=True)]
    pdf, c = one_page(f, box=(0, 0, 360, 200))
    add("tables/multi-word-cells", ["tables", "block", "line"], ["docs/text-layout.md (cells: the first word of each fragment after the first starts a cell; the line's text separates cells by a tab)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]}, witness={"words": "all"})
