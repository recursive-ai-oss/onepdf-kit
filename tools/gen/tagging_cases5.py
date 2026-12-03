"""`tagging` cases: every refusal, and artifacts for untagged graphics."""

from __future__ import annotations

from .tag_common import case, step
from .tagging_cases import EXTRACT, H, OP, S, out
from .tagging_docs import N, article, blocks_doc, tree
from .tagging_pdf import Name, TaggedDoc, untagged

REF = "tagging doc: refusals (PdfTaggingException, PdfTaggingFailure); the document is left as it was"
NOT_CHANGED = {"no_structure": True, "text_same_as_input": True, "visible": True}


def cases() -> list:
    o: list = []
    add = o.append
    P0 = lambda i=0, **kw: step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": i}], **kw)
    err = lambda reason: {"error": {"type": "PdfTaggingException", "reason": reason}}
    two = blocks_doc(["First block", "Second block"]).finish()

    def refuse(cid, pdf, steps, reason, why, expect_steps=None, output=NOT_CHANGED, **kw):
        n = len(steps)
        se = [None] * n
        se[expect_steps if expect_steps is not None else n - 1] = err(reason)
        add(case(S, OP, "refuse/" + cid, pdf, steps, ["tagging.refuse"], [REF, why], steps_expect=se, output=output, **kw))

    refuse("a-glyph-referenced-twice", two, [EXTRACT, step("plan_new"), P0(0), P0(0), step("apply")], "DuplicateContent", "tagging doc: DuplicateContent: the same glyph twice")
    refuse("a-block-and-a-line-of-it", two, [EXTRACT, step("plan_new"), P0(0), step("plan_add", role="P", content=[{"kind": "lines", "page": 0, "block": 0, "first": 0, "count": 1}]), step("apply")],
           "DuplicateContent", "tagging doc: DuplicateContent: overlapping references")
    d = article().finish()
    g = lambda: step("plan_add", role="Figure", alt="x", content=[{"kind": "graphics", "page": 0, "rect": [95, 145, 165, 195]}])
    refuse("a-mark-in-two-graphics-areas", d, [EXTRACT, step("plan_new"), g(), g(), step("apply")], "DuplicateContent", "tagging doc: two graphics areas that both contain a mark")
    lnk = untagged([[["Visit the harbor site today"]]]); lnk.pages[0].link((144, 716, 187, 733), "https://example.org")
    an = lambda: step("plan_add", role="Link", alt="a", content=[{"kind": "annotation", "page": 0, "index": 0}])
    refuse("an-annotation-in-two-elements", lnk.finish(), [EXTRACT, step("plan_new"), an(), an(), step("apply")], "DuplicateContent", "tagging doc: giving the same annotation to two elements")
    refuse("a-row-in-a-paragraph", two, [EXTRACT, step("plan_new"), step("plan_add", role="P", **{"as": "p"}), step("plan_add", role="TR", parent="p"), step("apply")], "InvalidNesting",
           "ISO 32000-2 14.8.4.3.3: rows belong in a table")
    refuse("a-cell-in-a-table", two, [EXTRACT, step("plan_new"), step("plan_add", role="Table", **{"as": "t"}), step("plan_add", role="TD", parent="t"), step("apply")], "InvalidNesting",
           "tagging doc: cells belong in a row")
    refuse("a-list-item-in-a-paragraph", two, [EXTRACT, step("plan_new"), step("plan_add", role="P", **{"as": "p"}), step("plan_add", role="LI", parent="p"), step("apply")], "InvalidNesting",
           "tagging doc: list items belong in a list")
    refuse("a-label-in-a-list", two, [EXTRACT, step("plan_new"), step("plan_add", role="L", **{"as": "l"}), step("plan_add", role="Lbl", parent="l"), step("apply")], "InvalidNesting",
           "tagging doc: Lbl and LBody belong in a list item")
    refuse("content-directly-in-a-list", two, [EXTRACT, step("plan_new"), step("plan_add", role="L", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")], "InvalidNesting",
           "tagging doc: content cannot sit directly in an L, LI, Table or TR")
    refuse("content-directly-in-a-table-row", two, [EXTRACT, step("plan_new"), step("plan_add", role="Table", **{"as": "t"}),
                                                      step("plan_add", role="TR", parent="t", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")], "InvalidNesting",
           "tagging doc: content cannot sit directly in an L, LI, Table or TR")
    refuse("an-extraction-from-another-document", two, [step("extract", source="other"), step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "source": "other", "page": 0, "block": 0}]),
                                                         step("apply")], "ForeignContent", "tagging doc: ForeignContent: a reference from another document", inputs={"other": two})
    refuse("an-extraction-without-glyphs", two, [step("extract", retain_glyphs=False), step("plan_new"), P0(0), step("apply")], "ForeignContent",
           "tagging doc: ForeignContent: an extraction without glyphs", expect_steps=3)
    refuse("a-page-edited-after-the-extraction", two, [EXTRACT, step("overlay_text", page=0, text="Added", x=300, y=300), step("plan_new"), P0(0), step("apply")], "ContentChanged",
           "tagging doc: ContentChanged: the page shows a different number of glyphs", output=None)
    refuse("a-form-that-draws-itself", _self_form(), [EXTRACT, step("plan_new"), P0(0), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 1}]), step("apply")], "ContentUnreadable",
           "tagging doc: ContentUnreadable: a form draws itself")
    t = TaggedDoc(); pg = t.page(); pg.line("Tagged already", t.root_elem.add("P"))
    refuse("a-structure-tree-already-there", t.finish(), [EXTRACT, step("plan_new"), step("apply")], "AlreadyTagged", "tagging doc: AlreadyTagged: the catalog has a /StructTreeRoot", output=None)
    refuse("only-mark-info", _markinfo_only(), [EXTRACT, step("plan_new"), step("apply")], "AlreadyTagged", "tagging doc: AlreadyTagged: /MarkInfo /Marked true", output=None)
    refuse("only-marked-content-with-an-mcid", _mcid_only(), [EXTRACT, step("plan_new"), step("apply")], "AlreadyTagged", "tagging doc: AlreadyTagged: a page has marked content with an /MCID", output=None)
    add(case(S, OP, "refuse/a-plan-is-applied-once", two, [EXTRACT, step("plan_new"), P0(0), step("apply"), step("apply")], ["tagging.refuse"], [REF, "tagging doc: InvalidOperationException when the plan was applied before"],
             steps_expect=[None] * 4 + [{"error": {"type": "InvalidOperationException"}}], output=out(tree(N("P", "0|First block")))))
    add(case(S, OP, "refuse/a-read-only-document-cannot-be-tagged", two, [EXTRACT, step("plan_new"), P0(0), step("apply")], ["tagging.refuse"], [REF, "tagging doc: the document must be opened with AllowEditing"],
             steps_expect=[None, None, None, {"error": {"type": "InvalidOperationException"}}], open_={"editing": False}, save={"mode": "none"}))
    # -- artifacts for untagged graphics ----------------------------------------------------------------------------
    def tagged_with(ops_extra: list[str], form: str | None = None):
        t = TaggedDoc(); p = t.page(); p.line("Tagged text", t.root_elem.add("P"))
        if form:
            p.xobjects["Fm"] = t.form(form)
        for x in ops_extra:
            p.raw(x)
        return t.finish()
    g1 = "0.5 g 100 400 50 50 re f"
    add(case(S, OP, "artifacts-graphics/paths-are-wrapped-text-and-forms-are-counted", tagged_with([g1, "0 0 1 RG 100 300 m 200 300 l S", "BT /F1 12 Tf 72 200 Td (Loose text) Tj ET"]),
             [step("check_ua"), step("artifact_graphics"), step("check_ua")], ["tagging.artifacts.graphics"],
             ["tagging doc (artifacts for untagged graphics); ISO 14289-1 7.1: every piece of content is real content or an artifact"],
             steps_expect=[{"clauses": ["7.1"]}, {"wrapped": 2, "untagged_text_operators": 1, "forms_left": 0}, {"clauses": ["7.1"]}],
             output={"visible": True, "text_same_as_input": True, "pages": [{"artifacts": 2}], "consistency": True}))
    add(case(S, OP, "artifacts-graphics/only-graphics-clears-the-finding", tagged_with([g1, "0 0 1 RG 100 300 m 200 300 l S"]),
             [step("check_ua"), step("artifact_graphics"), step("check_ua")], ["tagging.artifacts.graphics"], ["tagging doc: the check's finding goes away when only graphics were behind it"],
             steps_expect=[{"clauses": ["7.1"]}, {"wrapped": 2, "untagged_text_operators": 0}, {"empty": True}], output={"visible": True, "pages": [{"artifacts": 2}], "vera": {"ua1": True}}))
    add(case(S, OP, "artifacts-graphics/do-sh-and-inline-images-are-wrapped-alone", tagged_with(["q 40 0 0 40 100 100 cm BI /W 1 /H 1 /CS /G /BPC 8 ID \x80 EI Q", "/Fm Do"], form="0.2 g 10 10 20 20 re f"),
             [step("artifact_graphics"), step("check_ua")], ["tagging.artifacts.graphics"], ["tagging doc: Do, sh and an inline image are wrapped alone"],
             steps_expect=[{"wrapped": 2}, {"empty": True}], output={"visible": True, "pages": [{"artifacts": 2}]}))
    add(case(S, OP, "artifacts-graphics/a-clip-never-painted-is-left-alone-and-a-second-run-wraps-nothing", tagged_with(["q 0 0 100 100 re W n Q", g1]),
             [step("artifact_graphics"), step("artifact_graphics")], ["tagging.artifacts.graphics"], ["tagging doc: a clipping path that is never painted is left alone; running again wraps nothing"],
             steps_expect=[{"wrapped": 1}, {"wrapped": 0}], output={"visible": True, "pages": [{"artifacts": 1}]}))
    add(case(S, OP, "artifacts-graphics/a-form-with-text-is-left", tagged_with(["/Fm Do"], form="BT /F1 12 Tf 72 100 Td (In form) Tj ET"),
             [step("artifact_graphics")], ["tagging.artifacts.graphics"], ["tagging doc: a form that shows text outside marked content is left alone and counted in FormsLeft"],
             steps_expect=[{"wrapped": 0, "forms_left": 1}], output={"visible": True}))
    return [x for x in o if x is not None]


def _self_form() -> bytes:
    d = untagged([[["Anchor text"]]]); p = d.pages[0]
    n = d.form("BT /F1 12 Tf 72 500 Td (Loop) Tj ET\n/Fm Do"); p.xobjects["Fm"] = n; p.ops.append("/Fm Do")
    return d.finish(tweak_forms={n: {"Fm": n}})


def _markinfo_only() -> bytes:
    d = blocks_doc(["Only mark info"]); d.markinfo = True; return d.finish()


def _mcid_only() -> bytes:
    d = blocks_doc(["Marked"]); d.pages[0].ops = ["/P <</MCID 0>> BDC\nBT /F1 12 Tf 72 720 Td (Marked) Tj ET\nEMC"]; return d.finish()
