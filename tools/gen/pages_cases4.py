"""Cases of the `pages` suite, optional content on import.

Page import copies the groups the copied content uses into the target's /OCProperties with their default visibility
(ISO 32000-2 8.11.4). The source documents here are built byte by byte, each page saying which page it is and which
optional-content groups it draws with; the output is read back by qpdf and judged by the `optional_content`
expectation: the groups are registered under their names with the visibility the source gave them, every group a page
uses is listed in /OCGs by object, and the target's own groups keep their state.
"""

from __future__ import annotations

from .casegen import Spec
from .pdfb import D, Dm, N, S, Ref
from .pages_cases import A5, mk
from .write_cases import PAGES5, full, inc, out, pg
from .write_docs import FONT, Built

OC_REFS = ["ISO 32000-2 8.11.4 (optional content configuration: /OCProperties, /OCGs, /D, /BaseState, /ON, /OFF)",
           "ISO 32000-2 8.11.3 (making graphical content optional: /OC on marked content, XObjects and annotations)",
           "ISO 32000-2 7.3.10 (indirect objects: copying the graph a page reaches)"]
ROW = "pages.import.optionalcontent"


def oc_doc(pages, groups, base="ON", on=(), off=(), prefix="Src", size=(300, 300)) -> Built:
    """A document whose pages draw with optional content. `groups` are names; `pages` is a list of lists of uses, each use
    `(kind, group names)` with kind `mc` (marked content), `ocmd` (marked content under a membership dictionary), `xobject`
    or `annot`. Numbers: 1 catalog, 2 page tree, 3 font, 4.. the groups, then the pages' objects."""
    from .pdfb import Doc
    doc = Doc("1.7")
    nxt = [4]

    def new():
        nxt[0] += 1
        return nxt[0] - 1

    gnum = {g: new() for g in groups}
    page_nums = [new() for _ in pages]
    content_nums = [new() for _ in pages]
    objs = []
    for i, uses in enumerate(pages):
        props, xobjs, annots, ops = {}, {}, [], []
        for j, (kind, names) in enumerate(uses):
            target = Ref(gnum[names[0]])
            if kind == "ocmd":
                m = new()
                objs.append((m, D(Type=N("OCMD"), OCGs=[Ref(gnum[n]) for n in names], P=N("AnyOn"))))
                target = Ref(m)
            x0 = 20 + 40 * j
            if kind in ("mc", "ocmd"):
                props[f"MC{j}"] = target
                ops.append(f"/OC /MC{j} BDC 0 0 1 rg {x0} 20 30 30 re f EMC")
            elif kind == "xobject":
                x = new()
                xobjs[f"Fm{j}"] = Ref(x)
                objs.append((x, ("stream", {"Type": N("XObject"), "Subtype": N("Form"), "BBox": [0, 0, 30, 30], "OC": target},
                                f"1 0 0 rg 0 0 30 30 re f".encode())))
                ops.append(f"q 1 0 0 1 {x0} 20 cm /Fm{j} Do Q")
            elif kind == "annot":
                a = new()
                objs.append((a, D(Type=N("Annot"), Subtype=N("Square"), Rect=[x0, 20, x0 + 30, 50], C=[0, 1, 0], F=4, OC=target, P=Ref(page_nums[i]))))
                annots.append(Ref(a))
        res = {"Font": D(F1=Ref(3))}
        if props:
            res["Properties"] = Dm(props)
        if xobjs:
            res["XObject"] = Dm(xobjs)
        page = {"Type": N("Page"), "Parent": Ref(2), "MediaBox": [0, 0, size[0], size[1]], "Resources": Dm(res), "Contents": Ref(content_nums[i])}
        if annots:
            page["Annots"] = annots
        objs.append((page_nums[i], Dm(page)))
        body = f"BT /F1 12 Tf 20 100 Td ({prefix} {i + 1}) Tj ET\n".encode() + "\n".join(ops).encode()
        objs.append((content_nums[i], ("stream", {}, body)))
    config = {"Order": [Ref(gnum[g]) for g in groups]}
    if base == "OFF":
        config["BaseState"] = N("OFF")
    if on:
        config["ON"] = [Ref(gnum[g]) for g in on]
    if off:
        config["OFF"] = [Ref(gnum[g]) for g in off]
    doc.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2), OCProperties=D(OCGs=[Ref(gnum[g]) for g in groups], D=Dm(config))))
    doc.put(2, 0, D(Type=N("Pages"), Kids=[Ref(p) for p in page_nums], Count=len(pages)))
    doc.put(3, 0, FONT)
    for g, n in gnum.items():
        doc.put(n, 0, D(Type=N("OCG"), Name=S(g.encode())))
    for num, val in sorted(objs, key=lambda t: t[0]):
        if isinstance(val, tuple):
            doc.put_stream(num, 0, val[1], val[2])
        else:
            doc.put(num, 0, val)
    doc.xref_table(root=1, info=None, page_count=len(pages))
    return Built(pdf=doc.finish(), pages=page_nums, nums=gnum, doc=doc)


def imp(idx, **o):
    return {"do": "import", "source": "src", "indexes": idx, **({"options": o} if o else {})}


