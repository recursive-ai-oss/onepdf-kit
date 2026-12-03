"""Plain-text modes, the JSON form, and analysis of glyphs a caller supplies."""

from __future__ import annotations

from statistics import median

from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, char_font, Doc, R_9_10
from .extract_expect import Bk, Ln, processed, reading_text, structure
from .extract_sim import Content, helvetica

H = helvetica()
R_MODES = "docs/text-layout.md (Plain text modes)"


def layout_text(lines, size):
    """The Layout mode of docs/text-layout.md: lines by baseline, words on a grid of 0.5 * the glyph size, at least one
    blank after the previous word, a gap over 1.6 line pitches (the median distance between baselines) adds blank lines."""
    ys = [y for y, _ in lines]
    left = min(x for _, ws in lines for x, _ in ws)
    cell = 0.5 * size
    gaps = [a - b for a, b in zip(ys, ys[1:])]
    pitch = median(gaps) if gaps else size
    out = []
    for k, (y, ws) in enumerate(lines):
        if k and gaps[k - 1] > 1.6 * pitch:
            out += [""] * min(3, int(round(gaps[k - 1] / pitch)) - 1)
        row = ""
        for x, w in ws:
            col = int(round((x - left) / cell))
            col = max(col, len(row) + (1 if row else 0))
            row = row.ljust(col) + w
        out.append(row)
    return "\n".join(out)


