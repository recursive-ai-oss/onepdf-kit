"""Cases of the `pages` suite, second half: importing, merging, splitting, boxes, rotation, print setup, viewer preferences."""

from __future__ import annotations

from .casegen import Spec
from .pdfb import D, N, S
from .pdfcrypt import Crypt
from .write_signed import signed_doc
from .pages_cases import A5, GEO, INH, PREP, TREE, mk, rich_pages
from .write_cases import CAT, PAGES5, RICH, b, edit, full, inc, info, out, pg
from .write_cases2 import enc_doc
from .write_docs import pages_doc

PAGE_LABELS = [[0, D(S=N("r"))], [2, D(S=N("D"))]]
IMPORT_REFS = [TREE, INH, "ISO 32000-2 7.3.10 (indirect objects: copying the graph a page reaches)"]


def src3():
    return pages_doc(3, prefix="Src", version="1.7", size=(300, 300), tree="inherit", rotate=90, info={"Title": "Source"})


SRC_PAGE = lambda i: {"text": f"Src {i}", "media": [0, 0, 300, 300], "rotate": 90, "has_own": ["MediaBox", "Resources", "Rotate"]}   # noqa: E731


def import_cases():
    r = []
    rows = "pages.import"
    a = A5()
    s3 = src3()
    base = pg(*PAGES5)
    r.append(mk("own:pages/import/all-appended", rows, a, {"steps": [{"do": "import", "source": "src"}], "sources": {"src": {}}, "save": full()},
                out(pages=base + [SRC_PAGE(1), SRC_PAGE(2), SRC_PAGE(3)], header_version="1.7", all_refs_resolve=True), IMPORT_REFS, inputs={"src": s3}))
    r.append(mk("own:pages/import/chosen-pages-at-index", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [2, 0], "insert_at": 1}], "sources": {"src": {}}, "save": full()},
                out(pages=[{"text": "Page 1"}, SRC_PAGE(3), SRC_PAGE(1)] + pg(*PAGES5[1:])), IMPORT_REFS, inputs={"src": s3}))
    r.append(mk("own:pages/import/at-start", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [1], "insert_at": 0}], "sources": {"src": {}}, "save": full()},
                out(pages=[SRC_PAGE(2)] + base), IMPORT_REFS, inputs={"src": s3}))
    r.append(mk("own:pages/import/inherited-attributes-materialised", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [0]}], "sources": {"src": {}}, "save": full()},
                out(pages=base + [SRC_PAGE(1)], at=[]), IMPORT_REFS, inputs={"src": s3}))
    r.append(mk("own:pages/import/from-the-same-document", [rows, "pages.refs"], a, {"steps": [{"do": "import", "source": "main", "indexes": [0, 1]}], "save": full()},
                out(pages=base + pg("Page 1", "Page 2"), all_refs_resolve=True), IMPORT_REFS))
    r.append(mk("own:pages/import/twice-from-the-same-document", "pages.refs", a, {"steps": [{"do": "import", "source": "main", "indexes": [4]}, {"do": "import", "source": "main", "indexes": [4, 5]}], "save": full()},
                out(pages=base + pg("Page 5", "Page 5", "Page 5"), all_refs_resolve=True), IMPORT_REFS))
    rich = RICH()
    r.append(mk("own:pages/import/self-import-of-rich-document", "pages.refs", rich, {"steps": [{"do": "import", "source": "main", "indexes": [0, 1, 2]}], "save": full()},
                out(all_refs_resolve=True, pages=rich_pages(range(5)) + [{"text": f"Page {i}"} for i in (1, 2, 3)], distinct_annots=[0, 1, 2, 5, 6, 7]), IMPORT_REFS))
    r.append(mk("own:pages/import/editable-source", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [0]}, {"do": "import", "source": "src", "indexes": [0]}], "sources": {"src": {"editing": True}}, "save": full()},
                out(pages=base + [SRC_PAGE(1), SRC_PAGE(1)]), IMPORT_REFS, inputs={"src": s3}))
    enc = enc_doc(4)
    r.append(mk("own:pages/import/encrypted-source-into-plain", rows, a, {"steps": [{"do": "import", "source": "src"}], "sources": {"src": {"password": "user"}}, "save": full()},
                out(pages=base + pg("Page 1", "Page 2", "Page 3"), encrypt=False), IMPORT_REFS + ["ISO 32000-2 7.6 (encryption)"], inputs={"src": enc}))
    r.append(mk("own:pages/import/version-raised-to-source", rows, pages_doc(1, version="1.4"), {"steps": [{"do": "import", "source": "src"}], "sources": {"src": {}}, "save": full()},
                out(header_version="1.7"), IMPORT_REFS, inputs={"src": s3}))
    r.append(mk("own:pages/import/version-not-lowered", rows, pages_doc(1, version="1.7"), {"steps": [{"do": "import", "source": "src"}], "sources": {"src": {}}, "save": full()},
                out(header_version="1.7"), IMPORT_REFS, inputs={"src": pages_doc(2, version="1.3")}))
    r.append(mk("own:pages/import/incremental", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [0]}], "sources": {"src": {}}, "save": inc()},
                out(prefix_of_input=True, pages=base + [SRC_PAGE(1)]), IMPORT_REFS, inputs={"src": s3}))
    r.append(mk("own:pages/import/into-empty-document", rows, None, {"create": True, "steps": [{"do": "import", "source": "src", "indexes": [1, 2]}], "sources": {"src": {}}, "save": full()},
                out(pages=[SRC_PAGE(2), SRC_PAGE(3)]), IMPORT_REFS, inputs={"src": s3}, pdf=b""))
    r.append(mk("own:pages/import/annotations-and-links-follow", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [0, 1]}], "sources": {"src": {}}, "save": full()},
                out(pages=base + [{"text": "Page 1", "rotate": 90, "annots": [{"subtype": "Link", "page": 7, "rect": [10, 10, 60, 30]}, {"subtype": "Widget"}]},
                                  {"text": "Page 2", "rotate": 90, "annots": [{"subtype": "Link", "page": None, "rect": [10, 10, 60, 30]}, {"subtype": "Widget"}]}],
                    distinct_annots=[5, 6], annot_parent=[5, 6], all_refs_resolve=True), IMPORT_REFS + ["ISO 32000-2 12.5.6.5 (link annotations)"], inputs={"src": rich}))
    r.append(mk("own:pages/import/same-pages-twice-get-own-annotations", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [0]}, {"do": "import", "source": "src", "indexes": [0]}], "sources": {"src": {}}, "save": full()},
                out(distinct_annots=[5, 6], annot_parent=[5, 6]), IMPORT_REFS, inputs={"src": rich}))
    # named destinations used by imported links
    tgt = pages_doc(3, dests="names")
    srcn = pages_doc(3, links=True, link_names=True, dests="names", prefix="Src")
    r.append(mk("own:pages/import/named-destinations-renamed", rows, tgt, {"steps": [{"do": "import", "source": "src", "indexes": [0, 1]}], "sources": {"src": {}}, "save": full()},
                out(named_dests={"dest1": 1, "dest2": 2, "dest3": 3, "dest2_2": 5},
                    pages=pg("Page 1", "Page 2", "Page 3") + [{"text": "Src 1", "annots": [{"subtype": "Link", "page": 5}]}, {"text": "Src 2", "annots": [{"subtype": "Link", "page": None}]}]),
                IMPORT_REFS + ["ISO 32000-2 12.3.2.3 (named destinations)"], inputs={"src": srcn}))
    # page labels
    r.append(mk("own:pages/import/labels-follow-pages", rows, a, {"steps": [{"do": "import", "source": "src", "indexes": [0, 1]}], "sources": {"src": {}}, "save": full()},
                out(labels=["1", "2", "3", "4", "5", "i", "ii"]), IMPORT_REFS + ["ISO 32000-2 12.4.2 (page labels)"], inputs={"src": rich}))
    r.append(mk("own:pages/import/no-labels-no-entry", rows, a, {"steps": [{"do": "import", "source": "src"}], "sources": {"src": {}}, "save": full()},
                out(at=[{"path": "Root/PageLabels", "absent": True}]), IMPORT_REFS, inputs={"src": s3}))
    return r