def case(name, target, src, steps, oc, texts, save=None, extra=None, tail=None):
    base = tail if tail is not None else pg(*PAGES5)
    pages = (base or []) + [{"text": t} for t in texts]
    return mk(f"own:pages/import-oc/{name}", ROW, target, {"steps": steps, "sources": {"src": {}}, "save": save or full()},
              out(pages=pages, optional_content=oc, **(extra or {})), OC_REFS, inputs={"src": src})


def import_oc_cases() -> list[Spec]:
    r = []
    a = A5()
    one = lambda *n: ("mc", list(n))   # noqa: E731

    # visibility from the /OFF list: A drawn on, B drawn but off by default, a third group no imported page uses
    s1 = oc_doc([[one("Layer A"), one("Layer B")], [one("Layer A")], [one("Layer C")]], ["Layer A", "Layer B", "Layer C"], off=["Layer B"])
    r.append(case("marked-content-on-and-off", a, s1, [imp([0])],
                  {"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"5": ["Layer A", "Layer B"]}}, ["Src 1"]))
    r.append(case("two-pages-share-a-group", a, s1, [imp([0, 1])],
                  {"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"5": ["Layer A", "Layer B"], "6": ["Layer A"]}}, ["Src 1", "Src 2"]))
    r.append(case("only-the-chosen-pages-groups-are-used", a, s1, [imp([2])],
                  {"groups": {"Layer C": "on"}, "pages": {"5": ["Layer C"]}}, ["Src 3"]))

    # /BaseState /OFF with an /ON list
    s2 = oc_doc([[one("Layer A"), one("Layer B")]], ["Layer A", "Layer B"], base="OFF", on=["Layer A"])
    r.append(case("base-state-off-with-on-list", a, s2, [imp([0])],
                  {"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"5": ["Layer A", "Layer B"]}}, ["Src 1"]))

    # the target already has groups of its own, with a different default configuration
    t = oc_doc([[one("Target T")], [one("Target U")]], ["Target T", "Target U"], off=["Target T"], prefix="Page", size=(200, 200))
    s3 = oc_doc([[one("Layer A"), one("Layer B")]], ["Layer A", "Layer B"], base="OFF", on=["Layer A"])
    r.append(case("target-keeps-its-own-groups", t, s3, [imp([0])],
                  {"groups": {"Target T": "off", "Target U": "on", "Layer A": "on", "Layer B": "off"},
                   "pages": {"0": ["Target T"], "1": ["Target U"], "2": ["Layer A", "Layer B"]}}, ["Src 1"], tail=[{"text": "Page 1"}, {"text": "Page 2"}]))
    s4 = oc_doc([[one("Layer A"), one("Layer B")]], ["Layer A", "Layer B"], off=["Layer B"])
    t_off = oc_doc([[one("Target T")]], ["Target T"], base="OFF", prefix="Page", size=(200, 200))
    r.append(case("source-default-wins-over-target-base-state", t_off, s4, [imp([0])],
                  {"groups": {"Target T": "off", "Layer A": "on", "Layer B": "off"}, "pages": {"1": ["Layer A", "Layer B"]}}, ["Src 1"], tail=[{"text": "Page 1"}]))

    # other places a group is used
    s5 = oc_doc([[("ocmd", ["Layer A", "Layer B"])]], ["Layer A", "Layer B"], off=["Layer B"])
    r.append(case("membership-dictionary", a, s5, [imp([0])],
                  {"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"5": ["Layer A", "Layer B"]}}, ["Src 1"]))
    s6 = oc_doc([[("xobject", ["Layer A"]), ("xobject", ["Layer B"])]], ["Layer A", "Layer B"], off=["Layer B"])
    r.append(case("form-xobject", a, s6, [imp([0])],
                  {"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"5": ["Layer A", "Layer B"]}}, ["Src 1"]))
    s7 = oc_doc([[("annot", ["Layer A"]), ("annot", ["Layer B"])]], ["Layer A", "Layer B"], off=["Layer B"])
    r.append(case("annotation", a, s7, [imp([0])],
                  {"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"5": ["Layer A", "Layer B"]}}, ["Src 1"]))

    # save modes and same-document import
    r.append(case("incremental-save", a, s1, [imp([0])],
                  {"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"5": ["Layer A", "Layer B"]}}, ["Src 1"],
                  save=inc(), extra={"prefix_of_input": True}))
    own = oc_doc([[one("Layer A"), one("Layer B")], [one("Layer A")]], ["Layer A", "Layer B"], off=["Layer B"], prefix="Page", size=(200, 200))
    r.append(mk("own:pages/import-oc/from-the-same-document", ROW, own, {"steps": [{"do": "import", "source": "main", "indexes": [0, 1]}], "save": full()},
                out(pages=[{"text": "Page 1"}, {"text": "Page 2"}, {"text": "Page 1"}, {"text": "Page 2"}],
                    optional_content={"groups": {"Layer A": "on", "Layer B": "off"}, "pages": {"0": ["Layer A", "Layer B"], "1": ["Layer A"], "2": ["Layer A", "Layer B"], "3": ["Layer A"]}}),
                OC_REFS))
    return r
