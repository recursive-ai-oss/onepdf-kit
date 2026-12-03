"""Cases of the `tagging` suite: the happy path, the plan API, content references, artifacts, every option, the rewrite, links,
refusals and artifacts for untagged graphics. Every input is an untagged document the generator wrote; the expected tree is what
the roles and references say, read in the output as the text each element's marked content shows."""

from __future__ import annotations

from .tag_common import MC, TAGGED, PDFUA1, case, step
from .tagging_docs import ARTICLE_TREE, N, article, blocks_doc, tree
from .tagging_pdf import Name, Raw, TaggedDoc, lit, untagged

S = "tagging"
OP = "tag_work"
UA = {"mode": "full", "options": {"pdfua": {"language": "en"}}}
EXTRACT = step("extract")
H = "ISO 32000-2 14.7.2 (structure hierarchy), 14.7.4 (structure content); the tree is read from the saved bytes"


def out(tr=None, **kw) -> dict:
    o = {"visible": True, "text_same_as_input": True}
    if tr is not None:
        o["tree"] = tr
    o.update(kw)
    return o


def roles(default="P", **blocks) -> dict:
    return {"default": default, "blocks": {k.replace("b", "0:", 1) if k.startswith("b") else k: v for k, v in blocks.items()}}


def cases() -> list:
    out_: list = []
    add = out_.append
    A = lambda **kw: article(**kw).finish()

    # -- the happy path ------------------------------------------------------------------------------------------
    r = roles("P", b0="H1", b2="LI", b3="TABLE")
    add(case(S, OP, "happy/headings-paragraph-list-table", A(), [EXTRACT, step("tag", roles=r, options={"title": "Harbor tide tables", "language": "en"})],
             ["tagging.happy"], [H, "ISO 14289-1 7.4, 7.5, 7.6"], steps_expect=[None, {"asked": ["0:0", "0:1", "0:2", "0:3"], "content_sequences": 13, "artifact_sequences": 1}],
             output=out(ARTICLE_TREE, vera={"ua1": True}, pages=[{"mcids": 13, "artifacts": 1}]), save=UA))
    lines = ["Level one", "Level two", "Level three", "Level four", "Level five", "Level six"]
    add(case(S, OP, "happy/heading-levels-1-to-6", blocks_doc(lines).finish(), [EXTRACT, step("tag", roles={"default": "P", "blocks": {f"0:{i}": f"H{i + 1}" for i in range(6)}})],
             ["tagging.happy"], [H, "ISO 32000-2 14.8.4.3 (heading elements)"],
             output=out(tree(*[N(f"H{i + 1}", f"0|{ln}") for i, ln in enumerate(lines)]))))
    add(case(S, OP, "happy/figure-with-alt", blocks_doc(["Chart caption", "Plot area text"]).finish(),
             [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:1": "FIGURE:A plot of the tide"}})], ["tagging.happy"], [H, "ISO 14289-1 7.3"],
             output=out(tree(N("P", "0|Chart caption"), N("Figure", "0|Plot area text", alt="A plot of the tide")))))
    add(case(S, OP, "happy/artifact-null-and-default-roles", blocks_doc(["Kept text", "Decoration one", "Decoration two", "Decoration three"]).finish(),
             [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:1": "ARTIFACT", "0:2": "NULL", "0:3": "DEFAULT"}})], ["tagging.happy"],
             [H, "ISO 32000-2 14.8.2.2 (artifacts)"], steps_expect=[None, {"artifact_sequences": 3, "content_sequences": 1}],
             output=out(tree(N("P", "0|Kept text")), sequences=[["P", "Artifact", "Artifact", "Artifact"]])))
    add(case(S, OP, "happy/list-items-share-a-list-and-an-artifact-between-does-not-break-it",
             untagged([[["1. one"], ["Page furniture"], ["2. two"], ["Plain paragraph"], ["3. three"]]]).finish(),
             [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:0": "LI", "0:1": "ARTIFACT", "0:2": "LI", "0:3": "P", "0:4": "LI"}})], ["tagging.happy"],
             [H, "tagging doc: consecutive list items share one L; artifacts in between do not break the run; another role ends it"],
             output=out(tree(N("L", N("LI", N("Lbl", "0|1."), N("LBody", "0|one")), N("LI", N("Lbl", "0|2."), N("LBody", "0|two"))),
                             N("P", "0|Plain paragraph"), N("L", N("LI", N("Lbl", "0|3."), N("LBody", "0|three")))))))
    t2 = untagged([[[["Item", "Qty"], ["Bolt", "10"], ["Screw", "15"]]], [[["Nut", "20"], ["Washer", "30"], ["Pin", "40"]]]]).finish()
    add(case(S, OP, "happy/table-continued-over-pages", t2, [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:0": "TABLE", "1:0": "TABLE+"}})],
             ["tagging.happy"], [H, "tagging doc: TableContinued adds body rows to the table before it, also across pages"],
             output=out(tree(N("Table", N("TR", N("TH", "0|Item", scope="Column"), N("TH", "0|Qty", scope="Column")), N("TR", N("TD", "0|Bolt"), N("TD", "0|10")),
                              N("TR", N("TD", "0|Screw"), N("TD", "0|15")), N("TR", N("TD", "1|Nut"), N("TD", "1|20")), N("TR", N("TD", "1|Washer"), N("TD", "1|30")),
                              N("TR", N("TD", "1|Pin"), N("TD", "1|40")))))))
    add(case(S, OP, "happy/table-continued-without-a-table-starts-one", untagged([[[["Nut", "20"], ["Washer", "30"], ["Pin", "40"]]]]).finish(),
             [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:0": "TABLE+"}})], ["tagging.happy"], [H, "tagging doc: without a table before it, TableContinued starts a new one"],
             output=out(tree(N("Table", N("TR", N("TH", "0|Nut", scope="Column"), N("TH", "0|20", scope="Column")),
                              N("TR", N("TD", "0|Washer"), N("TD", "0|30")), N("TR", N("TD", "0|Pin"), N("TD", "0|40")))))))
    add(case(S, OP, "happy/the-role-function-is-asked-for-every-block-in-page-order", untagged([[["a one"], ["b two"], ["c three"]], [["d four"], ["e five"], ["f six"]]]).finish(),
             [EXTRACT, step("tag", roles=roles("P"))], ["tagging.happy"], [H, "tagging doc: the delegate returns a role for every block it is asked about"],
             steps_expect=[None, {"asked": ["0:0", "0:1", "0:2", "1:0", "1:1", "1:2"]}], output=None))

    # -- the plan: roles, elements and properties ----------------------------------------------------------------
    one = lambda role, **kw: step("plan_add", role=role, content=[{"kind": "block", "page": 0, "block": 0}], **kw)
    plain = ["P", "H", "H1", "H2", "H3", "H4", "H5", "H6", "Span", "Div", "Part", "Art", "Sect", "BlockQuote", "Quote", "Note", "Reference", "Code", "Form", "Caption", "Formula", "Figure"]
    per = 8
    d = untagged([[[f"Role {r}"] for r in plain[i:i + per]] for i in range(0, len(plain), per)])
    add(case(S, OP, "plan/every-grouping-and-block-role", d.finish(),
             [EXTRACT, step("plan_new")] + [step("plan_add", role=r, content=[{"kind": "block", "page": i // per, "block": i % per}]) for i, r in enumerate(plain)] + [step("apply")],
             ["tagging.plan.elements"], [H, "ISO 32000-2 14.8.4 (standard structure types)"],
             output=out(tree(*[N(r, f"{i // per}|Role {r}") for i, r in enumerate(plain)]))))
    d = untagged([[[["Head one", "Head two"], ["Cell a", "Cell b"], ["Foot x", "Foot y"]]]])
    add(case(S, OP, "plan/table-sections-rows-and-cells", d.finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="Table", **{"as": "t"}),
              step("plan_add", role="THead", parent="t", **{"as": "th"}), step("plan_add", role="TR", parent="th", **{"as": "r0"}),
              step("plan_add", role="TH", parent="r0", scope="Column", content=[{"kind": "cell", "page": 0, "block": 0, "line": 0, "cell": 0}]),
              step("plan_add", role="TH", parent="r0", scope="Both", content=[{"kind": "cell", "page": 0, "block": 0, "line": 0, "cell": 1}]),
              step("plan_add", role="TBody", parent="t", **{"as": "tb"}), step("plan_add", role="TR", parent="tb", **{"as": "r1"}),
              step("plan_add", role="TD", parent="r1", row_span=2, col_span=1, content=[{"kind": "cell", "page": 0, "block": 0, "line": 1, "cell": 0}]),
              step("plan_add", role="TD", parent="r1", content=[{"kind": "cell", "page": 0, "block": 0, "line": 1, "cell": 1}]),
              step("plan_add", role="TFoot", parent="t", **{"as": "tf"}), step("plan_add", role="TR", parent="tf", **{"as": "r2"}),
              step("plan_add", role="TD", parent="r2", content=[{"kind": "cell", "page": 0, "block": 0, "line": 2, "cell": 0}]),
              step("plan_add", role="TD", parent="r2", content=[{"kind": "cell", "page": 0, "block": 0, "line": 2, "cell": 1}]), step("apply")],
             ["tagging.plan.elements", "tagging.content"], [H, "ISO 32000-2 14.8.4.3.3 (table elements), Table 351 (Scope, RowSpan, ColSpan)"],
             output=out(tree(N("Table", N("THead", N("TR", N("TH", "0|Head one", scope="Column"), N("TH", "0|Head two", scope="Both"))),
                              N("TBody", N("TR", N("TD", "0|Cell a", rowspan=2), N("TD", "0|Cell b"))),
                              N("TFoot", N("TR", N("TD", "0|Foot x"), N("TD", "0|Foot y"))))))))
    add(case(S, OP, "plan/alt-actual-text-and-language-are-written", blocks_doc(["Formula text", "Photo", "French words"]).finish(),
             [EXTRACT, step("plan_new"), one("Formula", actual_text="x squared", alt="x to the power two"),
              step("plan_add", role="Figure", alt="A photo of the harbor", content=[{"kind": "block", "page": 0, "block": 1}]),
              step("plan_add", role="P", lang="fr-FR", content=[{"kind": "block", "page": 0, "block": 2}]), step("apply")], ["tagging.plan.elements"],
             [H, "ISO 32000-2 14.9.3 (alternate descriptions), 14.9.4 (replacement text), 14.9.2.2 (language)"],
             output=out(tree(N("Formula", "0|Formula text", actual="x squared", alt="x to the power two"), N("Figure", "0|Photo", alt="A photo of the harbor"),
                             N("P", "0|French words", lang="fr-FR")))))
    add(case(S, OP, "plan/nested-elements-and-content-added-later", blocks_doc(["Title text", "Body one", "Body two"]).finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="Sect", **{"as": "s"}), step("plan_add", role="H1", parent="s", content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="Div", parent="s", **{"as": "dv"}), step("plan_content", to="dv", content=[{"kind": "block", "page": 0, "block": 1}]),
              step("plan_add", role="P", parent="dv", content=[{"kind": "block", "page": 0, "block": 2}]), step("apply")], ["tagging.plan.elements"],
             [H, "tagging doc: element.Add(content) adds content to an existing element; an element holds elements and content in the order added"],
             output=out(tree(N("Sect", N("H1", "0|Title text"), N("Div", "0|Body one", N("P", "0|Body two")))))))
    add(case(S, OP, "plan/an-element-over-two-pages", blocks_doc(["Spans pages"], pages=2).finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}, {"kind": "block", "page": 1, "block": 0}]), step("apply")],
             ["tagging.plan.elements"], [H, "ISO 32000-2 14.7.4.2 (an element's content may come from several pages: MCR with /Pg)"],
             output=out(tree(N("P", "0|Spans pages", "1|Spans pages")), pages=[{"mcids": 1, "struct_parents": True}, {"mcids": 1, "struct_parents": True}])))

    # -- plan: document title and language, plan from the happy path -------------------------------------------------
    add(case(S, OP, "plan/table-of-contents-holds-items", blocks_doc(["Chapter one 1", "Chapter two 9"]).finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="TOC", **{"as": "toc"}),
              step("plan_add", role="TOCI", parent="toc", content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="TOCI", parent="toc", content=[{"kind": "block", "page": 0, "block": 1}]), step("apply")],
             ["tagging.plan.elements"], [H, "ISO 32000-2 14.8.4.3.2 (TOC and TOCI)"],
             output=out(tree(N("TOC", N("TOCI", "0|Chapter one 1"), N("TOCI", "0|Chapter two 9"))))))
    d = blocks_doc(["Only text"])
    add(case(S, OP, "plan/document-title-and-language", d.finish(),
             [EXTRACT, step("plan_new", title="Plan title", language="de-DE"), one("P"), step("plan_info"), step("apply")],
             ["tagging.plan.document"], [H, "ISO 32000-2 14.9.2.2 (document language: /Lang), 14.8.2 (/MarkInfo)"],
             steps_expect=[None, None, None, {"title": "Plan title", "language": "de-DE"}, None],
             output=out(tree(N("P", "0|Only text")), catalog={"lang": "de-DE", "marked": True, "struct_tree": True})))
    add(case(S, OP, "plan/language-not-set-leaves-the-catalog-alone", blocks_doc(["Only text"], lang=None).finish(),
             [EXTRACT, step("plan_new"), one("P"), step("plan_info"), step("apply")], ["tagging.plan.document"], [H],
             steps_expect=[None, None, None, {"title": None, "language": None}, None], output=out(tree(N("P", "0|Only text")), catalog={"lang": None, "marked": True})))
    add(case(S, OP, "plan/planned-from-roles-then-extended-and-applied", A(), [
             EXTRACT, step("plan_from_roles", roles=roles("P", b0="H1", b2="LI", b3="TABLE")),
             step("plan_add", role="Figure", alt="A grey box", content=[{"kind": "graphics", "page": 0, "rect": [95, 145, 165, 195]}]), step("plan_info"), step("apply")],
             ["tagging.plan"], [H, "tagging doc: PlanTagging returns the plan without touching the document; elements can be added before ApplyTagging"],
             steps_expect=[None, {"asked": ["0:0", "0:1", "0:2", "0:3"]}, None, None, None],
             output=out(tree(*(ARTICLE_TREE["k"][0]["k"] + [N("Figure", "0|<gfx>", alt="A grey box")])))))
    add(case(S, OP, "plan/an-empty-plan-writes-only-artifacts-and-no-elements", blocks_doc(["Nothing is claimed"]).finish(),
             [EXTRACT, step("plan_new"), step("apply")], ["tagging.plan"], [H, "tagging doc: anything no element references becomes an artifact"],
             output=out(None, sequences=[["Artifact"]], catalog={"marked": True, "struct_tree": True})))
    return out_
