"""Cases of the `pages` suite: page operations, page geometry and print setup.

Pages are built so each says which page it is ("Page 3"), so a reorder, a deletion or an import is judged by the text
of every page in order, by qpdf's reading of the outline, links, names, labels and form fields, and by the invariants
the page-tree and cross-reference clauses give. Expectations come from construction and the clauses in `refs`.
"""

from __future__ import annotations

from .casegen import Spec
from .pdfb import D, N, S
from .pdfcrypt import Crypt
from .write_cases import CAT, PAGES5, RICH, b, edit, full, inc, info, mk as _mk, out, pg
from .write_docs import pages_doc

TREE = "ISO 32000-2 7.7.3 (page tree)"
INH = "ISO 32000-2 7.7.3.4 (inheritance of page attributes)"
GEO = "ISO 32000-2 7.7.3.3 (page objects: boxes, rotation, user unit)"
PREP = "ISO 32000-2 14.11.2 (page boundaries)"


def mk(cid, rows, built, args, expect, refs, **kw):
    return _mk(cid, rows, built, args, expect, refs, op="pageops", **kw)


def A5():
    return pages_doc(5, info={"Title": "Plain"})


# -- what a rich document looks like after pages are removed or reordered -----------------------------------

def rich_pages(order, rotate=90):
    """Expected pages when the original pages `order` (0-based) are what is left, in that order."""
    pos = {o: i + 1 for i, o in enumerate(order)}
    res = []
    for o in order:
        t = (o + 1) % 5
        res.append({"text": f"Page {o + 1}", "rotate": rotate, "media": [0, 0, 200, 200],
                    "annots": [{"subtype": "Link", "page": pos.get(t), "rect": [10, 10, 60, 30]}, {"subtype": "Widget"}]})
    return res


def rich_outlines(order):
    pos = {o: i + 1 for i, o in enumerate(order)}
    res = []
    for k in range(1, 6):
        kids = [{"title": "Section", "page": pos[4], "kids": []}] if (k == 2 and 4 in pos) else []
        if (k - 1) in pos or kids:
            res.append({"title": f"Chapter {k}", "page": pos.get(k - 1), "kids": kids})
    return res


def rich_catalog(order, labels=None):
    pos = {o: i + 1 for i, o in enumerate(order)}
    e = {"pages": rich_pages(order), "outlines": rich_outlines(order),
         "named_dests": {f"dest{o + 1}": pos[o] for o in order},
         "fields": [{"name": f"f{o + 1}", "page": pos[o]} for o in sorted(order)]}
    if labels is not None:
        e["labels"] = labels
    return e


# ---------------------------------------------------------------------------------------------------------
# reorder, move, delete, insert, duplicate, rotate
# ---------------------------------------------------------------------------------------------------------

def reorder_cases():
    r = []
    rows = "pages.reorder"
    refs = [TREE, "ISO 32000-2 12.3.2 (destinations)"]
    a = A5()
    texts = lambda idx: pg(*[PAGES5[i] for i in idx])   # noqa: E731
    for name, order in (("reverse", [4, 3, 2, 1, 0]), ("swap-first-two", [1, 0, 2, 3, 4]), ("identity", [0, 1, 2, 3, 4]), ("rotate-left", [1, 2, 3, 4, 0])):
        r.append(mk(f"own:pages/reorder/{name}", rows, a, {"steps": [{"do": "reorder", "order": order}], "save": full()},
                    out(pages=texts(order), header_version="1.4"), refs))
    r.append(mk("own:pages/reorder/move-to-back", rows, a, {"steps": [{"do": "move_page", "from": 0, "to": 4}], "save": full()}, out(pages=texts([1, 2, 3, 4, 0])), refs))
    r.append(mk("own:pages/reorder/move-to-front", rows, a, {"steps": [{"do": "move_page", "from": 4, "to": 0}], "save": full()}, out(pages=texts([4, 0, 1, 2, 3])), refs))
    r.append(mk("own:pages/reorder/move-middle", rows, a, {"steps": [{"do": "move_page", "from": 1, "to": 3}], "save": full()}, out(pages=texts([0, 2, 3, 1, 4])), refs))
    r.append(mk("own:pages/reorder/move-in-place", rows, a, {"steps": [{"do": "move_page", "from": 2, "to": 2}], "save": full()}, out(pages=texts(range(5)), same_graph_as_input=True), refs))
    r.append(mk("own:pages/reorder/incremental", rows, a, {"steps": [{"do": "reorder", "order": [4, 3, 2, 1, 0]}], "save": inc()}, out(pages=texts([4, 3, 2, 1, 0]), prefix_of_input=True), refs))
    rich = RICH()
    order = [4, 3, 2, 1, 0]
    e = rich_catalog(order)
    e.pop("fields")
    e["fields"] = [{"name": f"f{o + 1}", "page": order.index(o) + 1} for o in range(5)]
    r.append(mk("own:pages/reorder/rich-document-keeps-what-points-at-pages", rows, rich, {"steps": [{"do": "reorder", "order": order}], "save": full()},
                out(**e, struct={"types": ["Document"] + ["P"] * 5, "pages": [1, 2, 3, 4, 5]}), refs + ["ISO 32000-2 12.3.3 (document outline)"]))
    nested = pages_doc(6, tree="nested")
    r.append(mk("own:pages/reorder/nested-tree", rows, nested, {"steps": [{"do": "reorder", "order": [5, 0, 4, 1, 3, 2]}], "save": full()},
                out(pages=pg(*[f"Page {i + 1}" for i in (5, 0, 4, 1, 3, 2)])), refs))
    # errors leave the document unchanged
    same = {"same_graph_as_input": True, "pages": texts(range(5))}
    for name, steps, kinds in (("not-a-permutation", [{"do": "reorder", "order": [0, 0, 1, 2, 3]}], ["argument"]),
                               ("too-short", [{"do": "reorder", "order": [0, 1, 2]}], ["argument"]),
                               ("out-of-range", [{"do": "reorder", "order": [0, 1, 2, 3, 9]}], ["argument"]),
                               ("move-out-of-range", [{"do": "move_page", "from": 0, "to": 5}, {"do": "move_page", "from": -1, "to": 0}], ["argument", "argument"])):
        r.append(mk(f"own:pages/errors/reorder-{name}", ["pages.errors", rows], a, {"steps": steps, "save": full()},
                    {"failures": [{"step": i, "kind": k} for i, k in enumerate(kinds)], "outputs": [same]}, refs))
    return r


