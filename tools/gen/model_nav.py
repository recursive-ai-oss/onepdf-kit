"""`model` cases: outlines, destinations, named destinations, actions, links, annotations and viewer preferences."""

from __future__ import annotations

import datetime as dt

from .model_common import (Skel, case, Tp, Tu, pdfdate, utc, tz, digest, flate, MEDIA, N, S, Ref, D, Rl, Dm)

ROW = {"outline": "model.outline", "dest": "model.destinations", "named": "model.destinations.named", "act": "model.actions",
       "links": "model.links", "ann": "model.annotations", "flags": "model.annotations.flags",
       "alinks": "model.annotations.links", "ap": "model.annotations.appearance", "att": "model.annotations.attached",
       "vp": "model.viewerprefs", "vpw": "model.viewerprefs.window", "vpp": "model.viewerprefs.print",
       "vpa": "model.viewerprefs.areas"}

OUTLINE = "ISO 32000-2 12.3.3 (document outline, Tables 150 and 151)"
DEST = "ISO 32000-2 12.3.2.2 (explicit destinations, Table 149)"
ACTION = "ISO 32000-2 12.6 (actions)"
ANNOT = "ISO 32000-2 12.5.2 (annotation dictionaries, Table 168)"
FIRST_PAGE = 3     # page objects of a Skel are numbered from 3


def pages(n=3):
    return [{"MediaBox": MEDIA} for _ in range(n)]


# -- destinations -----------------------------------------------------------------------------------------

FITS = {  # fit name -> parameter names in file order
    "XYZ": ("left", "top", "zoom"), "Fit": (), "FitH": ("top",), "FitV": ("left",), "FitR": ("left", "bottom", "right", "top"),
    "FitB": (), "FitBH": ("top",), "FitBV": ("left",),
}


def dest(page_index: int, fit: str, *params):
    """(PDF array, expected destination) for an explicit destination on page `page_index` of a Skel."""
    arr = [Ref(FIRST_PAGE + page_index), N(fit)] + [None if p is None else p for p in params]
    exp = {"fit": fit, "page": page_index, "remote": False, "structure": False}
    for k, v in zip(FITS[fit], params):
        exp[k] = v["real"] if isinstance(v, dict) else v
    return arr, exp


def _ser_nulls(v):
    return v


# -- outline construction ---------------------------------------------------------------------------------

def build_outline(s: Skel, items: list, root=30, start=31):
    """items: dicts {title, children, open, F, C, Dest, A, extra}. Writes the outline objects into `s`; returns the
    expectation tree and the next free object number."""
    counter = [start]

    def make(item_list, parent):
        nums = []
        for it in item_list:
            nums.append(counter[0])
            counter[0] += 1
        built = []
        for i, (it, n) in enumerate(zip(item_list, nums)):
            d = {"Title": it["title_pdf"], "Parent": Ref(parent)}
            if i > 0:
                d["Prev"] = Ref(nums[i - 1])
            if i + 1 < len(nums):
                d["Next"] = Ref(nums[i + 1])
            kids_exp = []
            if it.get("children"):
                kn, kids_exp, _, _ = make(it["children"], n)
                d["First"], d["Last"] = Ref(kn[0]), Ref(kn[-1])
                d["Count"] = kid_total_all(it["children"], True) * (1 if it.get("open") else -1)
            if it.get("F"):
                d["F"] = it["F"]
            if "C" in it:
                d["C"] = it["C"]
            for k in ("Dest", "A"):
                if k in it:
                    d[k] = it[k]
            d.update(it.get("extra", {}))
            s.put(n, Dm(d))
            e = {"title": it["title"], "open": bool(it.get("open")) and bool(it.get("children")), "bold": bool(it.get("F", 0) & 2),
                 "italic": bool(it.get("F", 0) & 1), "children": kids_exp}
            if "C" in it and it["C"] is not None:
                e["color"] = [x["real"] if isinstance(x, dict) else x for x in it["C"]]
            if "dest_exp" in it:
                e["destination"] = it["dest_exp"]
            if "action_exp" in it:
                e["action"] = it["action_exp"]
            built.append(e)
        return nums, built, 0, 0

    def kid_total_all(children, visible_only=False):
        n = 0
        for c in children:
            n += 1
            if c.get("children") and (c.get("open") or not visible_only):
                n += kid_total_all(c["children"], visible_only)
        return n

    nums, exp, _, _ = make(items, root)
    top_visible = kid_total_all(items, True)
    s.put(root, D(Type=N("Outlines"), First=Ref(nums[0]), Last=Ref(nums[-1]), Count=top_visible))
    s.catalog["Outlines"] = Ref(root)
    return exp


def it(title, **kw):
    kw["title"] = title
    kw["title_pdf"] = Tp(title) if all(ord(c) < 128 for c in title) else Tu(title)
    return kw


def outline_case(add, name, items, rows, refs, pages_n=3, setup=None, named=None):
    s = Skel(pages=pages(pages_n))
    if setup:
        setup(s)
    exp = build_outline(s, items)
    add(case(f"own:model/outline/{name}", s.build(), "outline", {"items": exp}, rows, [OUTLINE] + refs))


def cases() -> list:
    out = []
    add = out.append
    cases_outline(add)
    cases_destinations(add)
    cases_named(add)
    cases_actions(add)
    cases_annotations(add)
    cases_viewerprefs(add)
    return out


