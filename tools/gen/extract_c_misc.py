"""Structure-tree order, Type 3 fonts, annotations, caller-supplied glyphs, plain-text modes and the JSON form."""

from __future__ import annotations

from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, char_font, Doc, R_9_10
from .extract_expect import Bk, Ln, reading_text, structure
from .extract_pdf import Name, Pdf, Ref
from .extract_sim import Content, SimpleFont, Type3Font, helvetica

H = helvetica()
R_TREE = "ISO 32000-2 14.7 (logical structure), 14.8 (tagged PDF); docs/text-layout.md (Structure tree)"


def tagged_page(paras, tag_order, extra_untagged=(), nest=False, inline=None, mcr=False, box=(0, 0, 300, 300), cover=None):
    """A tagged one-page document. `paras` is a list of (x, y, [lines]); paragraph k is marked content MCID k; the
    structure tree lists the paragraphs in `tag_order` (indices). `extra_untagged` are (x, y, text, size) artifacts."""
    d = Doc()
    c = Content(list(box))
    blocks = []
    for k, (x, y, lines) in enumerate(paras):
        c.bmc("P", {"MCID": k})
        blocks.append(para(c, x, y, lines, H, 12, leading=15))
        c.emc()
    arts = []
    for (x, y, text, size) in extra_untagged:
        c.bmc("Artifact", {"Type": Name("Pagination")})
        arts.append(para(c, x, y, [text], H, size))
        c.emc()
    pg = d.page(c, extra={"StructParents": 0})
    pdf = d.pdf
    root = pdf.reserve()
    docel = pdf.reserve()
    pels = [pdf.reserve() for _ in paras]
    listed = tag_order if cover is None else cover
    for k, n in enumerate(pels):
        if k not in listed:
            pdf.set(n, {"Type": Name("StructElem"), "S": Name("P"), "P": Ref(docel), "Pg": Ref(pg), "K": []})
            continue
        kid = {"Type": Name("MCR"), "Pg": Ref(pg), "MCID": k} if mcr else k
        pdf.set(n, {"Type": Name("StructElem"), "S": Name("P"), "P": Ref(docel), "Pg": Ref(pg), "K": kid})
    kids = [Ref(pels[k]) for k in listed]
    if nest:
        mid = pdf.reserve()
        half = max(1, len(kids) // 2)
        sect1 = pdf.add({"Type": Name("StructElem"), "S": Name("Sect"), "P": Ref(docel), "K": kids[:half]})
        sect2 = pdf.add({"Type": Name("StructElem"), "S": Name("Sect"), "P": Ref(docel), "K": kids[half:]})
        for s_, ks in ((sect1, kids[:half]), (sect2, kids[half:])):
            pass
        kids = [Ref(sect1), Ref(sect2)]
    pdf.set(docel, {"Type": Name("StructElem"), "S": Name("Document"), "P": Ref(root), "K": kids})
    pdf.set(root, {"Type": Name("StructTreeRoot"), "K": Ref(docel), "ParentTree": {"Nums": [0, [Ref(n) for n in pels]]}})
    d.cat.update({"StructTreeRoot": Ref(root), "MarkInfo": {"Marked": True}})
    return d.finish(), c, blocks, arts


def build():
    # ---- structure tree order -------------------------------------------------------------------------------------
    paras = [(20, 200, ["Paragraph A at the top", "of the page"]), (20, 140, ["Paragraph B in the", "middle of it"]), (20, 80, ["Paragraph C at the", "bottom of the page"])]
    pdf, c, bl, _ = tagged_page(paras, [2, 0, 1])
    order = [bl[2], bl[0], bl[1]]
    for name, opts, used, blocks in (("default", {}, True, order), ("on", {"useStructureTree": True}, True, order), ("off", {"useStructureTree": False}, False, bl)):
        e = page_expect(c, blocks, glyphs=False, used_structure_tree=used)
        add(f"structure/order-{name}", ["option.structure", "order.columns" if False else "block"], [R_TREE + " (the tree decides the order of a tagged page)"], pdf,
            {"page_count": 1, "pages": [e]}, args=opt_args(opts), witness=None)

    pdf, c, bl, _ = tagged_page(paras, [2, 0, 1], mcr=True, nest=True)
    add("structure/nested-sections-and-mcr", ["option.structure", "block"], [R_TREE + " (a depth-first walk of /K; marked-content references as dictionaries)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, [bl[2], bl[0], bl[1]], glyphs=False, used_structure_tree=True)]})

    # the tree lists less than 90% of the visible glyphs: geometry decides and the page says so
    pdf, c, bl, _ = tagged_page(paras, [1], cover=[1])
    e = page_expect(c, bl, glyphs=False, used_structure_tree=False)
    e["diagnostics"] = "some"
    add("structure/falls-back-when-tree-misses-text", ["option.structure", "page"], [R_TREE, "docs/text-layout.md (Structure tree: a page uses the tree when at least 90% of its visible, non-blank glyphs carry an id the tree lists)"], pdf,
        {"page_count": 1, "pages": [e]})

    # glyphs outside the tree (running heads and feet) go above or below the content, by where they stand
    paras2 = [(20, 200, ["Paragraph A of the page", "second line of A"]), (20, 140, ["Paragraph B in the", "middle of it"]), (20, 100, ["Paragraph C near the", "bottom of the page"])]
    pdf, c, bl, arts = tagged_page(paras2, [2, 0, 1], extra_untagged=[(20, 280, "Running head", 10), (20, 15, "Running foot", 10)])
    blocks = [arts[0], bl[2], bl[0], bl[1], arts[1]]
    add("structure/untagged-head-and-foot", ["option.structure", "block"], [R_TREE, "docs/text-layout.md (Structure tree: glyphs the tree does not list are placed above the content when their centre is in the top 24% of the page, otherwise below)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, blocks, glyphs=False, used_structure_tree=True)]})

    # inline elements share their paragraph's group: a Span in the middle of a line does not cut the line
    d = Doc()
    c = Content([0, 0, 300, 200])
    c.bt(); c.tf(H, 12); c.Td(20, 160)
    i0 = len(c.glyphs)
    c.bmc("P", {"MCID": 0}); c.Tj("Start of a "); c.emc()
    c.bmc("Span", {"MCID": 1}); c.Tj("bold"); c.emc()
    c.bmc("Span", {"MCID": 2}); c.Tj(" ending"); c.emc()
    c.et()
    w = lambda a, b: list(range(a, b))
    ln = Ln([w(0, 5), w(6, 8), w(9, 10), w(11, 15), w(16, 22)])
    b1 = Bk([ln])
    pg = d.page(c, extra={"StructParents": 0})
    pdf_ = d.pdf
    root, docel, pel, sp1, sp2 = (pdf_.reserve() for _ in range(5))
    pdf_.set(pel, {"Type": Name("StructElem"), "S": Name("P"), "P": Ref(docel), "Pg": Ref(pg), "K": [0, Ref(sp1), Ref(sp2)]})
    pdf_.set(sp1, {"Type": Name("StructElem"), "S": Name("Span"), "P": Ref(pel), "Pg": Ref(pg), "K": 1})
    pdf_.set(sp2, {"Type": Name("StructElem"), "S": Name("Span"), "P": Ref(pel), "Pg": Ref(pg), "K": 2})
    pdf_.set(docel, {"Type": Name("StructElem"), "S": Name("Document"), "P": Ref(root), "K": [Ref(pel)]})
    pdf_.set(root, {"Type": Name("StructTreeRoot"), "K": Ref(docel), "ParentTree": {"Nums": [0, [Ref(pel), Ref(sp1), Ref(sp2)]]}})
    d.cat.update({"StructTreeRoot": Ref(root), "MarkInfo": {"Marked": True}})
    pdf = d.finish()
    add("structure/inline-elements-share-a-group", ["option.structure", "line", "word"], [R_TREE, "docs/text-layout.md (Structure tree: inline-level elements such as Span share the group of the element around them)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, [b1], glyphs=False, used_structure_tree=True)]})

    # ---- Type 3 fonts -------------------------------------------------------------------------------------------------
    glyphs = {32: "space", 97: "a", 98: "b", 99: "c", 100: "d", 101: "e", 102: "f"}
    table = {32: " ", 97: "a", 98: "b", 99: "c", 100: "d", 101: "e", 102: "f"}
    t3 = Type3Font("T3", glyphs, table)
    def f(c):
        c.blk = [para(c, 20, 150, ["abc def", "fed cba"], t3, 12, leading=15)]
    pdf, c = one_page(f)
    add("type3/glyph-names", ["type3", "glyph", "word"], ["ISO 32000-2 9.6.5 (Type 3 fonts); Adobe Glyph List (names a to f); docs/text-layout.md (a Type 3 run already carries the text)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]})

    glyphs = {32: "space", 1: "g1", 2: "g2", 3: "g3", 4: "g4"}
    table = {32: " ", 1: "\u0416", 2: "\u4e2d", 3: "x", 4: "\u00e9"}
    t3 = Type3Font("T3U", glyphs, table, tounicode=table)
    def f(c):
        c.blk = [para(c, 20, 150, [bytes([1, 2, 32, 3, 4, 1])], t3, 12)]
    pdf, c = one_page(f)
    add("type3/tounicode", ["type3", "glyph", "word"], ["ISO 32000-2 9.6.5, 9.10.3 (ToUnicode of a Type 3 font)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=False)]})

    # ---- annotations --------------------------------------------------------------------------------------------------
    d = Doc()
    c = Content([0, 0, 300, 200])
    c.blk = [para(c, 20, 170, ["Page text stays", "on the page"], H, 12, leading=15)]
    fnt = H.emit(d.pdf)
    ap = d.pdf.stream({"Type": Name("XObject"), "Subtype": Name("Form"), "BBox": [0, 0, 120, 20], "Resources": {"Font": {"F1": Ref(fnt)}}},
                      b"BT /F1 12 Tf 4 6 Td (ANNOTATION TEXT) Tj ET")
    ann = d.pdf.add({"Type": Name("Annot"), "Subtype": Name("FreeText"), "Rect": [150, 100, 270, 120], "F": 4, "DA": "/Helv 12 Tf 0 g", "Contents": "ANNOTATION TEXT", "AP": {"N": Ref(ap)}})
    wid = d.pdf.add({"Type": Name("Annot"), "Subtype": Name("Widget"), "FT": Name("Tx"), "T": "field", "V": "WIDGET VALUE", "Rect": [20, 60, 120, 80], "F": 4,
                     "AP": {"N": Ref(d.pdf.stream({"Type": Name("XObject"), "Subtype": Name("Form"), "BBox": [0, 0, 100, 20], "Resources": {"Font": {"F1": Ref(fnt)}}}, b"BT /F1 12 Tf 4 6 Td (WIDGET VALUE) Tj ET"))}})
    d.page(c, annots=[Ref(ann), Ref(wid)])
    pdf = d.finish()
    add("annotations/appearance-text-not-extracted", ["annotations", "page"], ["docs/text-layout.md (the producer: text inside annotation appearances is not page text); ISO 32000-2 12.5.5 (appearance streams)"], pdf,
        {"page_count": 1, "pages": [page_expect(c, c.blk, glyphs=True, **{"glyph_count": len(c.glyphs)})]}, witness=None)