def import_option_cases():
    r = []
    a = A5()
    rich = RICH()
    refs = IMPORT_REFS
    two_fields = pages_doc(2, fields=True)
    imp = lambda idx, **o: {"do": "import", "source": "src", "indexes": idx, **({"options": o} if o else {})}   # noqa: E731
    r.append(mk("own:pages/import-fields/name-clash-suffix", "pages.import.fields", two_fields, {"steps": [imp([0, 1])], "sources": {"src": {}}, "save": full()},
                out(fields=[{"name": "f1", "page": 1}, {"name": "f2", "page": 2}, {"name": "f1_2", "page": 3}, {"name": "f2_2", "page": 4}]), refs + ["ISO 32000-2 12.7.4.2 (field names)"], inputs={"src": rich}))
    r.append(mk("own:pages/import-fields/second-clash-gets-3", "pages.import.fields", two_fields, {"steps": [imp([0]), imp([0])], "sources": {"src": {}}, "save": full()},
                out(fields=[{"name": "f1", "page": 1}, {"name": "f2", "page": 2}, {"name": "f1_2", "page": 3}, {"name": "f1_3", "page": 4}]), refs, inputs={"src": rich}))
    r.append(mk("own:pages/import-fields/into-document-without-form", "pages.import.fields", a, {"steps": [imp([0, 1])], "sources": {"src": {}}, "save": full()},
                out(fields=[{"name": "f1", "page": 6}, {"name": "f2", "page": 7}], at=[{"path": "Root/AcroForm/Fields/1", "is": {"ref": "any"}}, {"path": "Root/AcroForm/Fields/2", "absent": True}]), refs, inputs={"src": rich}))
    r.append(mk("own:pages/import-fields/disabled", "pages.import.fields", two_fields, {"steps": [imp([0, 1], fields=False)], "sources": {"src": {}}, "save": full()},
                out(at=[{"path": "Root/AcroForm/Fields/1", "is": {"ref": "any"}}, {"path": "Root/AcroForm/Fields/2", "absent": True}]), refs, inputs={"src": rich}))
    r.append(mk("own:pages/import-fields/default-resources-renamed", "pages.import.fields", two_fields, {"steps": [imp([0])], "sources": {"src": {}}, "save": full()},
                out(at=[{"path": "Root/AcroForm/DR/Font/Helv/BaseFont", "is": {"name": "Helvetica"}}, {"path": "Root/AcroForm/DR/Font/Helv_2/BaseFont", "is": {"name": "Helvetica"}}]),
                refs + ["ISO 32000-2 12.7.3.2 (the /DR default resources)"], inputs={"src": rich}))
    r.append(mk("own:pages/import-fields/signature-arrives-without-value", "pages.import.fields", a, {"steps": [imp([0])], "sources": {"src": {}}, "save": full()},
                out(fields=[{"name": "Signature1", "page": 6}], at=[{"path": "Root/AcroForm/Fields/0/V", "absent": True}], signatures=[]), refs + ["ISO 32000-2 12.8.1 (a signature signs the bytes of one file)"], inputs={"src": signed_doc()}))
    # outlines
    sel = [0, 1, 3]
    r.append(mk("own:pages/import-outlines/appended", "pages.import.outlines", a, {"steps": [imp(sel)], "sources": {"src": {}}, "save": full()},
                out(outlines=[{"title": "Chapter 1", "page": 6, "kids": []}, {"title": "Chapter 2", "page": 7, "kids": []}, {"title": "Chapter 4", "page": 8, "kids": []}]),
                refs + ["ISO 32000-2 12.3.3 (document outline)"], inputs={"src": rich}))
    r.append(mk("own:pages/import-outlines/after-existing-items", "pages.import.outlines", pages_doc(2, outlines=True), {"steps": [imp([0, 1])], "sources": {"src": {}}, "save": full()},
                out(outlines=[{"title": "Chapter 1", "page": 1, "kids": []}, {"title": "Chapter 2", "page": 2, "kids": [{"title": "Section", "page": 2, "kids": []}]},
                              {"title": "Chapter 1", "page": 3, "kids": []}, {"title": "Chapter 2", "page": 4, "kids": []}]),
                refs + ["ISO 32000-2 12.3.3 (document outline)"], inputs={"src": rich}))
    r.append(mk("own:pages/import-outlines/disabled", "pages.import.outlines", a, {"steps": [imp(sel, outlines=False)], "sources": {"src": {}}, "save": full()},
                out(outlines=[], pages=pg(*PAGES5) + [{"text": "Page 1"}, {"text": "Page 2"}, {"text": "Page 4"}]), refs, inputs={"src": rich}))
    r.append(mk("own:pages/import-outlines/heading-without-target", "pages.import.outlines", a, {"steps": [imp([1, 4])], "sources": {"src": {}}, "save": full()},
                out(outlines=[{"title": "Chapter 2", "page": 6, "kids": [{"title": "Section", "page": 7, "kids": []}]}, {"title": "Chapter 5", "page": 7, "kids": []}]),
                refs + ["ISO 32000-2 12.3.3 (document outline)"], inputs={"src": rich}))
    # structure
    r.append(mk("own:pages/import-structure/pruned-to-imported-pages", "pages.import.structure", a, {"steps": [imp([0, 1])], "sources": {"src": {}}, "save": full()},
                out(struct_pages=[6, 7], struct_count={"P": 2}, at=[{"path": "Root/MarkInfo/Marked", "is": True}]), refs + ["ISO 32000-2 14.7 (logical structure)"], inputs={"src": rich}))
    r.append(mk("own:pages/import-structure/after-existing-tree", "pages.import.structure", pages_doc(2, struct=True), {"steps": [imp([2])], "sources": {"src": {}}, "save": full()},
                out(struct_pages=[1, 2, 3], struct_count={"P": 3}), refs + ["ISO 32000-2 14.7 (logical structure)"], inputs={"src": rich}))
    r.append(mk("own:pages/import-structure/disabled", "pages.import.structure", a, {"steps": [imp([0, 1], structure=False)], "sources": {"src": {}}, "save": full()},
                out(struct_pages=[], at=[{"path": "Root/StructTreeRoot", "absent": True}]), refs, inputs={"src": rich}))
    # appearances
    nap = pages_doc(2, fields=True, need_appearances=True)
    r.append(mk("own:pages/import-appearances/baked-into-widgets", "pages.import.appearances", a, {"steps": [imp([0, 1])], "sources": {"src": {}}, "save": full()},
                out(pages=pg(*PAGES5) + [{"text": "Page 1", "annots": [{"subtype": "Widget", "has_ap": True}]}, {"text": "Page 2", "annots": [{"subtype": "Widget", "has_ap": True}]}],
                    at=[{"path": "Root/AcroForm/NeedAppearances", "absent": True}]), refs + ["ISO 32000-2 12.7.3.1 (/NeedAppearances)"], inputs={"src": nap}))
    return r


