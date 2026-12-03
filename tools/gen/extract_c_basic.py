"""Basic extraction: one font, upright text, known words, lines and blocks; the API entry points."""

from __future__ import annotations

from .extract_cases import *   # noqa: F401,F403
from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, Doc, R_9_10, R_9_4, R_9_3
from .extract_expect import Bk, Ln
from .extract_sim import Content, helvetica, r3

H = helvetica()


def dropped(p):
    """A page extracted without its glyphs: no glyph list, and words that name no glyph indices."""
    q = {k: v for k, v in p.items() if k != "glyphs"}
    q["glyph_count"] = 0
    q["json_glyph_count"] = 0
    q["blocks"] = [dict(b, lines=[dict(l, words=[dict(w, glyphs=[]) for w in l["words"]]) for l in b["lines"]]) for b in p["blocks"]]
    return q


def build():
    # 1. the smallest page: every member of every level, with every glyph
    def f(c):
        c.blk = [para(c, 20, 150, ["Hello world"], H, 12)]
    pdf, c = one_page(f)
    exp = page_expect(c, c.blk, glyphs=True)
    add("basic/one-line", ["page", "glyph", "word", "line", "block", "mode.reading"], [R_9_10, "docs/extraction-json.md (member list)"], pdf,
        {"page_count": 1, "pages": [exp]}, args={"texts": ["reading", "content", "layout"]},
        witness={"words": ["Hello", "world"]})

    # 2. two paragraphs, two lines each; the gap between them cuts a block
    def f(c):
        a = para(c, 20, 170, ["The first paragraph has", "two lines of text"], H, 12, leading=15)
        b = para(c, 20, 170 - 15 - 25, ["Then the second one", "with two more lines"], H, 12, leading=15)
        c.blk = [a, b]
    pdf, c = one_page(f, box=(0, 0, 300, 200))
    exp = page_expect(c, c.blk)
    add("basic/two-paragraphs", ["block", "line", "word", "mode.reading"], [R_9_10, "docs/text-layout.md (Blocks: horizontal cut at an empty band of 0.5 em)"], pdf,
        {"page_count": 1, "pages": [exp]}, witness={"words": "all"})

    # 3. a heading in a larger size above body text
    def f(c):
        h = para(c, 20, 170, ["Chapter One"], H, 24)
        b = para(c, 20, 170 - 24 - 14, ["Body text under the heading", "continues on a second line"], H, 10, leading=12.5)
        c.blk = [h, b]
    pdf, c = one_page(f)
    add("basic/heading-and-body", ["glyph", "block", "line"], [R_9_10], pdf, {"page_count": 1, "pages": [page_expect(c, c.blk)]}, witness={"words": "all"})

    # 4. content order differs from reading order: the lower paragraph is written first
    def f(c):
        lower = para(c, 20, 100, ["Written first but read last", "second line of the lower one"], H, 12, leading=15)
        upper = para(c, 20, 170, ["Written last but read first", "second line of the upper one"], H, 12, leading=15)
        c.blk = [upper, lower]
        c.stream_order = [lower, upper]
    pdf, c = one_page(f)
    exp = page_expect(c, c.blk)
    low = "Written first but read last\nsecond line of the lower one"
    up = "Written last but read first\nsecond line of the upper one"
    add("basic/stream-order-differs", ["mode.reading", "mode.content", "block"], [R_9_10, "docs/text-layout.md (Plain text modes)"], pdf,
        {"page_count": 1, "pages": [exp], "texts": [{"reading": up + "\n\n" + low, "content": low + "\n" + up}]},
        args={"texts": ["reading", "content"]}, witness={"words": "all"})

    # 5. words: a space glyph, several space glyphs, and a gap with no space glyph (0.15 em ends a word)
    def f(c):
        c.bt(); c.tf(H, 12); c.Td(20, 150)
        i0 = len(c.glyphs)
        c.Tj("one  two")
        c.Td(0, -15)
        c.TJ(["thr", -400, "ee", " ", "four"])         # a 0.4 em gap with no space glyph
        c.Td(0, -15)
        c.TJ(["ab", -100, "cd"])                       # 0.1 em: one word
        c.et()
        g = c.glyphs
        w = lambda a, b: [i for i in range(a, b) if g[i].text != " "]
        c.blk = [Bk([Ln([w(0, 3), w(5, 8)]), Ln([w(8, 11), w(11, 13), w(14, 18)]), Ln([w(18, 22)])])]
    pdf, c = one_page(f)
    exp = page_expect(c, c.blk)
    add("basic/word-breaks", ["word", "line"], [R_9_10, "docs/text-layout.md (Words: a space glyph, or a gap over 0.15 em)"], pdf,
        {"page_count": 1, "pages": [exp]})

    # 6. word and line geometry with several sizes on one line (a baseline shared by two sizes)
    def f(c):
        c.bt(); c.tf(H, 12); c.Td(20, 150); c.Tj("Big ")
        c.tf(H, 8); c.Tj("small"); c.et()
        c.blk = [Bk([Ln([[0, 1, 2], [4, 5, 6, 7, 8]])])]
    pdf, c = one_page(f)
    add("basic/two-sizes-one-line", ["glyph", "line", "word"], [R_9_10], pdf, {"page_count": 1, "pages": [page_expect(c, c.blk)]})

    # 7. a page with no text
    def f(c):
        c.raw("0 0 100 100 re f")
    pdf, c = one_page(f)
    add("basic/no-text", ["page", "block"], [R_9_10], pdf, {"page_count": 1, "pages": [{"width": 300, "height": 200, "text": "", "blocks": [], "glyph_count": 0, "json_glyph_count": 0}]})

    # 8. a document of three pages through each entry point
    d = Doc()
    cs = []
    texts = [["Page one first", "page one second"], ["Page two only"], ["Third page here"]]
    for k, t in enumerate(texts):
        c = Content([0, 0, 300 + 20 * k, 200 + 10 * k])
        c.blk = [para(c, 20, 150, t, H, 12, leading=15)]
        d.page(c)
        cs.append(c)
    pdf = d.finish()
    pages = [page_expect(c, c.blk, glyphs=(k == 0)) for k, c in enumerate(cs)]
    for k, p in enumerate(pages):
        p["index"] = k
    add("api/page-each", ["page"], [R_9_10, "docs/extraction-json.md"], pdf, {"page_count": 3, "pages": pages}, args={"via": "page"})
    add("api/page-selected", ["page"], [R_9_10], pdf,
        {"page_count": 1, "pages": [dict(pages[2], index=2)]}, args={"via": "page", "pages": [2]})
    # whole-document extraction keeps no glyphs by default; ReadGlyphs gives them back on request
    docpages = [dropped(p) for p in pages]
    rg = [{"count": len(cs[k].glyphs), "text": "".join(g.text for g in cs[k].glyphs)} for k in range(3)]
    add("api/document", ["document", "page", "option.retain"], [R_9_10, "docs/text-layout.md (Glyph retention)"], pdf,
        {"page_count": 3, "pages": docpages, "read_glyphs": rg}, args={"via": "document", "readGlyphs": True})
    for via, row in (("extractor", "extractor"), ("try-create", "extractor"), ("extractor-document", "extractor")):
        e = {"page_count": 3, "extractor_page_count": 3, "pages": pages if via != "extractor-document" else docpages}
        add(f"api/{via}", [row, "page"] + (["document"] if via == "extractor-document" else []), [R_9_10], pdf, e, args={"via": via}, requires=["extract:extractor"])

    # input that is not a PDF is refused with the format category, whichever entry point is used
    for via in ("page", "document", "extractor"):
        add(f"api/not-a-pdf-{via}", ["page" if via == "page" else ("document" if via == "document" else "extractor")], ["docs/adapter-protocol.md (error categories)"], b"This is not a PDF file.\n",
            {"status": "error", "category": "format"}, args={"via": via}, requires=["extract:extractor"] if via == "extractor" else [])