def cases_outline(add):
    r = [ROW["outline"]]
    s = Skel(pages=pages())
    add(case("own:model/outline/absent", s.build(), "outline", {"items": []}, r, [OUTLINE + ": /Outlines is optional"]))
    outline_case(add, "flat-three-items", [it("One"), it("Two"), it("Three")], r, [])
    outline_case(add, "single-item", [it("Only")], r, [])
    outline_case(add, "nested-three-levels",
                 [it("A", open=True, children=[it("A1", open=True, children=[it("A1a"), it("A1b")]), it("A2")]), it("B", children=[it("B1")])], r, [])
    outline_case(add, "open-and-closed", [it("Open", open=True, children=[it("kid")]), it("Closed", children=[it("kid")])], r,
                 ["Table 150: a positive /Count means the item is open, a negative one closed"])
    outline_case(add, "leaf-has-no-open-state", [it("Leaf"), it("Parent", open=True, children=[it("c")])], r, [])
    outline_case(add, "bold-and-italic",
                 [it("plain"), it("italic", F=1), it("bold", F=2), it("both", F=3), it("high bits ignored", F=0x7C)], r,
                 ["Table 150: /F bit 1 is italic and bit 2 is bold"])
    outline_case(add, "colours",
                 [it("red", C=[Rl(1.0), Rl(0.0), Rl(0.0)]), it("grey", C=[Rl(0.5), Rl(0.5), Rl(0.5)]), it("blue", C=[0, 0, 1])], r,
                 ["Table 150: /C is the title colour as three RGB components"])
    outline_case(add, "titles-text-strings", [it("Caf\u00e9"), it("\u7b2c\u4e00\u7ae0 \u2014 intro"), it("emoji \U0001f600")], r,
                 ["ISO 32000-2 7.9.2.2: titles are text strings"])
    outline_case(add, "title-pdfdoc-bytes", [{"title": "\u2022 bullet", "title_pdf": S(bytes([0x80]) + b" bullet")}], r, [])
    outline_case(add, "deep-chain", [it("L0", open=True, children=[it("L1", open=True, children=[it("L2", open=True, children=[it("L3", open=True, children=[it("L4")])])])])], r, [])
    outline_case(add, "many-siblings", [it(f"Item {i}") for i in range(40)], r, [])
    # items with explicit destinations, one per page
    items = []
    for i in range(3):
        a, e = dest(i, "Fit")
        items.append(it(f"Page {i + 1}", Dest=a, dest_exp=e))
    outline_case(add, "destination-per-page", items, r + [ROW["dest"]], [DEST])
    # loop in /Next: A -> B -> A
    s = Skel(pages=pages())
    s.catalog["Outlines"] = Ref(30)
    s.put(30, D(Type=N("Outlines"), First=Ref(31), Last=Ref(32), Count=2))
    s.put(31, D(Title=Tp("A"), Parent=Ref(30), Next=Ref(32)))
    s.put(32, D(Title=Tp("B"), Parent=Ref(30), Prev=Ref(31), Next=Ref(31)))
    add(case("own:model/outline/loop-in-next-chain", s.build(), "outline",
             {"items": [{"title": "A", "children": []}, {"title": "B", "children": []}]}, r,
             [OUTLINE, "onepdf-csharp docs/repair.md: outlines are walked with a visited set, so a loop ends and each item is read once"]))
    # loop in /First: child points back at its parent
    s = Skel(pages=pages())
    s.catalog["Outlines"] = Ref(30)
    s.put(30, D(Type=N("Outlines"), First=Ref(31), Last=Ref(31), Count=1))
    s.put(31, D(Title=Tp("Top"), Parent=Ref(30), First=Ref(31), Last=Ref(31), Count=1))
    add(case("own:model/outline/loop-child-is-parent", s.build(), "outline", {"items": [{"title": "Top", "children": []}]}, r,
             [OUTLINE, "onepdf-csharp docs/repair.md: outlines are walked with a visited set"]))
    # shared item: one object is the child of two parents; it is read once, under the first
    s = Skel(pages=pages())
    s.catalog["Outlines"] = Ref(30)
    s.put(30, D(Type=N("Outlines"), First=Ref(31), Last=Ref(32), Count=4))
    s.put(31, D(Title=Tp("P1"), Parent=Ref(30), Next=Ref(32), First=Ref(33), Last=Ref(33), Count=1))
    s.put(32, D(Title=Tp("P2"), Parent=Ref(30), Prev=Ref(31), First=Ref(33), Last=Ref(33), Count=1))
    s.put(33, D(Title=Tp("Shared"), Parent=Ref(31)))
    add(case("own:model/outline/shared-item-read-once", s.build(), "outline",
             {"items": [{"title": "P1", "children": [{"title": "Shared"}]}, {"title": "P2", "children": []}]}, r,
             [OUTLINE, "onepdf-csharp docs/repair.md: a visited set; the first parent keeps the item"]))
    # outline item without a title
    s = Skel(pages=pages())
    s.catalog["Outlines"] = Ref(30)
    s.put(30, D(Type=N("Outlines"), First=Ref(31), Last=Ref(31), Count=1))
    s.put(31, D(Parent=Ref(30)))
    add(case("own:model/outline/item-without-title", s.build(), "outline", {"items": [{"title": "", "children": []}]}, r,
             [OUTLINE + ": /Title is required; an item without one reads as an empty title"]))
    # /Last missing: First/Next chain is enough
    s = Skel(pages=pages())
    s.catalog["Outlines"] = Ref(30)
    s.put(30, D(Type=N("Outlines"), First=Ref(31)))
    s.put(31, D(Title=Tp("A"), Parent=Ref(30), Next=Ref(32))); s.put(32, D(Title=Tp("B"), Parent=Ref(30), Prev=Ref(31)))
    add(case("own:model/outline/missing-last-and-count", s.build(), "outline", {"items": [{"title": "A"}, {"title": "B"}]}, r,
             [OUTLINE + ": /Next links give the order; /Last and /Count are redundant"]))


