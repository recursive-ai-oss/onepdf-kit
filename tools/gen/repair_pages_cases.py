"""Repair cases about the page tree, lost pages and truncated files (docs/suite-repair.md)."""

from __future__ import annotations

from .casegen import Spec
from .pdfb import Doc, N, S, Ref, D, Rl
from .repair_cases import (std_doc, finish, ok_case, strict_of, warn, make, ID, R_PAGES, R_BOXES, R_REPAIR, R_FILE, LETTER, offset_of)

R_NODES = "ISO 32000-2 7.7.3.2 (page tree nodes), 7.7.3.3 (page objects)"


def cases() -> list[Spec]:
    out: list[Spec] = []
    add = out.append

    def tree(name, build, *, pages, lost=None, rows=("repair.pagetree",), diag=None, strict=False, refs=None, extra_args=None, pdfium=True):
        """`build(d)` writes the objects of a document whose catalog is 1 and root page-tree node is 2."""
        d = Doc("1.7")
        d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
        build(d)
        d.xref_table(ident=ID)
        data = d.finish()
        spec = ok_case(f"own:repair/{name}", data, d, list(rows), refs or [R_PAGES, R_REPAIR + ": 'Page tree'"],
                       pages={"page_count": len(pages), "pages": pages}, lost=lost, diag=diag, args=extra_args, witness=True, pdfium=len(pages) if pdfium else None)
        add(spec)
        if strict:
            add(strict_of(spec, spec.id + "-strict", ["open.strict"]))
        return spec

    def page(d, n, **kw):
        body = dict(Type=N("Page"), Parent=Ref(2), Resources=D(), MediaBox=[0, 0, 100, 100])
        body.update(kw)
        d.put(n, 0, D(**{k: v for k, v in body.items() if v is not None}))

    def pbox(box=(0, 0, 100, 100), crop=None, rot=0):
        return {"media_box": list(box), "crop_box": list(crop or box), "rotate": rot}

    # ---- repair.pagetree --------------------------------------------------------------------------------------------
    def b_entries(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), 7, None, Ref(4)], Count=2))
        page(d, 3)
        page(d, 4, MediaBox=[0, 0, 50, 60])
    tree("pagetree/entries-that-are-not-pages-are-dropped", b_entries, pages=[pbox(), pbox((0, 0, 50, 60))], diag={"has": [{"severity": "warning"}]}, strict=True)

    def b_types(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(4), Ref(5), Ref(6)], Count=4))
        d.put(3, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 10, 10]))
        d.put(4, 0, D(Parent=Ref(2), MediaBox=[0, 0, 20, 20]))
        d.put(5, 0, D(Contents=Ref(7), MediaBox=[0, 0, 30, 30]))
        d.put(6, 0, D(Type=N("Pages"), Parent=Ref(2), Count=0))
        d.put_stream(7, 0, {}, b"q Q")
    tree("pagetree/leaf-without-kids-is-a-page-by-the-stated-rule", b_types, pdfium=False, pages=[pbox((0, 0, 10, 10)), pbox((0, 0, 20, 20)), pbox((0, 0, 30, 30))],
         refs=[R_NODES, R_REPAIR + ": a node without /Kids is a page when its /Type is /Page, or has no /Type and has /Contents, /MediaBox, /Resources or /Parent; a /Type /Pages node without /Kids holds no page"])

    def b_font(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(4), Ref(5)], Count=1))
        page(d, 3)
        d.put(4, 0, D(Type=N("Font"), Subtype=N("Type1"), BaseFont=N("Helvetica")))
        d.put(5, 0, D(Type=N("Annot"), Subtype=N("Link"), Rect=[0, 0, 1, 1]))
    tree("pagetree/dictionaries-of-other-types-are-not-pages", b_font, pages=[pbox()])

    def b_count(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(4)], Count=99))
        page(d, 3)
        page(d, 4)
    tree("pagetree/count-is-not-trusted", b_count, pdfium=False, pages=[pbox(), pbox()],
         refs=[R_NODES + ": /Count is the number of leaf nodes below; a reader that finds a different number counts the pages it reaches"])

    def b_nested(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(4)], Count=3, MediaBox=[0, 0, 300, 400], Rotate=90))
        d.put(3, 0, D(Type=N("Pages"), Parent=Ref(2), Kids=[Ref(5), Ref(6)], Count=2, Rotate=180))
        d.put(4, 0, D(Type=N("Page"), Parent=Ref(2)))
        d.put(5, 0, D(Type=N("Page"), Parent=Ref(3)))
        d.put(6, 0, D(Type=N("Page"), Parent=Ref(3), MediaBox=[0, 0, 60, 70], Rotate=0))
    tree("pagetree/inherited-media-box-and-rotate", b_nested, pages=[pbox((0, 0, 300, 400), rot=180), pbox((0, 0, 60, 70), rot=0), pbox((0, 0, 300, 400), rot=90)],
         refs=[R_PAGES + " (inheritable attributes: Resources, MediaBox, CropBox, Rotate come from the nearest ancestor)"], rows=("repair.pagetree",))

    def b_nobox(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3)], Count=1))
        d.put(3, 0, D(Type=N("Page"), Parent=Ref(2), Resources=D()))
    tree("pagetree/missing-media-box-is-us-letter", b_nobox, pages=[pbox(tuple(LETTER))], diag={"has": [{"severity": "warning"}]}, strict=True,
         refs=[R_BOXES + ": the default MediaBox is US Letter, 612 by 792 points (ISO 32000-2 Table 31)"])

    def b_badbox(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(4)], Count=2))
        d.put(3, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 100]))
        d.put(4, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=N("Nope")))
    tree("pagetree/unusable-media-box-is-us-letter", b_badbox, pages=[pbox(tuple(LETTER)), pbox(tuple(LETTER))], diag={"has": [{"severity": "warning"}]},
         refs=[R_BOXES, R_REPAIR + ": a page without a usable MediaBox is US Letter"])

    def b_crop(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(4), Ref(5)], Count=3))
        page(d, 3, MediaBox=[0, 0, 200, 200], CropBox=[-50, -50, 100, 300])
        page(d, 4, MediaBox=[0, 0, 200, 200], CropBox=[10, 20, 150, 160])
        page(d, 5, MediaBox=[0, 0, 200, 200], CropBox=[300, 300, 400, 400])
    tree("pagetree/crop-box-clipped-to-media-box", b_crop, pages=[pbox((0, 0, 200, 200), (0, 0, 100, 200)), pbox((0, 0, 200, 200), (10, 20, 150, 160)), pbox((0, 0, 200, 200), (0, 0, 200, 200))],
         refs=[R_BOXES + ": the crop box is the visible region within the media box", R_REPAIR + ": a CropBox is clipped to the MediaBox"])

    def b_rotate(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(4), Ref(5)], Count=3))
        page(d, 3, Rotate=45)
        page(d, 4, Rotate=N("Left"))
        page(d, 5, Rotate=270)
    tree("pagetree/rotate-not-a-multiple-of-90-is-zero", b_rotate, pages=[pbox(rot=0), pbox(rot=0), pbox(rot=270)], diag={"has": [{"severity": "warning"}]},
         refs=["ISO 32000-2 Table 31 (Rotate: a multiple of 90)", R_REPAIR + ": a Rotate that is not a multiple of 90 is 0"])

    # ---- repair.lostpages -------------------------------------------------------------------------------------------
    lr = ("repair.lostpages", "repair.pagetree")
    lref = [R_NODES, R_REPAIR + ": 'Lost pages and the saved page tree'"]

    def lost_case(name, kids, extra, pages, lost, **kw):
        def b(d):
            d.put(2, 0, D(Type=N("Pages"), Kids=kids, Count=len(pages)))
            page(d, 3)
            page(d, 4, MediaBox=[0, 0, 50, 60])
            extra(d)
        tree(f"lost-pages/{name}", b, pages=pages, lost=lost, rows=lr, refs=lref, diag={"has": [{"severity": "warning"}]}, **kw)

    two = [pbox(), pbox((0, 0, 50, 60))]
    lost_case("null-entry", [Ref(3), None, Ref(4)], lambda d: None, two, [{"index": 1, "reason": "null", "object": None, "parent": 2}])
    lost_case("missing-object", [Ref(3), Ref(99), Ref(4)], lambda d: None, two, [{"index": 1, "reason": "missing-object", "object": 99, "parent": 2}])
    lost_case("free-object", [Ref(3), Ref(98), Ref(4)], lambda d: d.declare_free(98, 1), two, [{"index": 1, "reason": "missing-object", "object": 98, "parent": 2}])
    lost_case("not-a-dictionary", [Ref(3), 42, N("X"), [1], Ref(4)], lambda d: None, two,
              [{"index": 1, "reason": "not-a-dictionary", "object": None, "parent": 2}, {"index": 2, "reason": "not-a-dictionary", "object": None, "parent": 2},
               {"index": 3, "reason": "not-a-dictionary", "object": None, "parent": 2}])
    lost_case("reference-to-a-non-dictionary", [Ref(3), Ref(30), Ref(4)], lambda d: d.put(30, 0, 12), two,
              [{"index": 1, "reason": "not-a-dictionary", "object": 30, "parent": 2}])
    lost_case("not-a-page", [Ref(3), Ref(30), Ref(4)], lambda d: d.put(30, 0, D(Type=N("Font"), BaseFont=N("Helvetica"))), two,
              [{"index": 1, "reason": "not-a-page", "object": 30, "parent": 2}])
    lost_case("page-listed-twice", [Ref(3), Ref(4), Ref(3)], lambda d: None, two, [{"index": 2, "reason": "repeated", "object": 3, "parent": 2}])
    lost_case("several-reasons-keep-their-order", [Ref(97), Ref(3), None, Ref(30), Ref(4), Ref(4)], lambda d: d.put(30, 0, D(Type=N("Annot"))), two,
              [{"index": 0, "reason": "missing-object", "object": 97, "parent": 2}, {"index": 2, "reason": "null", "object": None, "parent": 2},
               {"index": 3, "reason": "not-a-page", "object": 30, "parent": 2}, {"index": 5, "reason": "repeated", "object": 4, "parent": 2}])

    # A cycle: a node that lists its own ancestor.
    def b_cycle(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(5), Ref(3)], Count=1))
        d.put(5, 0, D(Type=N("Pages"), Parent=Ref(2), Kids=[Ref(2), Ref(4)], Count=1))
        page(d, 3)
        d.put(4, 0, D(Type=N("Page"), Parent=Ref(5), MediaBox=[0, 0, 50, 60]))
    tree("lost-pages/cycle", b_cycle, pdfium=False, pages=[pbox((0, 0, 50, 60)), pbox()],
         lost=[{"index": 0, "reason": "repeated", "object": 2, "parent": 5}], rows=lr, refs=lref, diag={"has": [{"severity": "warning"}]})

    # Lost entries below a nested node report that node as their parent.
    def b_nested_lost(d):
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(5)], Count=2))
        page(d, 3)
        d.put(5, 0, D(Type=N("Pages"), Parent=Ref(2), Kids=[Ref(4), Ref(96), None], Count=1))
        d.put(4, 0, D(Type=N("Page"), Parent=Ref(5), MediaBox=[0, 0, 50, 60]))
    tree("lost-pages/in-a-nested-node", b_nested_lost, pages=[pbox(), pbox((0, 0, 50, 60))],
         lost=[{"index": 2, "reason": "missing-object", "object": 96, "parent": 5}, {"index": 3, "reason": "null", "object": None, "parent": 5}],
         rows=lr, refs=lref, diag={"has": [{"severity": "warning"}]})

    # Nesting beyond the bound: the page below is lost, the pages above are not.
    def b_deep(d):
        depth = 12
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(10)], Count=2))
        page(d, 3)
        for i in range(depth):
            kid = 10 + i + 1 if i + 1 < depth else 40
            d.put(10 + i, 0, D(Type=N("Pages"), Parent=Ref(2 if i == 0 else 9 + i), Kids=[Ref(kid)], Count=1))
        d.put(40, 0, D(Type=N("Page"), Parent=Ref(10 + depth - 1), MediaBox=[0, 0, 50, 60]))
    spec = tree("lost-pages/too-deep", b_deep, pages=[pbox()], lost=None, rows=lr + ("limits.nesting",), refs=lref + ["onepdf-csharp docs/repair.md: nesting beyond MaxNestingDepth is dropped"],
                diag={"has": [{"severity": "warning"}]}, extra_args={"open": {"limits": {"max_nesting_depth": 4}}}, pdfium=False)
    spec.expect["lost_pages_include"] = [{"reason": "too-deep"}]
    spec.expect["page_count"] = 1

    # ---- repair.truncated ---------------------------------------------------------------------------------------------
    d, ids = std_doc(3)
    full = finish(d, ids)
    ends = []
    for n in sorted(d.cur):
        o = d.cur[n]["offset"]
        ends.append((n, full.index(b"endobj\n", o) + len(b"endobj\n")))
    page_objs = [3, 5, 7]
    for k, (n, cut) in enumerate(ends[:-1]):
        data = full[:cut]
        have = {m for m, _ in ends[:k + 1]}
        d2 = d
        pages = [pbox((0, 0, 200, 200)) for p in page_objs if p in have] if 2 in have else []
        lost = None
        if 2 in have:
            lost = [{"index": i, "reason": "missing-object", "object": p, "parent": 2} for i, p in enumerate(page_objs) if p not in have]
            # Lost entries keep the index they would have had; the pages after them keep their place in Pages.
        drop = tuple(m for m, _ in ends if m not in have)
        spec = ok_case(f"own:repair/truncated/after-object-{n}", data, d2, ["repair.truncated", "open.diagnostics"],
                       [R_FILE + ": a file cut after a whole object keeps every earlier object", R_REPAIR + ": 'Rebuild'"], drop=drop, trailer=(),
                       diag={"has": [{"severity": "warning"}]}, pages={"page_count": len(pages), "pages": pages} if 2 in have else {"page_count": 0},
                       lost=lost, witness=False)
        add(spec)
    return [s for s in out if s is not None]
