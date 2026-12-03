"""Cases of the `structure` suite: reading the structure tree (roles, RoleMap, /K kinds, MCIDs, object references, attributes,
ParentTree), editing it, damaged trees, and removing tags. The expected shapes are what the generator wrote, read back from the
saved bytes with qpdf."""

from __future__ import annotations

from .tag_common import case, step
from .tagging_docs import N, tree
from .tagging_pdf import Name, Raw, Ref, TaggedDoc, lit, untagged

S = "structure"
OP = "struct_work"
R = "ISO 32000-2 14.7.2 (structure hierarchy), 14.7.4 (structure content), 14.7.5 (parent tree), 14.7.6 (attributes)"
ED = "structure doc: each edit keeps /K, /P, the parent tree and /StructParents consistent"
KEEP = {"visible": True}


def rich(two_pages: bool = False, **kw) -> TaggedDoc:
    d = TaggedDoc(role_map={"Para": "P"}, **kw)
    p = d.page()
    r = d.root_elem
    d.struct_extra["ClassMap"] = {"ColHead": {"O": Name("Table"), "Scope": Name("Column")}}
    h = r.add("H1", ID="h1", T="Heading title", Lang="en")
    p.line("Harbor tide tables", h)
    p.gap()
    para = r.add("Para", ActualText="A paragraph")
    p.line("First paragraph line", para)
    p.line("second paragraph line", para)
    p.gap()
    lst = r.add("L", attrs={"O": Name("List"), "ListNumbering": Name("Decimal")})
    li = lst.add("LI")
    p.line("1.", li.add("Lbl"))
    p.line("Item body", li.add("LBody"))
    p.gap()
    t = r.add("Table")
    tr = t.add("TR")
    p.cells(["Name", "Age"], [tr.add("TH", ID="c1", attrs={"O": Name("Table"), "Scope": Name("Column")}), tr.add("TH", C=Name("ColHead"))])
    tr2 = t.add("TR")
    p.cells(["Bob", "42"], [tr2.add("TD", attrs={"O": Name("Table"), "ColSpan": 1, "RowSpan": 1, "Headers": [Raw(lit("c1"))]}), tr2.add("TD")])
    p.gap()
    fig = r.add("Figure", Alt="A chart of tides")
    p.rect(100, 100, 50, 30, fig)
    p.gap(60)
    pl = r.add("P")
    p.line("Read the HTML page", pl)
    lk = pl.add("Link")
    p.link((72 + 9 * 7.2, p.y + 14.4 + 4, 72 + 13 * 7.2, p.y + 14.4 + 20), "https://example.org/", lk, contents="HTML page")
    if two_pages:
        p2 = d.page()
        p2.line("Second page text", r.add("P"))
    return d