def cases_destinations(add):
    r = [ROW["dest"], ROW["outline"]]

    def one(name, page, fit, *params, rows=None, extra=()):
        a, e = dest(page, fit, *params)
        s = Skel(pages=pages())
        exp = build_outline(s, [it("T", Dest=a, dest_exp=e)])
        add(case(f"own:model/destinations/{name}", s.build(), "outline", {"items": exp}, rows or r, [DEST] + list(extra)))

    one("xyz-all-parameters", 1, "XYZ", 10, 150, Rl(1.5))
    one("xyz-null-left-top", 0, "XYZ", None, None, Rl(2.0))
    one("xyz-null-zoom", 2, "XYZ", 20, 180, None)
    one("xyz-all-null", 0, "XYZ", None, None, None)
    one("xyz-negative-and-real", 1, "XYZ", -5.5, Rl(100.25), 1)
    one("fit", 0, "Fit")
    one("fit-h", 1, "FitH", 175)
    one("fit-h-null-top", 1, "FitH", None)
    one("fit-v", 2, "FitV", 40)
    one("fit-r", 1, "FitR", 10, 20, 110, 120)
    one("fit-b", 0, "FitB")
    one("fit-bh", 2, "FitBH", 90)
    one("fit-bv", 1, "FitBV", 60)
    # a destination as a dictionary with /D
    a, e = dest(1, "Fit")
    s = Skel(pages=pages())
    exp = build_outline(s, [it("T", Dest=Dm({"D": a}), dest_exp=e)])
    add(case("own:model/destinations/dictionary-with-d-entry", s.build(), "outline", {"items": exp}, r,
             [DEST, "ISO 32000-2 12.3.2.3: a destination may be a dictionary whose /D entry is the array"]))
    # an item's destination as an indirect array
    s = Skel(pages=pages())
    s.put(60, a)
    exp = build_outline(s, [it("T", Dest=Ref(60), dest_exp=e)])
    add(case("own:model/destinations/indirect-array", s.build(), "outline", {"items": exp}, r, [DEST]))
    # the destination page index follows the tree order, not the object number
    nodes = {1: Dm({"Type": N("Catalog"), "Pages": Ref(2), "Outlines": Ref(30)}),
             2: Dm({"Type": N("Pages"), "Kids": [Ref(9), Ref(4)], "Count": 2, "MediaBox": MEDIA}),
             9: Dm({"Type": N("Page"), "Parent": Ref(2)}), 4: Dm({"Type": N("Page"), "Parent": Ref(2)}),
             30: D(Type=N("Outlines"), First=Ref(31), Last=Ref(32), Count=2),
             31: D(Title=Tp("to 9"), Parent=Ref(30), Next=Ref(32), Dest=[Ref(9), N("Fit")]),
             32: D(Title=Tp("to 4"), Parent=Ref(30), Prev=Ref(31), Dest=[Ref(4), N("Fit")])}
    s = Skel(); s.page_node_objs = nodes
    add(case("own:model/destinations/page-index-follows-tree-order", s.build(), "outline",
             {"items": [{"title": "to 9", "destination": {"page": 0, "fit": "Fit"}}, {"title": "to 4", "destination": {"page": 1, "fit": "Fit"}}]}, r,
             [DEST + ": the page is an indirect reference; its index is its position in the page tree"]))
    # the page is an integer index: only remote destinations use it; in the same file it is not a page
    s = Skel(pages=pages())
    exp = build_outline(s, [it("T", Dest=[Ref(99), N("Fit")], dest_exp={"fit": "Fit", "page": -1})])
    add(case("own:model/destinations/page-reference-to-nothing", s.build(), "outline", {"items": exp}, r,
             [DEST, "a destination whose page object does not exist or is not a page does not resolve to an index (-1)"]))
    # remote destination in a GoToR action: the page is an integer
    s = Skel(pages=pages())
    act = D(S=N("GoToR"), F=Tp("other.pdf"), D=[4, N("XYZ"), 10, 20, 0])
    exp = build_outline(s, [it("T", A=act, action_exp={"type": "GoToR", "file": "other.pdf", "destination": {"remote": True, "page": 4, "fit": "XYZ", "structure": False, "left": 10, "top": 20}})])
    add(case("own:model/destinations/remote-page-index", s.build(), "outline", {"items": exp}, r + [ROW["act"]],
             [DEST, "ISO 32000-2 12.6.4.3 (Table 199): in a remote go-to action the destination's page is a zero-based page number of the other file"]))
    # remote destination by name
    s = Skel(pages=pages())
    act = D(S=N("GoToR"), F=Tp("other.pdf"), D=Tp("chapter1"))
    exp = build_outline(s, [it("T", A=act, action_exp={"type": "GoToR", "file": "other.pdf", "destination": {"name": "chapter1", "remote": True}})])
    add(case("own:model/destinations/remote-named", s.build(), "outline", {"items": exp}, r + [ROW["act"]],
             [DEST, "ISO 32000-2 12.6.4.3: the destination of a remote go-to may be a name defined in the other file"]))
    # structure destination (PDF 2.0): /SD with a structure element
    s = Skel(pages=pages())
    s.put(70, D(Type=N("StructElem"), S=N("P")))
    act = D(S=N("GoTo"), SD=[Ref(70), N("XYZ"), 0, 100, 0])
    exp = build_outline(s, [it("T", A=act, action_exp={"type": "GoTo", "destination": {"structure": True, "structure_element": 70, "fit": "XYZ"}})])
    add(case("own:model/destinations/structure-destination", s.build(), "outline", {"items": exp}, r + [ROW["act"]],
             ["ISO 32000-2 12.3.2.3 (Table 151) and 12.6.4.2: a structure destination names a structure element instead of a page"], ))


def cases_named(add):
    r = [ROW["named"]]
    ref = "ISO 32000-2 12.3.2.3 (named destinations): the catalog /Dests dictionary (1.1) and the /Names /Dests name tree (1.2)"
    a0, e0 = dest(0, "Fit")
    a1, e1 = dest(1, "XYZ", 10, 190, 1)
    a2, e2 = dest(2, "FitH", 50)

    def nm(name, setup, names, resolved, extra=None, pages_n=3):
        s = Skel(pages=pages(pages_n))
        setup(s)
        add(case(f"own:model/destinations/named/{name}", s.build(), "named", {"names": names, "resolved": resolved}, r,
                 [ref] + (extra or []), args={"resolve": list(resolved) + ["missing-name"]}))

    def j(e):
        return {k: v for k, v in e.items() if k != "name"}

    def dests_dict(s):
        s.catalog["Dests"] = D(chap1=a0, chap2=a1, intro=Dm({"D": a2}))
    nm("catalog-dests-dictionary", dests_dict, ["chap1", "chap2", "intro"],
       {"chap1": j(e0), "chap2": j(e1), "intro": j(e2), "missing-name": None}, ["12.3.2.3: a /Dests entry is an array or a dictionary with /D"])

    def tree_flat(s):
        s.catalog["Names"] = D(Dests=D(Names=[Tp("alpha"), a0, Tp("beta"), a1, Tp("gamma"), Dm({"D": a2})]))
    nm("name-tree-flat", tree_flat, ["alpha", "beta", "gamma"], {"alpha": j(e0), "beta": j(e1), "gamma": j(e2), "missing-name": None})

    def tree_kids(s):
        s.put(50, D(Names=[Tp("a"), a0, Tp("b"), a1], Limits=[Tp("a"), Tp("b")]))
        s.put(51, D(Names=[Tp("c"), a2, Tp("d"), a0], Limits=[Tp("c"), Tp("d")]))
        s.put(52, D(Kids=[Ref(50), Ref(51)], Limits=[Tp("a"), Tp("d")]))
        s.catalog["Names"] = D(Dests=Ref(52))
    nm("name-tree-with-kids", tree_kids, ["a", "b", "c", "d"], {"a": j(e0), "b": j(e1), "c": j(e2), "d": j(e0), "missing-name": None},
       ["ISO 32000-2 7.9.6: a name tree's intermediate nodes carry /Kids and /Limits, leaves carry /Names"])

    def tree_deep(s):
        s.put(50, D(Names=[Tp("x"), a1], Limits=[Tp("x"), Tp("x")]))
        s.put(51, D(Kids=[Ref(50)], Limits=[Tp("x"), Tp("x")]))
        s.put(52, D(Kids=[Ref(51)], Limits=[Tp("x"), Tp("x")]))
        s.catalog["Names"] = D(Dests=Ref(52))
    nm("name-tree-three-levels", tree_deep, ["x"], {"x": j(e1), "missing-name": None})

    def both(s):
        s.catalog["Dests"] = D(old=a0)
        s.catalog["Names"] = D(Dests=D(Names=[Tp("new"), a1]))
    nm("both-sources-are-merged", both, ["new", "old"], {"old": j(e0), "new": j(e1), "missing-name": None},
       ["12.3.2.3: a file may carry both the /Dests dictionary and the name tree; a name is looked up in either"])

    def names_utf16(s):
        s.catalog["Names"] = D(Dests=D(Names=[Tu("\u7ae0\u4e00"), a0, Tp("plain"), a1]))
    nm("name-in-utf16", names_utf16, ["plain", "\u7ae0\u4e00"], {"\u7ae0\u4e00": j(e0), "plain": j(e1), "missing-name": None})

    def none_(s):
        pass
    nm("no-destinations", none_, [], {"missing-name": None})

    def dangling(s):
        s.catalog["Dests"] = D(ok=a0, bad=[Ref(77), N("Fit")])
    nm("destination-to-missing-page", dangling, ["bad", "ok"], {"ok": j(e0), "bad": {"page": -1, "fit": "Fit"}, "missing-name": None},
       ["a named destination whose page object is not in the file still exists but resolves to no page (-1)"])

    # outline items that use the names: by string through the tree, by name object through /Dests
    s = Skel(pages=pages())
    s.catalog["Dests"] = D(oldname=a2)
    s.catalog["Names"] = D(Dests=D(Names=[Tp("treename"), a1]))
    exp = build_outline(s, [it("by string", Dest=Tp("treename"), dest_exp=j(e1)), it("by name object", Dest=N("oldname"), dest_exp=j(e2)),
                            it("by action", A=D(S=N("GoTo"), D=Tp("treename")), action_exp={"type": "GoTo", "destination": j(e1)})])
    add(case("own:model/destinations/named/outline-items-resolve-names", s.build(), "outline", {"items": exp}, [ROW["named"], ROW["outline"]],
             [OUTLINE, ref, "12.3.2.3: a destination given as a string is looked up in the name tree, one given as a name in /Dests"]))