def delete_cases():
    r = []
    rows = "pages.delete"
    refs = [TREE, "ISO 32000-2 12.3.3 (document outline)", "ISO 32000-2 12.3.2 (destinations)", "ISO 32000-2 12.5.6.5 (link annotations)"]
    a = A5()
    texts = lambda idx: pg(*[PAGES5[i] for i in idx])   # noqa: E731
    r.append(mk("own:pages/delete/one-page", rows, a, {"steps": [{"do": "remove_page", "index": 2}], "save": full()}, out(pages=texts([0, 1, 3, 4])), refs))
    r.append(mk("own:pages/delete/first-and-last", rows, a, {"steps": [{"do": "remove_page", "index": 4}, {"do": "remove_page", "index": 0}], "save": full()}, out(pages=texts([1, 2, 3])), refs))
    r.append(mk("own:pages/delete/several", rows, a, {"steps": [{"do": "remove_pages", "indexes": [0, 2, 4]}], "save": full()}, out(pages=texts([1, 3])), refs))
    r.append(mk("own:pages/delete/several-in-any-order", rows, a, {"steps": [{"do": "remove_pages", "indexes": [3, 1]}], "save": full()}, out(pages=texts([0, 2, 4])), refs))
    r.append(mk("own:pages/delete/incremental", rows, a, {"steps": [{"do": "remove_page", "index": 1}], "save": inc()}, out(pages=texts([0, 2, 3, 4]), prefix_of_input=True), refs))
    nested = pages_doc(6, tree="nested")
    r.append(mk("own:pages/delete/nested-tree-counts", rows, nested, {"steps": [{"do": "remove_pages", "indexes": [1, 4]}], "save": full()},
                out(pages=pg(*[f"Page {i}" for i in (1, 3, 4, 6)]), at=[{"path": "Root/Pages/Count", "is": 4}]), refs))
    rich = RICH()
    order = [0, 1, 3, 4]
    e = rich_catalog(order, labels=["i", "ii", "2", "3"])
    r.append(mk("own:pages/delete/repairs-outline-links-names-labels-fields", rows, rich, {"steps": [{"do": "remove_page", "index": 2}], "save": full()},
                out(**e, struct={"types": [], "pages": []}, at=[{"path": "Root/StructTreeRoot", "absent": True}, {"path": "Root/Outlines/Count", "is": 5},
                                                                  {"path": "Root/Outlines/First/Title", "is": {"text": "Chapter 1"}}, {"path": "Root/Outlines/Last/Title", "is": {"text": "Chapter 5"}},
                                                                  {"path": "Root/Outlines/First/Next/Next/Title", "is": {"text": "Chapter 4"}}],
                    all_refs_resolve=True), refs + ["ISO 32000-2 14.7 (logical structure: dropped with the pages it names)"]))
    order2 = [0, 2, 3, 4]
    e2 = rich_catalog(order2, labels=["i", "1", "2", "3"])
    r.append(mk("own:pages/delete/heading-without-target-keeps-children", rows, rich, {"steps": [{"do": "remove_page", "index": 1}], "save": full()},
                out(**e2, all_refs_resolve=True), refs))
    order3 = [1, 2, 3]
    r.append(mk("own:pages/delete/several-from-rich-document", rows, rich, {"steps": [{"do": "remove_pages", "indexes": [0, 4]}], "save": full()},
                out(**rich_catalog(order3, labels=["ii", "1", "2"]), all_refs_resolve=True), refs))
    oa = pages_doc(4, open_action=2, dests="dict", info={"Title": "T"})
    r.append(mk("own:pages/delete/open-action-and-destinations-dropped", rows, oa, {"steps": [{"do": "remove_page", "index": 2}], "save": full()},
                out(pages=pg("Page 1", "Page 2", "Page 4"), named_dests={"dest1": 1, "dest2": 2, "dest4": 3}, at=[{"path": "Root/OpenAction", "absent": True}]), refs))
    oa2 = pages_doc(4, open_action=0)
    r.append(mk("own:pages/delete/open-action-kept-when-page-stays", rows, oa2, {"steps": [{"do": "remove_page", "index": 3}], "save": full()},
                out(pages=pg("Page 1", "Page 2", "Page 3"), at=[{"path": "Root/OpenAction/0/Type", "is": {"name": "Page"}}]), refs))
    names = pages_doc(5, dests="names")
    r.append(mk("own:pages/delete/names-tree-rewritten", rows, names, {"steps": [{"do": "remove_pages", "indexes": [1, 3]}], "save": full()},
                out(pages=pg("Page 1", "Page 3", "Page 5"), named_dests={"dest1": 1, "dest3": 2, "dest5": 3}), refs))
    return r


