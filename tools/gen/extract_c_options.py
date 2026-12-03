"""One option at a time: the default and the other value, judged on the glyphs, the words and the plain text."""

from __future__ import annotations

from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, char_font, Doc, R_9_10
from .extract_expect import Bk, Ln, reading_text, structure
from .extract_sim import Content, helvetica, r3

H = helvetica()
R_OPT = "docs/text-layout.md (Clean-up, before layout)"


def one_line_words(c, x, y, text, font, size):
    return para(c, x, y, [text], font, size)


def build():
    # ---- DecomposeLigatures ---------------------------------------------------------------------------
    lig = char_font("L", "office flow efficient suffix \ufb00\ufb01\ufb02\ufb03\ufb04")

    def f(c):
        c.blk = [para(c, 20, 170, ["of\ufb01ce \ufb02ow", "e\ufb03cient su\ufb04x \ufb00"], lig, 12, leading=15)]
    pdf, c = one_page(f)
    for name, opts in (("default", {}), ("off", {"decomposeLigatures": False})):
        add(f"option/ligatures-{name}", ["option.ligatures", "glyph", "word"], [R_OPT + ": ligatures U+FB00-FB04 are replaced by their letters", "Unicode UnicodeData.txt (FB00-FB04 compatibility decompositions)"], pdf,
            {"page_count": 1, "pages": [page_expect(c, c.blk, opts)]}, args=opt_args(opts), witness=None)

    # ---- FoldCompatibilityForms ------------------------------------------------------------------------
    fold_chars = ["\u2f00", "\u2f08", "\uf900", "\u2e81", "\ufb2a", "\ufb4a", "\ufeb1", "\ufe8d", "\ufee1", "\ufdf2"]
    ff = char_font("U", "".join(fold_chars))

    def f(c):
        lns = []
        for k, ch in enumerate(fold_chars):
            lns.append(emit_line(c, 20, 385 - 30 * k, ch, ff, 12, direction="rtl" if ord(ch) >= 0xFB1D else "ltr"))
        c.blk = [Bk(lns)]
    pdf, c = one_page(f, box=(0, 0, 300, 400))
    for name, opts in (("default", {}), ("off", {"foldCompatibilityForms": False})):
        e = page_expect(c, c.blk, opts)
        # direction of a one-letter line is not what this case judges
        for b in e["blocks"]:
            for l in b["lines"]:
                l.pop("direction")
        add(f"option/folding-{name}", ["option.folding", "glyph"], [R_OPT + ": Kangxi and CJK radicals, CJK compatibility ideographs, Hebrew and Arabic presentation forms are folded", "Unicode UnicodeData.txt (compatibility decompositions of U+2E80-2FDF, F900-FAFF, FB1D-FB4F, FB50-FDFF, FE70-FEFF)"], pdf,
            {"page_count": 1, "pages": [{k: v for k, v in e.items() if k not in ("blocks", "text")}]}, args=opt_args(opts))

    # ---- CollapseDuplicates: fake bold ---------------------------------------------------------------------
    def f(c):
        c.bt(); c.tf(H, 12); c.Td(20, 150); c.Tj("Bold look"); c.et()
        c.bt(); c.tf(H, 12); c.Td(20.3, 150); c.Tj("Bold look"); c.et()        # drawn again 0.025 em to the right
        c.bt(); c.tf(H, 12); c.Td(20, 120); c.Tj("Other"); c.et()
        g = c.glyphs
        c.blk = [Bk([Ln([[0, 1, 2, 3], [5, 6, 7, 8]])]), Bk([Ln([[18, 19, 20, 21, 22]])])]
    pdf, c = one_page(f)
    e = page_expect(c, c.blk)
    add("option/collapse-default", ["option.collapse", "glyph"], [R_OPT + ": a glyph drawn again within 0.1 em collapses (fake bold)"], pdf,
        {"page_count": 1, "pages": [e]}, witness={"words": ["Bold", "look", "Other"]})
    opts = {"collapseDuplicates": False}
    gl = glyph_list(c, opts)
    add("option/collapse-off", ["option.collapse", "glyph"], [R_OPT + ": CollapseDuplicates false keeps every glyph shown"], pdf,
        {"page_count": 1, "pages": [{"glyphs": gl, "glyph_count": len(c.glyphs), "glyph_texts": [g.text for g in c.glyphs]}]}, args=opt_args(opts))

    # a copy that is more than 0.1 em away is a different glyph, not a duplicate
    def f(c):
        c.bt(); c.tf(H, 12); c.Td(20, 150); c.Tj("Shadow"); c.et()
        c.bt(); c.tf(H, 12); c.Td(21.5, 148.5); c.Tj("Shadow"); c.et()         # 0.125 em right and down
    pdf, c = one_page(f)
    add("option/collapse-far-copy-kept", ["option.collapse", "glyph"], [R_OPT + ": the offset must be within 0.1 em on both axes"], pdf,
        {"page_count": 1, "pages": [{"glyph_texts": list("ShadowShadow")}]})

    # ---- IncludeClippedAndOffPage -------------------------------------------------------------------------
    def f(c):
        c.q()
        c.clip_rect(10, 100, 280, 80)
        i = len(c.glyphs)
        c.line(20, 150, "inside the clip", H, 12)
        c.line(20, 60, "below the clip", H, 12)
        c.Q()
        c.line(400, 25, "off the page", H, 12)
    pdf, c = one_page(f)
    w = lambda a, b: [k for k in range(a, b) if c.glyphs[k].text != " "]
    n1, n2, n3 = len("inside the clip"), len("below the clip"), len("off the page")
    wl = lambda a, n, cuts: [[k for k in range(a + s, a + e)] for s, e in cuts]
    def words(a, text):
        out, cur = [], []
        for k, ch in enumerate(text):
            if ch == " ":
                if cur: out.append(cur)
                cur = []
            else:
                cur.append(a + k)
        if cur: out.append(cur)
        return out
    c.blk = [Bk([Ln(words(0, "inside the clip"))]), Bk([Ln(words(n1, "below the clip"))]), Bk([Ln(words(n1 + n2, "off the page"))])]
    for name, opts in (("default", {}), ("included", {"includeClippedAndOffPage": True})):
        e = page_expect(c, c.blk, opts, extras=None) if False else page_expect(c, c.blk, opts)
        e["glyphs"] = glyph_list(c, opts, extras=True, drop=["ascent", "descent", "origin", "quad", "fillColor", "span", "actualText"])
        add(f"option/clipped-{name}", ["option.clipped", "glyph"], [R_OPT + ": clipped glyphs and glyphs whose centre is more than 1 pt off the page are dropped unless kept", "docs/text-layout.md (The producer: IsClipped)"], pdf,
            {"page_count": 1, "pages": [e]}, args=opt_args(opts), witness=None)

    # ---- JoinHyphenatedWords ----------------------------------------------------------------------------
    hy = char_font("HY", "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-\u00ad\u2010")      # hyphen-like characters whose text the font states

    def hyph_doc(dash):
        def f(c):
            lines = ["a long exam" + dash, "ple of hyphenation", "keep well" + dash, "Known as is", "range 3" + dash, "x stays", "ready" + dash, "made goods"]
            c.blk = [para(c, 20, 185, lines, hy if dash != "-" else H, 12, leading=14)]
            c.lines = lines
        return one_page(f, box=(0, 0, 300, 200))
    for name, dash in (("hyphen", "-"), ("soft-hyphen", "\u00ad"), ("hyphen-U2010", "\u2010")):
        pdf, c = hyph_doc(dash)
        e0 = page_expect(c, c.blk, glyphs=False)
        add(f"option/hyphens-off-{name}", ["option.hyphens"], ["docs/text-layout.md (Plain text modes: JoinHyphenatedWords, default off)"], pdf,
            {"page_count": 1, "pages": [e0]})
        # joined: a hyphen after a letter, next line starting lowercase; uppercase and digit cases stay
        sq = e0["text"].replace("exam" + dash + "\nple", "example").replace("ready" + dash + "\nmade", "readymade")
        add(f"option/hyphens-join-{name}", ["option.hyphens"], ["docs/text-layout.md (Plain text modes: a line ending in a hyphen after a letter, followed by a lowercase line start, is joined without the hyphen)"], pdf,
            {"page_count": 1, "pages": [{"contains": ["example", "readymade", "keep well" + dash + "\nKnown as is", "range 3" + dash + "\nx stays"],
                                         "absent": ["exam" + dash, "ready" + dash]}]},
            args=opt_args({"joinHyphenatedWords": True}))

    # ---- RemoveBidiControls -------------------------------------------------------------------------------
    ctrl = "\u202a\u202c\u200d\u200e\u200f\u2066\u2069\u061c"
    bf = char_font("B", "abcdefghpqx" + ctrl)

    def f(c):
        text = "ab c\u202ad ef g\u202c\u200dh \u200e \u2066x\u2069 p\u200fq \u061c"
        c.blk = [para(c, 20, 170, [text], bf, 12)]
    pdf, c = one_page(f, box=(0, 0, 400, 200))
    for name, opts in (("default", {}), ("removed", {"removeBidiControls": True})):
        e = page_expect(c, c.blk, opts)
        add(f"option/bidi-controls-{name}", ["option.bidi", "glyph", "word"], ["docs/text-layout.md (Bidirectional text: directional formatting characters kept by default; RemoveBidiControls removes them, never U+200C or U+200D)", "Unicode UAX #9 section 5.2"], pdf,
            {"page_count": 1, "pages": [e]}, args=opt_args(opts), requires=[])

    # ---- RetainGlyphs ------------------------------------------------------------------------------------------
    d = Doc()
    cs = []
    for k in range(2):
        c = Content([0, 0, 300, 200])
        c.blk = [para(c, 20, 150, [f"retain test {k}"], H, 12)]
        d.page(c)
        cs.append(c)
    pdf = d.finish()
    for via in ("page", "document"):
        for val, label in ((None, "default"), (True, "true"), (False, "false")):
            kept = val if val is not None else (via == "page")
            opts = {"retainGlyphs": val}
            pages = []
            for k, c in enumerate(cs):
                e = page_expect(c, c.blk, glyphs=False)
                e["glyph_count"] = len(c.glyphs) if kept else 0
                if not kept:
                    e["blocks"] = [dict(b, lines=[dict(l, words=[dict(w, glyphs=[]) for w in l["words"]]) for l in b["lines"]]) for b in e["blocks"]]
                pages.append(e)
            rg = [{"count": len(c.glyphs), "text": "".join(g.text for g in c.glyphs)} for c in cs]
            add(f"option/retain-{via}-{label}", ["option.retain", "document" if via == "document" else "page"], ["docs/text-layout.md (Glyph retention: null means false for whole-document extraction and true for single pages; ReadGlyphs re-reads dropped glyphs)"], pdf,
                {"page_count": 2, "pages": pages, "read_glyphs": rg}, args=opt_args(opts, via=via, readGlyphs=True))

    # ---- headers and footers ---------------------------------------------------------------------------------
    def furniture():
        d = Doc()
        cs = []
        for k in range(4):
            c = Content([0, 0, 300, 200])
            blocks, roles = [], []
            if k != 1:                                  # the running head is missing on page 2: three of four pages is enough
                blocks.append(para(c, 20, 186, ["Annual Report"], H, 10)); roles.append("header")
            blocks.append(para(c, 20, 140, [f"Body text of page {k + 1}", "with a second line"], H, 12, leading=15)); roles.append("body")
            blocks.append(para(c, 20, 100, ["Repeated midpage line"], H, 12)); roles.append("body")
            blocks.append(para(c, 20, 10, [f"Page {k + 1}"], H, 10)); roles.append("footer")
            c.blk, c.roles = blocks, roles
            d.page(c)
            cs.append(c)
        return d.finish(), cs

    pdf, cs = furniture()

    def hf_pages(cs, roles_on=True, exclude=False, glyphs=False):
        pages = []
        for k, c in enumerate(cs):
            blocks = [Bk(b.lines, role=(r if roles_on else "body")) for b, r in zip(c.blk, c.roles)]
            e = page_expect(c, blocks, glyphs=False)
            if exclude:
                e["text"] = reading_text([b for b in e["blocks"] if b["role"] == "body"])
            e.pop("glyphs", None)
            e = dropped_words(e)
            pages.append(e)
        return pages

    def dropped_words(e):
        e["blocks"] = [dict(b, lines=[dict(l, words=[{k: v for k, v in w.items() if k != "glyphs"} for w in l["words"]]) for l in b["lines"]]) for b in e["blocks"]]
        return e

    # headers and footers are found by the whole-document call: header and footer repeat on every page
    cs2 = cs
    add("option/headers-document-default", ["option.headers", "document", "block"], ["docs/text-layout.md (Headers and footers: the top and bottom 12% bands, text repeated on at least half the pages, digits compared as #)"], pdf,
        {"page_count": 4, "pages": hf_pages(cs2)}, args={"via": "document"})
    add("option/headers-detect-off", ["option.headers", "document"], ["docs/text-layout.md (Headers and footers)", "docs/extraction-json.md (role)"], pdf,
        {"page_count": 4, "pages": hf_pages(cs2, roles_on=False)}, args=opt_args({"detectHeadersAndFooters": False}, via="document"))
    add("option/headers-exclude", ["option.headers", "document"], ["docs/text-layout.md (Headers and footers: ExcludeHeadersAndFooters omits flagged blocks from the reading-order text)"], pdf,
        {"page_count": 4, "pages": hf_pages(cs2, exclude=True)}, args=opt_args({"excludeHeadersAndFooters": True}, via="document"))
    add("option/headers-single-page-not-flagged", ["option.headers", "page"], ["docs/text-layout.md (Headers and footers are only flagged by whole-document extraction)"], pdf,
        {"page_count": 4, "pages": [dropped_words(page_expect(c, [Bk(b.lines) for b in c.blk], glyphs=False)) if False else page_expect(c, [Bk(b.lines) for b in c.blk], glyphs=False) for c in cs2]}, args={"via": "page"})
    add("option/headers-flag-helper", ["option.headers", "page"], ["docs/text-layout.md (Headers and footers: FlagHeadersAndFooters flags a set of pages by repetition)"], pdf,
        {"page_count": 4, "pages": [page_expect(c, [Bk(b.lines, role=r) for b, r in zip(c.blk, c.roles)], glyphs=False) for c in cs2]}, args={"via": "page", "flag": True})