def cases_actions(add):
    r = [ROW["act"], ROW["outline"]]
    ref = ACTION + " (Table 196 and following)"

    def act(name, a, exp, extra=None, setup=None, rows=None):
        s = Skel(pages=pages())
        if setup:
            setup(s)
        items = build_outline(s, [it("T", A=a, action_exp=exp)])
        add(case(f"own:model/actions/{name}", s.build(), "outline", {"items": items}, rows or r, [ref] + (extra or [])))

    a1, e1 = dest(1, "Fit")
    act("goto-array", D(S=N("GoTo"), D=a1), {"type": "GoTo", "destination": e1})
    act("uri", D(S=N("URI"), URI=Tp("https://example.com/a?b=c")), {"type": "URI", "uri": "https://example.com/a?b=c"},
        ["ISO 32000-2 12.6.4.7 (Table 206): the URI is a 7-bit ASCII string"])
    act("uri-non-ascii-text", D(S=N("URI"), URI=S(b"https://example.com/caf%C3%A9")), {"type": "URI", "uri": "https://example.com/caf%C3%A9"})
    act("goto-remote", D(S=N("GoToR"), F=Tp("other.pdf"), D=[0, N("Fit")], NewWindow=True),
        {"type": "GoToR", "file": "other.pdf", "destination": {"remote": True, "page": 0, "fit": "Fit"}},
        ["ISO 32000-2 12.6.4.3 (Table 199)"])
    act("goto-remote-file-spec-dictionary", D(S=N("GoToR"), F=D(Type=N("Filespec"), F=Tp("legacy.pdf"), UF=Tu("nuevo.pdf")), D=[2, N("Fit")]),
        {"type": "GoToR", "file": "nuevo.pdf", "destination": {"remote": True, "page": 2}},
        ["ISO 32000-2 7.11.3 (Table 43): UF, the Unicode file name, is preferred over F"])
    act("launch-file", D(S=N("Launch"), F=Tp("readme.txt")), {"type": "Launch", "file": "readme.txt"}, ["ISO 32000-2 12.6.4.5 (Table 203)"])
    act("launch-file-spec", D(S=N("Launch"), F=D(Type=N("Filespec"), F=Tp("run.sh"))), {"type": "Launch", "file": "run.sh"})
    for n in ("NextPage", "PrevPage", "FirstPage", "LastPage"):
        act(f"named-{n.lower()}", D(S=N("Named"), N=N(n)), {"type": "Named", "named": n}, ["ISO 32000-2 12.6.4.12 (Table 211)"])
    act("named-custom", D(S=N("Named"), N=N("Print")), {"type": "Named", "named": "Print"})
    act("javascript-string", D(S=N("JavaScript"), JS=Tp("app.alert('hi');")), {"type": "JavaScript", "javascript": "app.alert('hi');"},
        ["ISO 32000-2 12.6.4.17 (Table 217): /JS is a text string or a stream; the script is data and is never run"])
    js_stream = b"var x = 1;\nthis.print();"
    act("javascript-stream", D(S=N("JavaScript"), JS=Ref(80)), {"type": "JavaScript", "javascript": js_stream.decode()},
        setup=lambda s: s.stream(80, {}, js_stream))
    act("javascript-utf16", D(S=N("JavaScript"), JS=Tu("app.alert('\u00e9');")), {"type": "JavaScript", "javascript": "app.alert('\u00e9');"})
    act("javascript-flate-stream", D(S=N("JavaScript"), JS=Ref(80)), {"type": "JavaScript", "javascript": js_stream.decode()},
        setup=lambda s: s.stream(80, {"Filter": N("FlateDecode")}, flate(js_stream), js_stream, ["FlateDecode"]))
    for t in ("SubmitForm", "ResetForm", "ImportData", "Hide", "SetOCGState", "Thread", "Sound", "Movie", "Rendition", "GoTo3DView"):
        act(f"other-type-{t.lower()}", D(S=N(t)), {"type": t}, ["the type is the action's /S name; the action is data and is never run"])
    # chains
    nxt = D(S=N("URI"), URI=Tp("http://a.example/"))
    act("next-single-dictionary", D(S=N("Named"), N=N("NextPage"), Next=nxt), {"type": "Named", "named": "NextPage", "next": [{"type": "URI", "uri": "http://a.example/"}]},
        ["ISO 32000-2 12.6.2 (Table 197): /Next is an action or an array of actions run in order"])
    act("next-array-of-two", D(S=N("Named"), N=N("NextPage"), Next=[nxt, D(S=N("Named"), N=N("LastPage"))]),
        {"type": "Named", "next": [{"type": "URI", "uri": "http://a.example/"}, {"type": "Named", "named": "LastPage"}]})
    act("next-nested-chain", D(S=N("Named"), N=N("A"), Next=D(S=N("Named"), N=N("B"), Next=D(S=N("Named"), N=N("C")))),
        {"type": "Named", "named": "A", "next": [{"type": "Named", "named": "B", "next": [{"type": "Named", "named": "C"}]}, {"type": "Named", "named": "C"}]},
        ["onepdf-csharp XML docs, PdfAction.Next: the chain is flattened, every following action listed once in order, and each listed action carries its own flattened chain"])
    act("next-indirect-array", D(S=N("Named"), N=N("A"), Next=Ref(81)), {"type": "Named", "next": [{"type": "Named", "named": "B"}, {"type": "Named", "named": "C"}]},
        setup=lambda s: (s.put(81, [D(S=N("Named"), N=N("B")), D(S=N("Named"), N=N("C"))])))
    # loop in /Next: the chain ends where it returns
    s = Skel(pages=pages())
    s.put(82, D(S=N("Named"), N=N("A"), Next=Ref(83))); s.put(83, D(S=N("Named"), N=N("B"), Next=Ref(82)))
    items = build_outline(s, [it("T", A=Ref(82), action_exp={"type": "Named", "named": "A", "next": [{"type": "Named", "named": "B"}]})])
    add(case("own:model/actions/next-loop-ends", s.build(), "outline", {"items": items}, r,
             [ref, "onepdf-csharp docs/repair.md: action chains are walked with a visited set"]))