def cases() -> list:
    o: list = []
    add = o.append
    rd = lambda: rich().finish()
    # -- reading -----------------------------------------------------------------------------------------------------
    add(case(S, OP, "read/tree-roles-rolemap-and-counts", rd(), [step("tree", text=True), step("is_tagged")], ["structure.read", "structure.istagged"], [R],
             steps_expect=[{"tree": {"element_count": 17, "is_stale": False, "role_map": {"Para": "P"}, "diagnostics": [],
                                     "elements": ["Document", "H1", "Para", "L", "LI", "Lbl", "LBody", "Table", "TR", "TH", "TH", "TR", "TD", "TD", "Figure", "P", "Link"]}},
                           {"is_tagged": True}], output=None, save={"mode": "none"}))
    add(case(S, OP, "read/a-read-only-document-reads-its-tree", rd(), [step("tree")], ["structure.read"], [R], open_={"editing": False}, save={"mode": "none"}, output=None))
    # -- nodes: every property --------------------------------------------------------------------------------------
    def node(cid, path, exp, rows=("structure.node",), why=R):
        add(case(S, OP, "node/" + cid, rd(), [step("node", path=path)], list(rows), [why], steps_expect=[{"node": [exp]}], save={"mode": "none"}))
    node("type-and-standard-type-through-the-role-map", [0, 1], {"type": "Para", "standard_type": "P", "actual_text": "A paragraph", "index": 1, "has_parent": True, "is_removed": False})
    node("id-title-and-language", [0, 0], {"type": "H1", "standard_type": "H1", "id": "h1", "title": "Heading title", "lang": "en", "text": "Harbor tide tables"})
    node("list-numbering-from-the-attribute-object", [0, 2], {"type": "L", "list_numbering": "Decimal", "attributes": [{}]})
    node("scope-from-the-attribute-and-through-a-class", [0, 3, 0, 0], {"type": "TH", "scope": "Column", "id": "c1"})
    node("scope-through-a-class-map", [0, 3, 0, 1], {"type": "TH", "scope": "Column"})
    node("spans-and-headers", [0, 3, 1, 0], {"type": "TD", "col_span": 1, "row_span": 1, "headers": ["c1"]})
    node("alt-text", [0, 4], {"type": "Figure", "alt": "A chart of tides"})
    node("the-text-of-an-element-and-everything-below-it", [0, 5], {"type": "P", "text": "Read the HTML page"})
    node("an-element-without-properties-has-none", [0, 3, 1, 1], {"type": "TD", "scope": None, "alt": None, "actual_text": None, "id": None, "headers": []})
    d = TaggedDoc(); p = d.page(); sp = d.root_elem.add("Span", E="Hypertext Markup Language"); p.line("HTML", sp)
    add(case(S, OP, "node/expansion", d.finish(), [step("node", path=[0, 0])], ["structure.node"], [R + "; /E expansion text"], steps_expect=[{"node": [{"type": "Span", "expansion": "Hypertext Markup Language"}]}], save={"mode": "none"}))
    add(case(S, OP, "node/attributes-by-owner-and-key", rd(), [step("get_attribute", path=[0, 2], owner="List", key="ListNumbering"), step("get_attribute", path=[0, 2], owner="Table", key="ListNumbering")],
             ["structure.node"], [R + "; GetAttribute(owner, key)"], steps_expect=[{"value": {"name": "Decimal"}}, {"value": None}], save={"mode": "none"}))
    # -- items ------------------------------------------------------------------------------------------------------
    add(case(S, OP, "items/parents-indexes-pages-and-content-references", rd(), [step("tree"), step("node", path=[0, 5])], ["structure.items"], [R + "; /K kinds: MCID integers, MCR dictionaries, OBJR"],
             steps_expect=[None, {"node": [{"type": "P", "page_index": 0, "children": [{"kind": "mcr", "index": 0, "has_parent": True, "is_removed": False}, {"kind": "element", "type": "Link", "index": 1}]}]}],
             save={"mode": "none"}))
    add(case(S, OP, "items/an-object-reference-names-its-annotation", rd(), [step("node", path=[0, 5, 1])], ["structure.items"], [R + "; OBJR"],
             steps_expect=[{"node": [{"type": "Link", "children": [{"kind": "objr", "is_annotation": True, "page_index": 0}]}]}], save={"mode": "none"}))
    from . import structure_cases3, structure_cases4
    return o + cases2() + structure_cases3.cases() + structure_cases4.cases()


# -- the expected tree of rich() ---------------------------------------------------------------------------------------

def base_k():
    return [
        N("H1", "0|Harbor tide tables", id="h1", title="Heading title", lang="en"),
        N("Para", "0|First paragraph line", "0|second paragraph line", actual="A paragraph"),
        N("L", N("LI", N("Lbl", "0|1."), N("LBody", "0|Item body")), list="Decimal"),
        N("Table", N("TR", N("TH", "0|Name", id="c1", scope="Column"), N("TH", "0|Age", scope="Column")),
          N("TR", N("TD", "0|Bob", colspan=1, rowspan=1, headers=["c1"]), N("TD", "0|42"))),
        N("Figure", "0|<gfx>", alt="A chart of tides"),
        N("P", "0|Read the HTML page", N("Link", "objr:0:0")),
    ]


def edit(cid, steps, rows, tr_fn, why=ED, steps_expect=None, **out):
    k = base_k()
    tr_fn(k)
    o = {"visible": True, "tree": tree(*k)}
    o.update(out)
    return case(S, OP, cid, rich().finish(), steps, rows, [R, why], steps_expect=steps_expect, output=o)