def insert_cases():
    r = []
    rows = "pages.insert"
    refs = [TREE, GEO]
    a = A5()
    blank = {"text": "", "media": [0, 0, 595, 842]}
    for name, idx, order in (("at-start", 0, 0), ("in-middle", 2, 2), ("at-end", 5, 5)):
        texts = [PAGES5[i] for i in range(5)]
        texts.insert(idx, "")
        pages = [{"text": t} for t in texts]
        pages[idx] = blank
        r.append(mk(f"own:pages/insert/{name}", rows, a, {"steps": [{"do": "insert_blank", "index": idx, "width": 595, "height": 842}, {"do": "report_doc"}], "save": full()},
                    {"steps": {"1": {"page_count": 6}}, "outputs": [{"pages": pages, "at": []}]}, refs))
    r.append(mk("own:pages/insert/rich-document-keeps-links", rows, RICH(), {"steps": [{"do": "insert_blank", "index": 0, "width": 200, "height": 200}], "save": full()},
                out(pages=[{"text": ""}] + [dup_page(i + 1, (i + 1) % 5 + 2) for i in range(5)], outlines=[{**o, "page": o["page"] + 1 if o["page"] else None, "kids": [{**k, "page": k["page"] + 1} for k in o["kids"]]} for o in rich_outlines(range(5))]),
                refs))
    r.append(mk("own:pages/insert/into-empty-document", rows, None, {"create": True, "steps": [{"do": "insert_blank", "index": 0, "width": 100, "height": 150}], "save": full()},
                out(pages=[{"media": [0, 0, 100, 150], "rotate": 0}]), refs, pdf=b""))
    r.append(mk("own:pages/insert/incremental", rows, a, {"steps": [{"do": "insert_blank", "index": 1, "width": 50, "height": 60}], "save": inc()},
                out(prefix_of_input=True, pages=[{"text": "Page 1"}, {"media": [0, 0, 50, 60], "text": ""}] + pg(*PAGES5[1:])), refs))
    return r


def dup_page(n, target):
    return {"text": f"Page {n}", "rotate": 90, "annots": [{"subtype": "Link", "page": target, "rect": [10, 10, 60, 30]}, {"subtype": "Widget"}]}


