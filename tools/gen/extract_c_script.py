"""Right-to-left and vertical text: logical order out of positions, base direction, vertical writing."""

from __future__ import annotations

from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, char_font, Doc, R_9_10
from .extract_expect import Bk, Ln
from .extract_sim import CidFont, Content, SimpleFont, helvetica

R_BIDI = "docs/text-layout.md (Bidirectional text: lines are read in visual order and put into logical order by UAX #9); Unicode UAX #9"

HEB = "אבגדהוזחטיכלמנסעפצקרשתםןךףץ"
ARB = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"
LAT = "abcdefghijklmnopqrstuvwxyz0123456789"


def is_rtl_char(ch):
    return 0x0590 <= ord(ch) <= 0x08FF


def visual_layout(words, para_rtl):
    """Visual left-to-right order of the tokens of a line (UAX #9 reduced to words and spaces): words is a list of
    (text, rtl) in logical order. Returns tokens ('sp', index of the word before it) or ('w', word index, character
    indices left to right)."""
    toks = []
    for i, (t, r) in enumerate(words):
        if i:
            toks.append(["sp", i - 1, None])
        toks.append(["w", i, r])
    for k, t in enumerate(toks):
        if t[0] == "sp":
            a, b = toks[k - 1][2], toks[k + 1][2]
            t[2] = a if a == b else para_rtl
    runs = []
    for t in toks:
        if runs and runs[-1][0] == t[2]:
            runs[-1][1].append(t)
        else:
            runs.append((t[2], [t]))
    if para_rtl:
        runs.reverse()
    out = []
    for r, ts in runs:
        for kind, i, rr in (list(reversed(ts)) if r else ts):
            if kind == "sp":
                out.append(("sp", i, None))
            else:
                n = len(words[i][0])
                out.append(("w", i, list(range(n - 1, -1, -1)) if rr else list(range(n))))
    return out


def place(c, font, size, y, x_left, words, para_rtl, visual_stream=False):
    """Show a line glyph by glyph at the places the layout gives, in logical order or in left-to-right order; returns the
    glyph indices of each word in logical character order."""
    logical = []
    for i, (t, r) in enumerate(words):
        if i:
            logical.append({"kind": "sp", "i": i - 1, "text": " "})
        for k, ch in enumerate(t):
            logical.append({"kind": "w", "i": i, "k": k, "text": ch})
    x = x_left
    for kind, i, chars in visual_layout(words, para_rtl):
        if kind == "sp":
            it = next(t for t in logical if t["kind"] == "sp" and t["i"] == i)
            it["x"] = x
            x += 0.25 * size
        else:
            for k in chars:
                it = next(t for t in logical if t["kind"] == "w" and t["i"] == i and t["k"] == k)
                it["x"] = x
                x += 0.5 * size
    emit = sorted(logical, key=lambda t: t["x"]) if visual_stream else logical
    for it in emit:
        c.bt(); c.tf(font, size); c.Tm(1, 0, 0, 1, it["x"], y); c.Tj(it["text"]); c.et()
        it["g"] = len(c.glyphs) - 1
    lists = [[] for _ in words]
    for it in logical:
        if it["kind"] == "w":
            lists[it["i"]].append(it["g"])
    return lists


def rtl_line(c, font, size, y, x_left, text, para_rtl, visual_stream=False):
    words = [(w, any(is_rtl_char(ch) for ch in w)) for w in text.split(" ")]
    return Ln(place(c, font, size, y, x_left, words, para_rtl, visual_stream), direction="rtl" if para_rtl else "ltr")


def drop_indices(e):
    for b in e["blocks"]:
        for l in b["lines"]:
            for w in l["words"]:
                w.pop("glyphs", None)
    return e