def annot_dict(subtype, **kw):
    d = {"Type": N("Annot"), "Subtype": N(subtype), "Rect": [10, 20, 110, 60]}
    d.update(kw)
    return d


def ann_case(add, name, annots, want_annots, rows, refs, setup=None, links=None, pages_n=1, page_extra=None, view="annotations", prefix="annotations"):
    s = Skel(pages=pages(pages_n))
    s.pages[0]["Annots"] = [Ref(100 + i) for i in range(len(annots))]
    for i, a in enumerate(annots):
        s.put(100 + i, Dm(a))
    if setup:
        setup(s)
    pg = [{"index": 0, "annotations": want_annots}]
    if links is not None:
        pg[0]["links"] = links
    for i in range(1, pages_n):
        pg.append({"index": i, "annotations": []})
    add(case(f"own:model/{prefix}/{name}", s.build(), view, {"pages": pg}, rows, [ANNOT] + refs))


SUBTYPES = ["Text", "Link", "FreeText", "Line", "Square", "Circle", "Polygon", "PolyLine", "Highlight", "Underline", "Squiggly",
            "StrikeOut", "Stamp", "Caret", "Ink", "Popup", "FileAttachment", "Sound", "Movie", "Widget", "Screen", "PrinterMark",
            "TrapNet", "Watermark", "3D", "Redact", "RichMedia"]