def cases2() -> list:
    o: list = []
    add = o.append
    E = "structure.edit.type"
    PR = "structure.edit.properties"
    add(edit("edit/set-type-by-name-and-by-role", [step("set_type", path=[0, 1], type="Div"), step("set_type", path=[0, 4], role="Formula")], [E],
             lambda k: (k[1].update(t="Div"), k[4].update(t="Formula")), catalog={"role_map": {"Para": "P"}}))
    add(edit("edit/map-role-then-use-the-custom-type", [step("map_role", custom="Callout", standard="Div"), step("set_type", path=[0, 1], type="Callout"), step("node", path=[0, 1])], [E],
             lambda k: k[1].update(t="Callout"), steps_expect=[None, None, {"node": [{"type": "Callout", "standard_type": "Div"}]}], catalog={"role_map": {"Para": "P", "Callout": "Div"}}))
    def props(cid, sets, mut, rows=(PR,)):
        add(edit("edit/" + cid, [step("set_prop", path=p, prop=pr, value=v) for p, pr, v in sets], list(rows), mut))
    props("alt-set-changed-and-cleared", [([0, 4], "alt", "A new description"), ([0, 0], "alt", "Heading alt"), ([0, 0], "alt", None)], lambda k: k[4].update(alt="A new description"))
    props("language-title-actual-text-and-expansion", [([0, 5], "lang", "fr"), ([0, 5], "title", "A title"), ([0, 5], "actual_text", "Read the page"), ([0, 5], "expansion", "Hypertext"), ([0, 0], "title", None), ([0, 0], "lang", None)],
          lambda k: (k[5].update(lang="fr", title="A title", actual="Read the page", exp="Hypertext"), k[0].pop("title"), k[0].pop("lang")))
    props("scope-and-spans-on-cells", [([0, 3, 1, 1], "scope", "Row"), ([0, 3, 1, 1], "col_span", 2), ([0, 3, 1, 1], "row_span", 3), ([0, 3, 0, 0], "scope", "Both"), ([0, 3, 1, 0], "col_span", None)],
          lambda k: (k[3]["k"][1]["k"][1].update(scope="Row", colspan=2, rowspan=3), k[3]["k"][0]["k"][0].update(scope="Both"), k[3]["k"][1]["k"][0].pop("colspan")))
    props("list-numbering", [([0, 2], "list_numbering", "UpperRoman")], lambda k: k[2].update(list="UpperRoman"))
    add(case(S, OP, "edit/any-attribute-by-owner-and-key", rich().finish(),
             [step("set_attribute", path=[0, 5], owner="Layout", key="Placement", value="Block"), step("get_attribute", path=[0, 5], owner="Layout", key="Placement"),
              step("set_attribute", path=[0, 5], owner="Layout", key="SpaceBefore", value=12), step("get_attribute", path=[0, 5], owner="Layout", key="SpaceBefore"),
              step("get_attribute", path=[0, 5], owner="Layout", key="Missing")], [PR], [R, ED],
             steps_expect=[None, {"value": {"name": "Block"}}, None, {"value": 12}, {"value": None}], output={"visible": True, "tree": tree(*base_k())}))
    M = "structure.edit.move"
    def mv(cid, steps, mut, why=ED, **out):
        add(edit("edit/" + cid, steps, [M], mut, why, **out))
    mv("move-to-an-index-of-another-parent", [step("move", path=[0, 4], to=[0], index=0)], lambda k: k.insert(0, k.pop(4)))
    mv("move-appends-with-minus-one", [step("move", path=[0, 0], to=[0], index=-1)], lambda k: k.append(k.pop(0)))
    mv("move-a-content-item-to-another-element", [step("move", path=[0, 0, 0], to=[0, 1], index=0)], lambda k: (k[1]["k"].insert(0, k[0]["k"].pop(0)),))
    mv("move-a-label-body-into-another-item-after-the-label", [step("move", path=[0, 2, 0, 1], to=[0, 2, 0], index=0)], lambda k: k[2]["k"][0]["k"].insert(0, k[2]["k"][0]["k"].pop(1)))
    mv("remove-by-unwrapping-keeps-the-children", [step("remove", path=[0, 3, 0], mode="Unwrap")], lambda k: k[3].update(k=k[3]["k"][0]["k"] + k[3]["k"][1:]),
       steps_expect=[{"is_removed_after": True}])
    mv("remove-to-artifacts-turns-content-into-artifacts", [step("remove", path=[0, 4], mode="ToArtifacts")], lambda k: k.pop(4), "ISO 32000-2 14.8.2.2: content outside the tree is an artifact",
       steps_expect=[{"is_removed_after": True}])
    add(case(S, OP, "edit/remove-an-element-with-an-annotation-drops-its-struct-parent", rich().finish(), [step("remove", path=[0, 5, 1], mode="ToArtifacts")], [M], [R, ED],
             output={"visible": True, "annots": [[{"struct_parent": False}]], "tree": tree(*(base_k()[:5] + [N("P", "0|Read the HTML page")]))}))
    W = "structure.edit.wrap"
    add(edit("edit/wrap-children-in-a-new-element", [step("wrap", path=[0], type="Div", first=1, count=2)], [W], lambda k: k.__setitem__(slice(1, 3), [N("Div", k[1], k[2])])))
    add(case(S, OP, "edit/wrap-the-roots-children", rich().finish(), [step("wrap", path=[], type="Part", first=0, count=1)], [W], [R, ED],
             output={"visible": True, "tree": {"t": "<root>", "k": [N("Part", N("Document", *base_k()))]}}))
    add(edit("edit/insert-an-empty-element", [step("insert_child", path=[0, 3, 1], type="TD", index=1)], [W], lambda k: k[3]["k"][1]["k"].insert(1, N("TD"))))
    add(edit("edit/insert-appends-with-minus-one", [step("insert_child", path=[0], type="Div")], [W], lambda k: k.append(N("Div"))))
    # -- the parent tree --------------------------------------------------------------------------------------------
    PT = "structure.edit.parenttree"
    def kids(ctx):
        ctx.kids = True
    two = lambda: rich()
    d = rich(); pdf_kids = d.finish(tweak=kids)
    add(case(S, OP, "parenttree/flattened-to-one-leaf-on-the-first-edit", pdf_kids, [step("move", path=[0, 0, 0], to=[0, 1], index=0)], [PT], [R, ED + "; the parent tree becomes one /Nums leaf"],
             output={"parent_tree": {"flat": True}, "visible": True}, steps_expect=None))
    add(case(S, OP, "parenttree/a-tree-that-is-only-read-is-never-touched", pdf_kids, [step("tree"), step("node", path=[0, 4]), step("find_missing")], [PT], [R, "structure doc: a tree that is only read is never touched; saving it changes no byte of the structure"],
             output={"parent_tree": {"flat": False, "same_as_input": True}, "visible": True, "tree": tree(*base_k())}))
    add(case(S, OP, "parenttree/incremental-save-keeps-the-original-bytes", rich().finish(), [step("set_prop", path=[0, 4], prop="alt", value="Edited")], [PT], [R, ED + "; incremental save appends"],
             save={"mode": "incremental"}, output={"prefix_of_input": True, "visible": True}))
    add(case(S, OP, "parenttree/refresh-makes-the-old-tree-stale", rich().finish(), [step("tree"), step("refresh")], ["structure.read", PT], [R, "structure doc: after raw edits call RefreshStructureTree; the old tree is stale and reading its Children throws InvalidOperationException"],
             steps_expect=[None, {"old_is_stale": True, "old_children_throw": True, "tree": {"is_stale": False, "element_count": 17}}], save={"mode": "none"}))
    add(case(S, OP, "parenttree/removing-tags-makes-a-read-tree-stale", rich().finish(), [step("tree"), step("remove_tags"), step("refresh")], ["structure.read", PT], [R],
             steps_expect=[None, None, {"old_is_stale": True, "old_children_throw": True}], save={"mode": "none"}))
    return o