# ---------------------------------------------------------------------------------------------------------
# merge and split
# ---------------------------------------------------------------------------------------------------------

def merge_cases():
    r = []
    rows = "pages.merge"
    refs = [TREE, INH]
    a, s3 = A5(), src3()
    t2 = pages_doc(2, prefix="Third", version="1.5")
    m = lambda names, **o: {"do": "merge", "sources": names, **({"options": o} if o else {})}   # noqa: E731
    r.append(mk("own:pages/merge/in-order", rows, None, {"create": True, "steps": [m(["a", "s", "t"])], "sources": {"a": {}, "s": {}, "t": {}}, "save": full()},
                out(pages=pg(*PAGES5) + [SRC_PAGE(1), SRC_PAGE(2), SRC_PAGE(3)] + pg("Third 1", "Third 2"), all_refs_resolve=True, at=[{"path": "Info", "absent": True}]),
                refs, inputs={"a": a, "s": s3, "t": t2}, pdf=b""))
    r.append(mk("own:pages/merge/single-source", rows, None, {"create": True, "steps": [m(["a"])], "sources": {"a": {}}, "save": full()}, out(pages=pg(*PAGES5)), refs, inputs={"a": a}, pdf=b""))
    r.append(mk("own:pages/merge/same-source-twice", rows, None, {"create": True, "steps": [m(["a", "a"])], "sources": {"a": {}}, "save": full()},
                out(pages=pg(*PAGES5, *PAGES5), all_refs_resolve=True), refs, inputs={"a": a}, pdf=b""))
    r.append(mk("own:pages/merge/version-is-highest", rows, None, {"create": True, "steps": [m(["a", "s"])], "sources": {"a": {}, "s": {}}, "save": full()}, out(header_version="1.7"), refs, inputs={"a": a, "s": s3}, pdf=b""))
    r.append(mk("own:pages/merge/encrypted-source", rows, None, {"create": True, "steps": [m(["e", "a"])], "sources": {"e": {"password": "user"}, "a": {}}, "save": full()},
                out(pages=pg("Page 1", "Page 2", "Page 3", *PAGES5), encrypt=False), refs, inputs={"e": enc_doc(6), "a": a}, pdf=b""))
    r.append(mk("own:pages/merge/then-encrypt", rows, None, {"create": True, "steps": [m(["a", "s"])], "sources": {"a": {}, "s": {}},
                                                              "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u"}})},
                out(password="u", pages=pg(*PAGES5) + [SRC_PAGE(i) for i in (1, 2, 3)], encrypt={"R": 6}), refs, inputs={"a": a, "s": s3}, pdf=b""))
    rich = RICH()
    r.append(mk("own:pages/merge/outlines-and-labels-of-every-source", rows, None, {"create": True, "steps": [m(["r", "a"])], "sources": {"r": {}, "a": {}}, "save": full()},
                out(outlines=[{"title": "Chapter 1", "page": 1, "kids": []}, {"title": "Chapter 2", "page": 2, "kids": [{"title": "Section", "page": 5, "kids": []}]},
                              {"title": "Chapter 3", "page": 3, "kids": []}, {"title": "Chapter 4", "page": 4, "kids": []}, {"title": "Chapter 5", "page": 5, "kids": []}],
                    labels=["i", "ii", "1", "2", "3", "1", "2", "3", "4", "5"], pages=rich_pages(range(5)) + pg(*PAGES5), all_refs_resolve=True),
                refs + ["ISO 32000-2 12.4.2 (page labels)"], inputs={"r": rich, "a": a}, pdf=b""))
    r.append(mk("own:pages/merge/form-field-names-stay-unique", rows, None, {"create": True, "steps": [m(["f", "f"])], "sources": {"f": {}}, "save": full()},
                out(fields=[{"name": "f1", "page": 1}, {"name": "f2", "page": 2}, {"name": "f1_2", "page": 3}, {"name": "f2_2", "page": 4}]), refs, inputs={"f": pages_doc(2, fields=True)}, pdf=b""))
    r.append(mk("own:pages/merge/options-off", rows, None, {"create": True, "steps": [m(["r", "a"], outlines=False, fields=False, structure=False)], "sources": {"r": {}, "a": {}}, "save": full()},
                out(outlines=[], at=[{"path": "Root/StructTreeRoot", "absent": True}, {"path": "Root/AcroForm/Fields/0", "absent": True}], pages=[{"text": f"Page {i}"} for i in (1, 2, 3, 4, 5)] + pg(*PAGES5)),
                refs, inputs={"r": rich, "a": a}, pdf=b""))
    return r