def cases_annotations(add):
    r = [ROW["ann"]]
    when = dt.datetime(2021, 3, 4, 5, 6, 7, tzinfo=tz(-5))
    for st in SUBTYPES:
        a = annot_dict(st, Contents=Tu("Note \u00e9"), T=Tp("An Author"), NM=Tp("id-" + st), C=[Rl(1.0), Rl(0.5), Rl(0.0)], F=4,
                       M=S(pdfdate(when)))
        want = {"subtype": st, "rect": [10, 20, 110, 60], "contents": "Note \u00e9", "title": "An Author", "name": "id-" + st,
                "color": [1, 0.5, 0], "flags": 4, "modified": utc(when), "page": 0}
        ann_case(add, f"subtype-{st.lower()}", [a], [want], r, ["ISO 32000-2 12.5.6 (annotation types, Table 171)"], prefix="annotations/subtypes")
    # common keys one by one
    ann_case(add, "rect-reversed-corners", [annot_dict("Square", Rect=[110, 60, 10, 20])], [{"rect": [10, 20, 110, 60]}], r,
             ["ISO 32000-2 7.9.5: any two opposite corners"], prefix="annotations/keys")
    ann_case(add, "rect-reals", [annot_dict("Square", Rect=[Rl(10.5), Rl(20.25), Rl(110.75), Rl(60.0)])], [{"rect": [10.5, 20.25, 110.75, 60]}], r, [], prefix="annotations/keys")
    ann_case(add, "contents-pdfdoc", [annot_dict("Text", Contents=S(b"Caf\xe9 \x80"))], [{"contents": "Caf\u00e9 \u2022"}], r, [], prefix="annotations/keys")
    ann_case(add, "contents-utf16", [annot_dict("Text", Contents=Tu("\u65e5\u672c\u8a9e"))], [{"contents": "\u65e5\u672c\u8a9e"}], r, [], prefix="annotations/keys")
    ann_case(add, "contents-with-line-breaks", [annot_dict("Text", Contents=S(b"line one\rline two\nline three"))], [{"contents": "line one\rline two\nline three"}], r,
             ["ISO 32000-2 12.5.2 (Table 168): /Contents is text; line breaks are kept as written"], prefix="annotations/keys")
    ann_case(add, "contents-absent", [annot_dict("Text")], [{"contents": None, "title": None, "name": None, "modified": None, "flags": 0}], r, [], prefix="annotations/keys")
    ann_case(add, "title-utf16", [annot_dict("Text", T=Tu("\u0410\u0432\u0442\u043e\u0440"))], [{"title": "\u0410\u0432\u0442\u043e\u0440"}], r, [], prefix="annotations/keys")
    ann_case(add, "name-text", [annot_dict("Text", NM=Tp("unique-1"))], [{"name": "unique-1"}], r, [], prefix="annotations/keys")
    for label, c, want in (("gray", [Rl(0.25)], [0.25]), ("rgb", [1, 0, Rl(0.5)], [1, 0, 0.5]), ("cmyk", [0, Rl(0.5), 1, Rl(0.25)], [0, 0.5, 1, 0.25]), ("transparent-empty-array", [], [])):
        ann_case(add, f"color-{label}", [annot_dict("Square", C=c)], [{"color": want}], r,
                 ["ISO 32000-2 12.5.2 (Table 168): /C has 0, 1, 3 or 4 numbers (transparent, gray, RGB, CMYK)"], prefix="annotations/keys")
    ann_case(add, "color-absent", [annot_dict("Square")], [{"color": None}], r, [], prefix="annotations/keys")
    for label, raw, want in (("offset", pdfdate(when), utc(when)), ("z", b"D:20201231235959Z", "2020-12-31T23:59:59Z"),
                             ("date-only", b"D:20200102Z", "2020-01-02T00:00:00Z"), ("not-a-date-text", b"Tuesday", None)):
        ann_case(add, f"modified-{label}", [annot_dict("Square", M=S(raw))], [{"modified": want}], r,
                 ["ISO 32000-2 12.5.2 (Table 168): /M is a date or, in older files, text that is not a date"], prefix="annotations/keys")
    ann_case(add, "quadpoints-markup", [annot_dict("Highlight", QuadPoints=[10, 60, 110, 60, 10, 20, 110, 20, 10, 100, 110, 100, 10, 70, 110, 70])],
             [{"quad_points": [10, 60, 110, 60, 10, 20, 110, 20, 10, 100, 110, 100, 10, 70, 110, 70]}], r,
             ["ISO 32000-2 12.5.6.10 (Table 182): eight numbers per quadrilateral"], prefix="annotations/keys")
    ann_case(add, "quadpoints-absent", [annot_dict("Highlight")], [{"quad_points": []}], r, ["onepdf-csharp XML docs, PdfAnnotation.QuadPoints: groups of eight numbers, empty when absent; a trailing partial group is dropped"], prefix="annotations/keys")
    ann_case(add, "quadpoints-trailing-partial-group-dropped", [annot_dict("Highlight", QuadPoints=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])], [{"quad_points": [1, 2, 3, 4, 5, 6, 7, 8]}], r, ["onepdf-csharp XML docs, PdfAnnotation.QuadPoints"], prefix="annotations/keys")
    ann_case(add, "quadpoints-reals", [annot_dict("Underline", QuadPoints=[Rl(1.5), 2, 3, 4, 5, 6, 7, Rl(8.25)])], [{"quad_points": [1.5, 2, 3, 4, 5, 6, 7, 8.25]}], r, [], prefix="annotations/keys")
    # popup
    ann_case(add, "popup-reference", [annot_dict("Text", Contents=Tp("note"), Popup=Ref(101), Open=True), annot_dict("Popup", Parent=Ref(100), Rect=[120, 20, 220, 80])],
             [{"subtype": "Text", "popup": 101}, {"subtype": "Popup"}], r, ["ISO 32000-2 12.5.6.14 (Table 183): the pop-up annotation of a markup annotation"], prefix="annotations/keys")
    ann_case(add, "popup-absent", [annot_dict("Text")], [{"popup": None}], r, [], prefix="annotations/keys")
    # owning page
    s = Skel(pages=pages(3))
    for pg, n in ((0, 100), (1, 101), (2, 102)):
        s.pages[pg]["Annots"] = [Ref(n)]
        s.put(n, Dm(annot_dict("Square", Contents=Tp(f"on page {pg}"))))
    add(case("own:model/annotations/keys/owning-page", s.build(), "annotations",
             {"pages": [{"index": i, "annotations": [{"contents": f"on page {i}", "page": i}]} for i in range(3)]}, r, [ANNOT]))
    # lists
    ann_case(add, "order-is-array-order", [annot_dict("Text", Contents=Tp("a")), annot_dict("Square", Contents=Tp("b")), annot_dict("Circle", Contents=Tp("c"))],
             [{"contents": "a"}, {"contents": "b"}, {"contents": "c"}], r, [], prefix="annotations/keys")
    s = Skel(pages=pages(1)); s.pages[0]["Annots"] = Ref(110)
    s.put(110, [Ref(111), Ref(112)]); s.put(111, Dm(annot_dict("Text", Contents=Tp("x")))); s.put(112, Dm(annot_dict("Text", Contents=Tp("y"))))
    add(case("own:model/annotations/keys/indirect-annots-array", s.build(), "annotations",
             {"pages": [{"index": 0, "annotations": [{"contents": "x"}, {"contents": "y"}]}]}, r, [ANNOT + "; 7.7.3.3 (Table 31): /Annots is an array, possibly indirect"]))
    s = Skel(pages=pages(1)); s.pages[0]["Annots"] = [Ref(111), 5, Ref(150), Ref(112)]
    s.put(111, Dm(annot_dict("Text", Contents=Tp("x")))); s.put(112, Dm(annot_dict("Text", Contents=Tp("y"))))
    add(case("own:model/annotations/keys/non-dictionary-entries-skipped", s.build(), "annotations",
             {"pages": [{"index": 0, "annotations": [{"contents": "x"}, {"contents": "y"}]}]}, r,
             [ANNOT, "an entry of /Annots that is a number or points at nothing is not an annotation and is skipped"]))
    s = Skel(pages=pages(1))
    add(case("own:model/annotations/keys/no-annots", s.build(), "annotations", {"pages": [{"index": 0, "annotations": [], "links": []}]}, r, [ANNOT]))
    # the same annotation twice in /Annots is reported twice? skip: undefined
    # flags: each bit
    names = ["Invisible", "Hidden", "Print", "NoZoom", "NoRotate", "NoView", "ReadOnly", "Locked", "ToggleNoView", "LockedContents"]
    for k, n in enumerate(names):
        ann_case(add, f"bit-{k + 1}-{n.lower()}", [annot_dict("Square", F=1 << k)], [{"flags": 1 << k}], [ROW["flags"]],
                 ["ISO 32000-2 12.5.3 (Table 167): annotation flag bit " + str(k + 1) + " is " + n], prefix="annotations/flags")
    ann_case(add, "all-ten-bits", [annot_dict("Square", F=1023)], [{"flags": 1023}], [ROW["flags"]], ["ISO 32000-2 12.5.3 (Table 167)"], prefix="annotations/flags")
    ann_case(add, "print-and-locked", [annot_dict("Square", F=4 | 128)], [{"flags": 132}], [ROW["flags"]], ["ISO 32000-2 12.5.3 (Table 167)"], prefix="annotations/flags")
    ann_case(add, "absent-is-zero", [annot_dict("Square")], [{"flags": 0}], [ROW["flags"]], ["ISO 32000-2 12.5.3: /F defaults to 0"], prefix="annotations/flags")

    # links on a page
    a1, e1 = dest(1, "XYZ", 0, 200, 0)
    lk = [
        annot_dict("Link", Dest=a1, Border=[0, 0, 0]),
        annot_dict("Link", A=D(S=N("URI"), URI=Tp("https://example.com/"))),
        annot_dict("Link", A=D(S=N("GoTo"), D=a1)),
        annot_dict("Text", Contents=Tp("not a link")),
        annot_dict("Link", A=D(S=N("Named"), N=N("NextPage"))),
        annot_dict("Link"),
    ]
    want = [
        {"subtype": "Link", "destination": {"page": 1, "fit": "XYZ", "left": 0, "top": 200}, "uri": None, "action": None},
        {"subtype": "Link", "uri": "https://example.com/", "action": {"type": "URI", "uri": "https://example.com/"}, "destination": None},
        {"subtype": "Link", "action": {"type": "GoTo", "destination": {"page": 1, "fit": "XYZ"}}},
        {"subtype": "Text"},
        {"subtype": "Link", "action": {"type": "Named", "named": "NextPage"}},
        {"subtype": "Link", "action": None, "destination": None, "uri": None},
    ]
    links = [want[0], want[1], want[2], want[4], want[5]]
    ann_case(add, "mixed-link-kinds", lk, want, [ROW["links"], ROW["alinks"]], ["ISO 32000-2 12.5.6.5 (link annotations, Table 176)"], links=links, pages_n=3, prefix="links")
    ann_case(add, "no-links-among-annotations", [annot_dict("Text"), annot_dict("Square")], [{"subtype": "Text"}, {"subtype": "Square"}], [ROW["links"]],
             ["ISO 32000-2 12.5.6.5: the links of a page are its /Subtype /Link annotations"], links=[], prefix="links")
    ann_case(add, "link-with-named-destination", [annot_dict("Link", Dest=Tp("chap"))], [{"subtype": "Link", "destination": {"page": 2, "fit": "Fit"}}], [ROW["links"], ROW["alinks"]],
             [DEST], setup=lambda s: s.catalog.update({"Dests": D(chap=[Ref(5), N("Fit")])}), links=[{"destination": {"page": 2, "fit": "Fit"}}], pages_n=3, prefix="links")
    ann_case(add, "link-javascript-action", [annot_dict("Link", A=D(S=N("JavaScript"), JS=Tp("x=1")))],
             [{"action": {"type": "JavaScript", "javascript": "x=1"}}], [ROW["links"], ROW["alinks"]], [ACTION], links=[{"action": {"type": "JavaScript", "javascript": "x=1"}}], prefix="links")
    ann_case(add, "widget-with-action-is-not-a-link", [annot_dict("Widget", A=D(S=N("URI"), URI=Tp("http://w.example/")))],
             [{"subtype": "Widget", "uri": "http://w.example/"}], [ROW["links"], ROW["alinks"]], [ACTION], links=[], prefix="links")

    # appearance
    n1, n2, n3 = b"0 0 1 rg 0 0 50 50 re f", b"1 0 0 rg 0 0 50 50 re f", b"0 1 0 rg 0 0 50 50 re f"
    ap_stream = lambda b: {"Type": N("XObject"), "Subtype": N("Form"), "BBox": [0, 0, 50, 50]}

    def ap_setup(streams):
        def f(s):
            for n, b in streams.items():
                s.stream(n, ap_stream(b), b)
        return f
    ar = ["ISO 32000-2 12.5.5 (appearance streams): /AP holds /N, /R and /D; each is a stream or a dictionary of states selected by /AS"]
    ann_case(add, "none", [annot_dict("Square")], [{"has_appearance": False, "appearance": {"normal": None, "rollover": None, "down": None}}], [ROW["ap"]], ar, prefix="annotations/appearance")
    ann_case(add, "normal-only", [annot_dict("Square", AP=D(N=Ref(120)))], [{"has_appearance": True, "appearance": {"normal": digest(n1), "rollover": None, "down": None}}],
             [ROW["ap"]], ar, setup=ap_setup({120: n1}), prefix="annotations/appearance")
    ann_case(add, "normal-rollover-down", [annot_dict("Square", AP=D(N=Ref(120), R=Ref(121), D=Ref(122)))],
             [{"has_appearance": True, "appearance": {"normal": digest(n1), "rollover": digest(n2), "down": digest(n3)}}], [ROW["ap"]], ar,
             setup=ap_setup({120: n1, 121: n2, 122: n3}), prefix="annotations/appearance")
    ann_case(add, "state-dictionary-selected-by-as", [annot_dict("Widget", AP=D(N=D(On=Ref(120), Off=Ref(121)), D=D(On=Ref(122), Off=Ref(121))), AS=N("On"))],
             [{"has_appearance": True, "appearance": {"normal": digest(n1), "down": digest(n3)}}], [ROW["ap"]], ar + ["12.5.5: /AS names the state whose stream is used"],
             setup=ap_setup({120: n1, 121: n2, 122: n3}), prefix="annotations/appearance")
    ann_case(add, "state-dictionary-other-state", [annot_dict("Widget", AP=D(N=D(On=Ref(120), Off=Ref(121))), AS=N("Off"))],
             [{"appearance": {"normal": digest(n2)}}], [ROW["ap"]], ar, setup=ap_setup({120: n1, 121: n2}), prefix="annotations/appearance")
    ann_case(add, "empty-ap-dictionary", [annot_dict("Square", AP=D())], [{"has_appearance": True, "appearance": {"normal": None}}], [ROW["ap"]], ar + ["onepdf-csharp XML docs, PdfAnnotation.HasAppearance: true when the annotation has an /AP dictionary, whatever it holds"], prefix="annotations/appearance")
    ann_case(add, "flate-stream-is-decoded", [annot_dict("Square", AP=D(N=Ref(120)))], [{"appearance": {"normal": digest(n1)}}], [ROW["ap"]], ar,
             setup=lambda s: s.stream(120, {**ap_stream(n1), "Filter": N("FlateDecode")}, flate(n1), n1, ["FlateDecode"]), prefix="annotations/appearance")
    ann_case(add, "ap-indirect-dictionary", [annot_dict("Square", AP=Ref(130))], [{"has_appearance": True, "appearance": {"normal": digest(n1)}}], [ROW["ap"]], ar,
             setup=lambda s: (s.put(130, D(N=Ref(120))), s.stream(120, ap_stream(n1), n1)), prefix="annotations/appearance")

    # annotation destination / action / uri (the annotation's own)
    ann_case(add, "own-destination-array", [annot_dict("Link", Dest=a1)], [{"destination": {"page": 1, "fit": "XYZ", "left": 0, "top": 200}}], [ROW["alinks"]],
             [DEST], pages_n=3, prefix="annotations/links")
    ann_case(add, "own-uri-action", [annot_dict("Link", A=D(S=N("URI"), URI=Tp("mailto:a@example.com")))], [{"uri": "mailto:a@example.com", "action": {"type": "URI", "uri": "mailto:a@example.com"}}],
             [ROW["alinks"]], [ACTION], prefix="annotations/links")
    ann_case(add, "own-action-chain", [annot_dict("Link", A=D(S=N("Named"), N=N("NextPage"), Next=D(S=N("Named"), N=N("LastPage"))))],
             [{"action": {"type": "Named", "named": "NextPage", "next": [{"type": "Named", "named": "LastPage"}]}}], [ROW["alinks"]], [ACTION], prefix="annotations/links")
    ann_case(add, "own-goto-named-destination", [annot_dict("Link", A=D(S=N("GoTo"), D=N("namedA")))], [{"action": {"type": "GoTo", "destination": {"page": 0, "fit": "Fit"}}}],
             [ROW["alinks"]], [DEST], setup=lambda s: s.catalog.update({"Dests": D(namedA=[Ref(3), N("Fit")])}), prefix="annotations/links")
    ann_case(add, "none", [annot_dict("Text")], [{"destination": None, "action": None, "uri": None}], [ROW["alinks"]], [ANNOT], prefix="annotations/links")