def build():
    f_heb = char_font("HB", HEB + LAT)
    f_arb = char_font("AR", ARB + LAT)

    def rtl_case(cid, lines, font, rtl_flags, visual=False, rows=("order.rtl", "line", "word"), width=300):
        def f(c):
            c.blk = [Bk([rtl_line(c, font, 12, 170 - 17 * k, 20, t, r, visual) for k, (t, r) in enumerate(zip(lines, rtl_flags))])]
        pdf, c = one_page(f, box=(0, 0, width, 200))
        e = drop_indices(page_expect(c, c.blk, glyphs=False))
        add(cid, list(rows), [R_BIDI], pdf, {"page_count": 1, "pages": [e]})

    rtl_case("rtl/hebrew-logical-stream", ["שלום עולם"], f_heb, [True])
    rtl_case("rtl/hebrew-visual-stream", ["שלום עולם"], f_heb, [True], visual=True)
    rtl_case("rtl/ltr-line-quoting-hebrew", ["abc שלום def"], f_heb, [False])
    rtl_case("rtl/ltr-line-quoting-hebrew-visual-stream", ["abc שלום def"], f_heb, [False], visual=True)
    rtl_case("rtl/rtl-line-quoting-latin", ["שלום abc עולם"], f_heb, [True])
    rtl_case("rtl/number-in-hebrew", ["שלום 123 עולם"], f_heb, [True])
    rtl_case("rtl/hebrew-run-in-ltr-line", ["start שלום עולם טוב end"], f_heb, [False])
    rtl_case("rtl/arabic", ["مرحبا بالعالم"], f_arb, [True])
    rtl_case("rtl/arabic-visual-stream", ["مرحبا بالعالم"], f_arb, [True], visual=True)
    # a block of several lines: the direction is that of the majority of its words
    rtl_case("rtl/block-majority-rtl", ["שלום עולם טוב", "שלום abc עולם", "מה שלומך היום"], f_heb, [True, True, True])
    rtl_case("rtl/block-majority-ltr", ["abc שלום def", "ghi jkl mno", "pqr stu vwx"], f_heb, [False, False, False])

    # ---- vertical writing ------------------------------------------------------------------------------------------------
    chars = "日本語のテキスト抽出"
    table = {bytes([0, k + 1]): ch for k, ch in enumerate(dict.fromkeys(chars))}
    cv = CidFont("V", cmap="Identity-V", ordering="Identity", table=table, tounicode={int.from_bytes(k, "big"): v for k, v in table.items()}, base="KitMincho", dw=1000)

    def f(c):
        c.bt(); c.tf(cv, 12); c.Tm(1, 0, 0, 1, 250, 180)
        i0 = len(c.glyphs); c.Tj("日本語のテ"); i1 = len(c.glyphs); c.et()
        c.bt(); c.tf(cv, 12); c.Tm(1, 0, 0, 1, 233, 180); c.Tj("キスト抽出"); c.et()
        c.blk = [Bk([Ln([list(range(i0, i1))], vertical=True), Ln([list(range(i1, len(c.glyphs)))], vertical=True)])]
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    e = page_expect(c, c.blk)
    for b in e["blocks"]:
        for l in b["lines"]:
            l.pop("direction", None)
            l.pop("words", None)
    add("vertical/two-columns", ["order.vertical", "glyph", "line"], ["ISO 32000-2 9.7.4 (vertical writing: WMode 1, origin 1, the vertical advance); docs/text-layout.md (Reading direction: vertical columns run right to left)"], pdf,
        {"page_count": 1, "pages": [e]})

    # ideographs stacked by a horizontal producer: each glyph has its own horizontal matrix, stepping down the page
    chars2 = "日本語文字列"
    t2 = {32: " "}
    f2 = char_font("HZ", chars2, widths={})
    from .extract_sim import SimpleFont
    codes = {ch: 33 + k for k, ch in enumerate(dict.fromkeys(chars2))}
    f2 = SimpleFont("HZ", encoding="WinAnsiEncoding", table={v: k for k, v in codes.items()} | {32: " "}, tounicode={v: k for k, v in codes.items()}, widths={v: 1000 for v in codes.values()})

    def f(c):
        i = 0
        lines = []
        for col, text in enumerate(("日本語", "文字列")):
            i0 = len(c.glyphs)
            for k, ch in enumerate(text):
                c.bt(); c.tf(f2, 12); c.Tm(1, 0, 0, 1, 250 - col * 17, 180 - 12 * k); c.Tj(ch); c.et()
            lines.append(Ln([list(range(i0, len(c.glyphs)))]))
        c.blk = [Bk(lines)]
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    e = page_expect(c, c.blk, glyphs=False)
    for b in e["blocks"]:
        for l in b["lines"]:
            for k in ("direction", "words", "vertical", "bounds"):
                l.pop(k, None)
        b.pop("bounds", None)
    add("vertical/stacked-by-horizontal-producer", ["order.vertical", "line"], ["docs/text-layout.md (Reading direction: ideographs stacked by a horizontal producer are read downward, columns right to left)"], pdf,
        {"page_count": 1, "pages": [e]})