def split_cases():
    r = []
    rows = "pages.split"
    refs = [TREE]
    a = A5()
    sp = lambda **kw: {"do": "split", **kw}   # noqa: E731
    P = lambda *i: {"pages": pg(*[f"Page {k}" for k in i]), "all_refs_resolve": True}   # noqa: E731
    r.append(mk("own:pages/split/pages-per-part", rows, a, {"steps": [sp(per_part=2)], "save": full()}, {"outputs": [P(1, 2), P(3, 4), P(5)]}, refs))
    r.append(mk("own:pages/split/one-part", rows, a, {"steps": [sp(per_part=10)], "save": full()}, {"outputs": [P(1, 2, 3, 4, 5)]}, refs))
    r.append(mk("own:pages/split/single-pages", rows, a, {"steps": [sp(per_part=1)], "save": full()}, {"outputs": [P(1), P(2), P(3), P(4), P(5)]}, refs))
    r.append(mk("own:pages/split/ranges", rows, a, {"steps": [sp(ranges=[[0, 2], [3, 2]])], "save": full()}, {"outputs": [P(1, 2), P(4, 5)]}, refs))
    r.append(mk("own:pages/split/overlapping-ranges", rows, a, {"steps": [sp(ranges=[[0, 3], [2, 3]])], "save": full()}, {"outputs": [P(1, 2, 3), P(3, 4, 5)]}, refs))
    r.append(mk("own:pages/split/ranges-in-any-order", rows, a, {"steps": [sp(ranges=[[3, 2], [0, 1]])], "save": full()}, {"outputs": [P(4, 5), P(1)]}, refs))
    shared = pages_doc(4, tree="inherit", extra_font=True, rotate=90)
    one = {"pages": [{"text": "Page 1", "rotate": 90, "fonts": ["F1", "F2"], "media": [0, 0, 200, 200], "has_own": ["MediaBox", "Resources", "Rotate"]}]}
    r.append(mk("own:pages/split/shared-resources-copied-whole", rows, shared, {"steps": [sp(per_part=1)], "save": full()},
                {"outputs": [one, {"pages": [{"text": "Page 2", "fonts": ["F1", "F2"]}]}, {"pages": [{"text": "Page 3", "fonts": ["F1", "F2"]}]}, {"pages": [{"text": "Page 4", "fonts": ["F1", "F2"]}]}]},
                refs + [INH, "the page-operations guide: resources shared by pages are copied whole into every part"]))
    r.append(mk("own:pages/split/encrypted-source", rows, enc_doc(4), {"open": {"password": "user"}, "steps": [sp(per_part=2)], "save": full()},
                {"outputs": [{"pages": pg("Page 1", "Page 2"), "encrypt": False}, {"pages": pg("Page 3"), "encrypt": False}]}, refs))
    r.append(mk("own:pages/split/parts-encrypt-on-save", rows, a, {"steps": [sp(per_part=3)], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u"}})},
                {"outputs": [{"password": "u", "pages": pg("Page 1", "Page 2", "Page 3"), "encrypt": {"R": 6}}, {"password": "u", "pages": pg("Page 4", "Page 5")}]}, refs))
    rich = RICH()
    r.append(mk("own:pages/split/links-and-fields-follow", rows, rich, {"steps": [sp(ranges=[[0, 2]])], "save": full()},
                {"outputs": [{"pages": rich_pages([0, 1])[:2], "fields": [{"name": "f1", "page": 1}, {"name": "f2", "page": 2}], "all_refs_resolve": True}]}, refs))
    r.append(mk("own:pages/errors/split-ranges", ["pages.errors", rows], a, {"steps": [sp(ranges=[[4, 2]]), sp(ranges=[[0, 0]]), sp(ranges=[[-1, 2]]), sp(per_part=0), sp(per_part=-3)], "save": {"mode": "none"}},
                {"failures": [{"step": i, "kind": "argument"} for i in range(5)], "outputs": []}, refs))
    return r
