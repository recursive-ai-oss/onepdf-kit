"""The `extract` suite's cases: PDFs whose text, positions and reading order are known by construction.

Every page is written with `extract_sim.Content`, which records what each text operator shows; the expectations
come from that record and from the author's statement of which glyphs form a word, a line and a block.
"""

from __future__ import annotations

from .casegen import Spec
from .extract_expect import Bk, Ln, glyph_extras, glyph_json, processed, reading_text, structure
from .extract_pdf import Name, Pdf, Raw, Ref, pt, utf16
from .extract_sim import Content, Font, G, SimpleFont, CidFont, Type3Font, helvetica, page_transform, r3

SUITE = "extract"
PROV = {"generator": "tools/gen/extract_*.py: every content stream is written by the generator, which records the glyphs each text operator shows (ISO 32000-2 9.3, 9.4) and the words, lines and blocks the author builds",
        "witness": "see docs/suite-extract.md: where a case says so, pdftotext 26.01.0 and pdfium (pypdfium2 5.9.0) read the same bytes and agree on the words (build.py --witness)"}

CASES: list[Spec] = []
WITNESS: dict[str, dict] = {}


def tags(*rows):
    return [f"feature:extract.{r}" for r in rows]


class Doc:
    """A PDF being built: pages from `Content`, a catalog, optional extras."""

    def __init__(self, version="1.7"):
        self.pdf = Pdf(version)
        self.pages: list[Content] = []
        self.page_objs: list[int] = []
        self.cat: dict = {}
        self.pages_obj = self.pdf.reserve()
        self.root = self.pdf.reserve()

    def page(self, c: Content, mediabox=None, cropbox=None, rotate=None, extra=None, res_extra=None, annots=None):
        pdf = self.pdf
        cs = pdf.stream({}, c.build())
        res = c.resources(pdf)
        for k, v in (res_extra or {}).items():
            res[k] = v
        pg = {"Type": Name("Page"), "Parent": Ref(self.pages_obj), "MediaBox": list(mediabox or c.box), "Contents": Ref(cs), "Resources": res}
        if cropbox:
            pg["CropBox"] = list(cropbox)
        if c.rotate:
            pg["Rotate"] = c.rotate
        if annots:
            pg["Annots"] = annots
        pg.update(extra or {})
        n = pdf.add(pg)
        self.pages.append(c)
        self.page_objs.append(n)
        return n

    def finish(self, trailer=None) -> bytes:
        self.pdf.set(self.pages_obj, {"Type": Name("Pages"), "Kids": [Ref(n) for n in self.page_objs], "Count": len(self.page_objs)})
        cat = {"Type": Name("Catalog"), "Pages": Ref(self.pages_obj)}
        cat.update(self.cat)
        self.pdf.set(self.root, cat)
        return self.pdf.finish(self.root, trailer)


def one_page(fn, box=(0, 0, 300, 200), **kw):
    """A one-page document whose content `fn(c)` writes; returns (bytes, Content)."""
    c = Content(list(kw.pop("cbox", box)))
    fn(c)
    d = Doc()
    d.page(c, mediabox=list(box), **kw)
    return d.finish(), c


def add(cid, rows, refs, pdf, expect, args=None, requires=None, provenance=None, witness=None, files=None):
    exp = {"status": "ok"}
    exp.update(expect)
    a = dict(args or {})
    spec = Spec(id=f"own:{SUITE}/{cid}", suite=SUITE, refs=refs, expect=exp, args=a, op="extract",
                files=files if files is not None else ({"input.pdf": pdf} if pdf else {}),
                tags=tags(*rows), requires=["extract"] + list(requires or []), provenance=provenance or dict(PROV))
    CASES.append(spec)
    if witness:
        WITNESS[spec.id] = {"pdf": pdf, **witness}
    return spec


R_9_10 = "ISO 32000-2 9.10 (extraction of text content)"
R_9_4 = "ISO 32000-2 9.4 (text objects)"
R_9_3 = "ISO 32000-2 9.3 (text state parameters and operators)"


# ---- expectation helpers --------------------------------------------------------------------------------------

def emit_line(c: Content, x, y, text, font: Font, size, **kw) -> Ln:
    """Show `text` as one line at a baseline position; the words are its runs of non-space glyphs."""
    i0 = len(c.glyphs)
    c.line(x, y, text, font, size)
    words, cur = [], []
    for i in range(i0, len(c.glyphs)):
        if c.glyphs[i].text == " ":
            if cur:
                words.append(cur)
            cur = []
        else:
            cur.append(i)
    if cur:
        words.append(cur)
    return Ln(words=words, **kw)


def para(c: Content, x, y, lines, font, size, leading=None, **kw) -> Bk:
    """Lines one under another, a block."""
    leading = leading or size * 1.25
    return Bk([emit_line(c, x, y - k * leading, t, font, size) for k, t in enumerate(lines)], **kw)


def char_font(key, chars, base="Helvetica", widths=None, style="char", ranges=None):
    """A font whose codes are assigned to the characters given, in order of first use; /ToUnicode states the text of each
    code (ISO 32000-2 9.10.3), so the text of every glyph is what the author wrote."""
    uniq = [ch for ch in dict.fromkeys(chars) if ch != " "]
    table = {32: " "}
    for k, ch in enumerate(uniq):
        table[33 + k] = ch
    return SimpleFont(key, base=base, encoding="WinAnsiEncoding", table=table, tounicode=table, widths=widths, tu_style=style, tu_ranges=ranges)


def groups(c: Content):
    """Font group numbers by order of first use, for `fontGroup` in glyph expectations."""
    seen: dict[str, int] = {}
    for g in c.glyphs:
        seen.setdefault(g.font.key, len(seen))
    return seen


def glyph_list(c: Content, opts=None, extras=False, fonts=True, drop=()):
    opts = opts or {}
    keep = processed(c.glyphs, opts, c.size)
    grp = groups(c)
    out = []
    for i, t in keep:
        g = c.glyphs[i]
        j = glyph_json(g, t)
        if fonts:
            j["fontGroup"] = grp[g.font.key]
        else:
            j.pop("font", None)
        if extras:
            j.update(glyph_extras(g))
            j["span"] = g.span
            j["actualText"] = g.actual
        for k in drop:
            j.pop(k, None)
        out.append(j)
    return out


def page_expect(c: Content, blocks, opts=None, glyphs=True, geometry=True, **extra):
    opts = opts or {}
    st = structure(c.glyphs, blocks, opts, c.size)
    if not geometry:
        for b in st:
            b.pop("bounds", None)
            for l in b["lines"]:
                l.pop("bounds", None)
                for w in l["words"]:
                    w.pop("bounds", None)
    e = {"width": c.size[0], "height": c.size[1], "used_structure_tree": False,
         "text": reading_text(st), "blocks": st}
    if glyphs:
        e["glyphs"] = glyph_list(c, opts)
    e.update(extra)
    return e


def opt_args(opts, **kw):
    a = {}
    if opts:
        a["options"] = dict(opts)
    a.update(kw)
    return a


GROUPS = ["extract_c_basic", "extract_c_options", "extract_c_unicode", "extract_c_glyph", "extract_c_order", "extract_c_script", "extract_c_misc", "extract_c_forms"]


def cases() -> list[Spec]:
    """Every case of the suite, built afresh."""
    import importlib
    CASES.clear()
    WITNESS.clear()
    for g in GROUPS:
        importlib.import_module(f"gen.{g}").build()
    return list(CASES)