# -- viewer preferences -----------------------------------------------------------------------------------

def cases_viewerprefs(add):
    ref = "ISO 32000-2 12.2 (Table 147, viewer preferences dictionary)"

    def vp(name, prefs, want, rows, extra=None, version="1.7"):
        s = Skel(pages=pages(5), catalog={"ViewerPreferences": Dm(prefs)}, version=version)
        add(case(f"own:model/viewerprefs/{name}", s.build(), "viewerprefs", dict(want, present=True), rows, [ref] + (extra or [])))

    s = Skel(pages=pages())
    add(case("own:model/viewerprefs/absent", s.build(), "viewerprefs", {"present": False}, [ROW["vp"]], [ref + ": the dictionary is optional"]))
    vp("empty-dictionary", {}, {"dictionary": {}, "center_window": None, "duplex": None, "num_copies": None}, [ROW["vp"]])
    vp("dictionary-keeps-unknown-entries", {"HideToolbar": True, "Direction": N("R2L"), "Enforce": [N("PrintScaling")], "Custom": 7},
       {"hide_toolbar": True, "dictionary": {"HideToolbar": True, "Direction": {"name": "R2L"}, "Enforce": [{"name": "PrintScaling"}], "Custom": 7}},
       [ROW["vp"]], ["onepdf-csharp docs/print-preferences.md: .Dictionary is the raw dictionary with every entry, including ones not modelled"])
    for key, field in (("HideToolbar", "hide_toolbar"), ("HideMenubar", "hide_menubar"), ("HideWindowUI", "hide_window_ui"),
                       ("FitWindow", "fit_window"), ("CenterWindow", "center_window"), ("DisplayDocTitle", "display_doc_title")):
        for v in (True, False):
            vp(f"window-{field.replace('_', '-')}-{'true' if v else 'false'}", {key: v}, {field: v}, [ROW["vpw"]], [])
    vp("window-all-true", {k: True for k in ("HideToolbar", "HideMenubar", "HideWindowUI", "FitWindow", "CenterWindow", "DisplayDocTitle")},
       {k: True for k in ("hide_toolbar", "hide_menubar", "hide_window_ui", "fit_window", "center_window", "display_doc_title")}, [ROW["vpw"]])
    vp("window-absent-flags-are-null", {"HideToolbar": True}, {"hide_toolbar": True, "hide_menubar": None, "fit_window": None, "display_doc_title": None}, [ROW["vpw"]])
    vp("window-wrong-type-is-null", {"HideToolbar": 1, "FitWindow": N("Yes"), "CenterWindow": True}, {"hide_toolbar": None, "fit_window": None, "center_window": True}, [ROW["vpw"]],
       ["onepdf-csharp docs/print-preferences.md: a value of the wrong type is left null"])
    for v in ("None", "AppDefault"):
        vp(f"print-scaling-{v.lower()}", {"PrintScaling": N(v)}, {"print_scaling": v}, [ROW["vpp"]], [], version="1.6")
    vp("print-scaling-unknown-name-is-null", {"PrintScaling": N("Fancy")}, {"print_scaling": None}, [ROW["vpp"]], ["onepdf-csharp docs/print-preferences.md: an unknown name is left null"])
    for v in ("Simplex", "DuplexFlipShortEdge", "DuplexFlipLongEdge"):
        vp(f"duplex-{v.lower()}", {"Duplex": N(v)}, {"duplex": v}, [ROW["vpp"]], [], version="1.7")
    vp("duplex-unknown-name-is-null", {"Duplex": N("Both")}, {"duplex": None}, [ROW["vpp"]])
    vp("num-copies", {"NumCopies": 3}, {"num_copies": 3}, [ROW["vpp"]])
    vp("num-copies-one", {"NumCopies": 1}, {"num_copies": 1}, [ROW["vpp"]])
    vp("pick-tray-true", {"PickTrayByPDFSize": True}, {"pick_tray_by_pdf_size": True}, [ROW["vpp"]])
    vp("pick-tray-false", {"PickTrayByPDFSize": False}, {"pick_tray_by_pdf_size": False}, [ROW["vpp"]])
    vp("page-range-single", {"PrintPageRange": [1, 3]}, {"print_page_range": [[1, 3]]}, [ROW["vpp"]],
       ["ISO 32000-2 Table 147: /PrintPageRange is pairs of first and last page, the first page being 1"], version="1.7")
    vp("page-range-pairs", {"PrintPageRange": [1, 1, 3, 3, 5, 5]}, {"print_page_range": [[1, 1], [3, 3], [5, 5]]}, [ROW["vpp"]])
    vp("page-range-wide-and-single", {"PrintPageRange": [1, 2, 4, 5]}, {"print_page_range": [[1, 2], [4, 5]]}, [ROW["vpp"]])
    vp("page-range-odd-length-is-null", {"PrintPageRange": [1, 3, 5]}, {"print_page_range": None}, [ROW["vpp"]], ["onepdf-csharp docs/print-preferences.md: a malformed range is left null"])
    vp("page-range-absent", {"NumCopies": 2}, {"print_page_range": None}, [ROW["vpp"]])
    vp("all-print-entries", {"PrintScaling": N("None"), "Duplex": N("DuplexFlipLongEdge"), "NumCopies": 2, "PickTrayByPDFSize": True, "PrintPageRange": [2, 4]},
       {"print_scaling": "None", "duplex": "DuplexFlipLongEdge", "num_copies": 2, "pick_tray_by_pdf_size": True, "print_page_range": [[2, 4]]}, [ROW["vpp"]])
    for key, field in (("PrintArea", "print_area"), ("PrintClip", "print_clip"), ("ViewArea", "view_area"), ("ViewClip", "view_clip")):
        for box in ("MediaBox", "CropBox", "BleedBox", "TrimBox", "ArtBox"):
            vp(f"{field.replace('_', '-')}-{box.lower()}", {key: N(box)}, {field: box}, [ROW["vpa"]], ["ISO 32000-2 Table 147: the area is named by a page boundary (deprecated in 2.0)"])
    vp("area-unknown-box-is-null", {"PrintArea": N("SlugBox")}, {"print_area": None}, [ROW["vpa"]])
    vp("all-four-areas", {"PrintArea": N("TrimBox"), "PrintClip": N("BleedBox"), "ViewArea": N("ArtBox"), "ViewClip": N("CropBox")},
       {"print_area": "TrimBox", "print_clip": "BleedBox", "view_area": "ArtBox", "view_clip": "CropBox"}, [ROW["vpa"]])
    s = Skel(pages=pages(), catalog={"ViewerPreferences": Ref(40)})
    s.put(40, D(HideToolbar=True))
    add(case("own:model/viewerprefs/indirect-dictionary", s.build(), "viewerprefs", {"present": True, "hide_toolbar": True}, [ROW["vp"]], [ref]))