def duplicate_cases():
    r = []
    rows = "pages.duplicate"
    refs = [TREE, "ISO 32000-2 12.5 (annotations)"]
    a = A5()
    r.append(mk("own:pages/duplicate/page", rows, a, {"steps": [{"do": "duplicate", "index": 1}], "save": full()}, out(pages=pg("Page 1", "Page 2", "Page 2", "Page 3", "Page 4", "Page 5")), refs))
    r.append(mk("own:pages/duplicate/last-page", rows, a, {"steps": [{"do": "duplicate", "index": 4}], "save": full()}, out(pages=pg(*PAGES5, "Page 5")), refs))
    r.append(mk("own:pages/duplicate/copy-is-independent", rows, a, {"steps": [{"do": "duplicate", "index": 0}, {"do": "set_page_rotation", "index": 1, "degrees": 180}], "save": full()},
                out(pages=[{"text": "Page 1", "rotate": 0}, {"text": "Page 1", "rotate": 180}] + pg(*PAGES5[1:])), refs))
    rich = RICH()
    r.append(mk("own:pages/duplicate/annotations-are-copied", rows, rich, {"steps": [{"do": "duplicate", "index": 0}], "save": full()},
                out(pages=[dup_page(1, 3), dup_page(1, 3), dup_page(2, 4), dup_page(3, 5), dup_page(4, 6), dup_page(5, 1)],
                    distinct_annots=[0, 1], annot_parent=[0, 1]), refs))
    r.append(mk("own:pages/duplicate/incremental", rows, a, {"steps": [{"do": "duplicate", "index": 2}], "save": inc()},
                out(prefix_of_input=True, pages=pg("Page 1", "Page 2", "Page 3", "Page 3", "Page 4", "Page 5")), refs))
    r.append(mk("own:pages/errors/duplicate-out-of-range", ["pages.errors", rows], a, {"steps": [{"do": "duplicate", "index": 5}, {"do": "duplicate", "index": -1}], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}, {"step": 1, "kind": "argument"}], "outputs": [{"same_graph_as_input": True, "pages": pg(*PAGES5)}]}, refs))
    return r


def rotate_cases():
    r = []
    rows = "pages.rotate"
    refs = [GEO, "ISO 32000-2 7.7.3.3 (Table 31: /Rotate is a multiple of 90)"]
    a = A5()
    rot = lambda *v: [{"text": f"Page {i + 1}", "rotate": x} for i, x in enumerate(v)]   # noqa: E731
    r.append(mk("own:pages/rotate/relative-quarter-turns", rows, a, {"steps": [{"do": "rotate_page", "index": 0, "degrees": 90}, {"do": "rotate_page", "index": 1, "degrees": 180},
                                                                                {"do": "rotate_page", "index": 2, "degrees": 270}, {"do": "rotate_page", "index": 3, "degrees": -90},
                                                                                {"do": "rotate_page", "index": 4, "degrees": 360}], "save": full()},
                out(pages=rot(90, 180, 270, 270, 0)), refs))
    r.append(mk("own:pages/rotate/relative-adds", rows, a, {"steps": [{"do": "rotate_page", "index": 0, "degrees": 90}, {"do": "rotate_page", "index": 0, "degrees": 90},
                                                                       {"do": "rotate_page", "index": 0, "degrees": 270}, {"do": "report_pages"}], "save": full()},
                {"steps": {"3": {"pages": [{"rotate": 90}] + [{"rotate": 0}] * 4}}, "outputs": [{"pages": rot(90, 0, 0, 0, 0)}]}, refs))
    r.append(mk("own:pages/rotate/absolute", rows, a, {"steps": [{"do": "set_page_rotation", "index": 0, "degrees": 90}, {"do": "set_page_rotation", "index": 1, "degrees": 270},
                                                                  {"do": "set_page_rotation", "index": 2, "degrees": 450}, {"do": "set_page_rotation", "index": 3, "degrees": -270},
                                                                  {"do": "set_page_rotation", "index": 4, "degrees": 0}], "save": full()},
                out(pages=rot(90, 270, 90, 90, 0)), refs))
    r.append(mk("own:pages/rotate/absolute-replaces", rows, pages_doc(2, rotate=90), {"steps": [{"do": "set_page_rotation", "index": 0, "degrees": 180}], "save": full()},
                out(pages=rot(180, 90)), refs))
    inh = pages_doc(3, tree="inherit", rotate=90)
    r.append(mk("own:pages/rotate/inherited-value-is-overridden-on-the-page", rows, inh, {"steps": [{"do": "rotate_page", "index": 1, "degrees": 90}], "save": full()},
                out(pages=rot(90, 180, 90)), refs + [INH]))
    r.append(mk("own:pages/rotate/absolute-over-inherited", rows, inh, {"steps": [{"do": "set_page_rotation", "index": 0, "degrees": 0}], "save": full()},
                out(pages=rot(0, 90, 90)), refs + [INH]))
    r.append(mk("own:pages/rotate/incremental", rows, a, {"steps": [{"do": "rotate_page", "index": 2, "degrees": 90}], "save": inc()}, out(prefix_of_input=True, pages=rot(0, 0, 90, 0, 0)), refs))
    r.append(mk("own:pages/rotate/not-a-multiple-of-90", ["pages.rotate", "pages.errors"], a,
                {"steps": [{"do": "rotate_page", "index": 0, "degrees": 45}, {"do": "set_page_rotation", "index": 0, "degrees": 100}, {"do": "rotate_page", "index": 9, "degrees": 90}], "save": full()},
                {"failures": [{"step": i, "kind": "argument"} for i in range(3)], "outputs": [{"same_graph_as_input": True, "pages": rot(0, 0, 0, 0, 0)}]}, refs))
    return r