def build():
    # ---- layout mode -------------------------------------------------------------------------------------------------------
    rows = [(180, [(20, "Name"), (140, "Qty"), (200, "Price")]), (165, [(20, "Apples"), (140, "12"), (200, "3.40")]),
            (150, [(20, "Pears"), (140, "7"), (200, "2.95")]), (135, [(44, "indented by four cells")]), (120, [(20, "back at the margin")])]

    def f(c):
        for y, ws in rows:
            for x, w in ws:
                c.line(x, y, w, H, 12)
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    lay = layout_text(rows, 12)
    add("modes/layout-grid", ["mode.layout"], [R_MODES + " (Layout: words on a grid whose cell is 0.5 times the median glyph size; column = round((x - left margin) / cell))"], pdf,
        {"page_count": 1, "pages": [{}], "texts": [{"layout": lay}]}, args={"texts": ["layout"]}, witness={"layout": True})
    add("modes/option-mode-layout", ["mode.layout"], [R_MODES + " (PdfPageText.Text is the text of the mode in the options)"], pdf,
        {"page_count": 1, "pages": [{"page_text": lay}]}, args=opt_args({"mode": "layout"}))

    # blank lines: baselines 15 apart, then a gap of two pitches and one of four
    rows2 = [(180, [(20, "first line")]), (165, [(20, "second line")]), (150, [(20, "third line")]), (135, [(20, "fourth line")]),
             (105, [(20, "after two pitches")]), (45, [(20, "after four pitches")])]

    def f(c):
        for y, ws in rows2:
            for x, w in ws:
                c.line(x, y, w, H, 12)
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    add("modes/layout-blank-lines", ["mode.layout"], [R_MODES + " (Layout: a gap between baselines over 1.6 line pitches adds up to 3 blank lines)"], pdf,
        {"page_count": 1, "pages": [{}], "texts": [{"layout": layout_text(rows2, 12)}]}, args={"texts": ["layout"]})

    # ---- content order -------------------------------------------------------------------------------------------------------
    def f(c):
        c.line(20, 150, "Hello", H, 12)
        c.line(53.6, 150, "world", H, 12)           # a 0.3 em gap, no space glyph: a space is inserted
        c.line(20, 135, "next", H, 12)              # the baseline moves by more than half an em: a new line
        c.line(44.6, 135, "close", H, 12)            # a 0.05 em gap: no space
        c.line(20, 135, "back", H, 12)               # the position jumps back by more than 3 em: a new line
        c.line(46, 138, "raised", H, 12)             # a 0.17 em gap and a baseline 0.25 em higher: the same line, a space
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    exp = "Hello world\nnextclose\nback raised"
    add("modes/content-lines-and-spaces", ["mode.content"], [R_MODES + " (ContentOrder: a new line when the baseline changes by more than 0.5 em or the position jumps back by more than 3 em; a space for a gap over the word-gap threshold)"], pdf,
        {"page_count": 1, "pages": [{}], "texts": [{"content": exp}]}, args={"texts": ["content"]})
    add("modes/option-mode-content", ["mode.content"], [R_MODES], pdf, {"page_count": 1, "pages": [{"page_text": exp}]}, args=opt_args({"mode": "content"}))
    def f(c):
        c.blk = [para(c, 20, 170, ["First paragraph", "of two lines"], H, 12, leading=15), para(c, 20, 170 - 15 - 25, ["Second paragraph"], H, 12)]
    pdf, c = one_page(f)
    rt = reading_text(structure(c.glyphs, c.blk, {}, c.size))
    add("modes/option-mode-reading", ["mode.reading"], [R_MODES + " (ReadingOrder: blocks separated by a blank line, lines by a line feed)"], pdf, {"page_count": 1, "pages": [{"page_text": rt}]}, args=opt_args({"mode": "reading"}))
    add("modes/option-mode-default-is-reading", ["mode.reading"], [R_MODES + " (ReadingOrder is the default)"], pdf, {"page_count": 1, "pages": [{"page_text": rt}]})

    # ---- the JSON form -----------------------------------------------------------------------------------------------------------
    def f(c):
        c.line(10.0625, 150, "Quote \" slash \\ \u00e9 \u00fc", H, 12)       # 10.0625 is an exact tie at three decimals: ties to even
        c.line(-0.0004, 120, "zero", H, 12)                                 # a negative value that rounds to zero is written 0
        c.line(30.1875, 90.5, "x.5", H, 12.25)
        c.blk = []
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    exp = {"page_count": 1, "pages": [{"glyphs": glyph_list(c), "glyph_count": len(c.glyphs)}]}
    add("json/compact", ["json", "page"], ["docs/extraction-json.md (Numbers: three decimals, ties to even, no exponent, no trailing zeros, negative zero written 0; Encoding: UTF-8, escapes only where JSON requires them; member order)"], pdf,
        dict(exp, json_form={"indented": False}), args={"raw": True})
    add("json/indented", ["json"], ["docs/extraction-json.md (Indented output has the same members and values)"], pdf,
        dict(exp, json_form={"indented": True}), args={"raw": True, "json": {"indented": True}})
    e2 = {"page_count": 1, "pages": [{"json_glyph_count": 0}], "json_form": {"indented": False}}
    add("json/no-glyphs", ["json"], ["docs/extraction-json.md (the glyph array is omitted when the writer is asked not to include glyphs; words still name glyph indices)"], pdf,
        e2, args={"raw": True, "json": {"includeGlyphs": False}})
    add("json/no-glyphs-indented", ["json"], ["docs/extraction-json.md"], pdf, dict(e2, json_form={"indented": True}), args={"raw": True, "json": {"includeGlyphs": False, "indented": True}})

    # ---- Analyze: glyphs from a caller ---------------------------------------------------------------------------------------------
    def glyph_args(c):
        grp = {}
        out = []
        for g in c.glyphs:
            grp.setdefault(g.font.key, len(grp))
            d = {"text": g.text, "matrix": [float(v) for v in g.matrix], "advance": g.advance, "vertical": g.vertical, "renderMode": g.mode,
                 "visible": g.visible, "clipped": g.clipped, "fillColor": g.color, "mcid": g.mcid, "fontId": grp[g.font.key], "font": g.font.name_out,
                 "actualTextSpan": g.span}
            if g.actual is not None:
                d["actualText"] = g.actual
            out.append(d)
        return {"index": 0, "width": c.size[0], "height": c.size[1], "glyphs": out}

    def f(c):
        a = para(c, 20, 170, ["Analysis of glyphs", "a caller supplies"], H, 12, leading=15)
        b = para(c, 20, 170 - 15 - 25, ["Second paragraph here", "with two lines"], H, 12, leading=15)
        c.blk = [a, b]
    pdf, c = one_page(f)
    add("analyze/two-paragraphs", ["analyze", "block", "word"], ["docs/text-layout.md (Input: a producer supplies glyphs in content order in upright page space); PdfTextExtractor.Analyze gives the same words, lines and blocks as extraction"], None,
        {"page_count": 1, "pages": [page_expect(c, c.blk)]}, args={"via": "analyze", "page": glyph_args(c)}, requires=["extract:analyze"])

    lig = char_font("L", "a \ufb01\ufb02 xyz")

    def f(c):
        c.q(); c.clip_rect(0, 100, 300, 100)
        c.bt(); c.tf(H, 12); c.Td(20, 170)
        c.bmc("Span", {}, actual="REPLACED"); c.Tj("abc"); c.emc()
        c.Tj(" ")
        c.tf(lig, 12); c.Tj(bytes([34, 35]))
        c.et()
        c.line(20, 60, "clipped away", H, 12)
        c.Q()
    pdf, c = one_page(f)
    w1 = Bk([Ln([[0, 1, 2], [4, 5]])])
    w2 = Bk([Ln([list(range(6, 13)), list(range(14, 18))])])
    for name, opts, blocks in (("default", {}, [w1]), ("kept", {"includeClippedAndOffPage": True}, [w1, w2])):
        e = page_expect(c, blocks, opts, glyphs=True)
        for b in e["blocks"]:
            for l in b["lines"]:
                for w in l["words"]:
                    w["glyph_set"] = sorted(w.pop("glyphs"))
        e["glyphs"] = [{k: v for k, v in g.items() if k not in ("advance", "bounds", "matrix")} if g["text"] in ("REPLACED", "") and False else g for g in e["glyphs"]]
        for g in e["glyphs"]:
            if g["text"] == "REPLACED":
                g.pop("advance"); g.pop("bounds")
            if g["text"] == "" :
                for k in ("matrix", "advance", "bounds"):
                    g.pop(k)
        add(f"analyze/clean-up-{name}", ["analyze", "glyph", "actualtext", "option.ligatures", "option.clipped"], ["docs/text-layout.md (Clean-up: exclusions, ActualText, ligatures); PdfTextExtractor.Analyze applies the options"], None,
            {"page_count": 1, "pages": [e]}, args=dict(via="analyze", page=glyph_args(c), **opt_args(opts)), requires=["extract:analyze"])
