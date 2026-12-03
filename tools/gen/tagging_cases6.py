"""`tagging` cases, last part: the counts a result reports, the limits, cancellation, a plan from another document, annotation text,
pages that share a content stream, and a form whose content one element owns."""

from __future__ import annotations

from pathlib import Path

from .tag_common import case, step
from .tagging_cases import EXTRACT, H, OP, S, out, roles
from .tagging_cases4 import link_doc
from .tagging_cases5 import NOT_CHANGED, REF
from .tagging_docs import ARTICLE_TREE, N, article, blocks_doc, tree
from .tagging_pdf import Name, Ref, untagged

RES = "PdfTaggingResult: elements written (the document element included), pages whose content was rewritten, warnings"
P = lambda page, i, **kw: step("plan_add", role="P", content=[{"kind": "block", "page": page, "block": i}], **kw)


def cases() -> list:
    o: list = []
    add = o.append
    # -- the counts of a result ---------------------------------------------------------------------------------------
    two = blocks_doc(["First block", "Second block"]).finish()
    add(case(S, OP, "result/elements-written-counts-the-document-element-and-every-element-of-a-plan", two, [EXTRACT, step("plan_new"), P(0, 0), P(0, 1), step("apply")],
             ["tagging.plan"], [H, RES], steps_expect=[None, None, None, None, {"elements_written": 3}], output=out(tree(N("P", "0|First block"), N("P", "0|Second block")), elements_written_step=4)))
    r = roles("P", b0="H1", b2="LI", b3="TABLE")
    add(case(S, OP, "result/elements-written-agrees-with-the-saved-tree-of-the-happy-path", article().finish(), [EXTRACT, step("tag", roles=r)], ["tagging.happy"], [H, RES],
             output=out(ARTICLE_TREE, elements_written_step=1)))
    one_empty = untagged([[["Page one text"]], []]).finish()
    add(case(S, OP, "result/a-page-that-paints-nothing-is-not-changed", one_empty, [EXTRACT, step("plan_new"), P(0, 0), step("apply")], ["tagging.plan"], [H, "PdfTaggingResult.PagesChanged: how many pages had their content rewritten"],
             steps_expect=[None, None, None, {"pages_changed": 1}], output=out(tree(N("P", "0|Page one text")), elements_written_step=3)))
    both = untagged([[["Page one text"]], [["Page two text"]]]).finish()
    add(case(S, OP, "result/every-page-with-content-is-changed", both, [EXTRACT, step("plan_new"), P(0, 0), P(1, 0), step("apply")], ["tagging.plan"], [H, "PdfTaggingResult.PagesChanged"],
             steps_expect=[None, None, None, None, {"pages_changed": 2}], output=out(tree(N("P", "0|Page one text"), N("P", "1|Page two text")))))
    add(case(S, OP, "result/an-element-without-content-is-a-warning", two, [EXTRACT, step("plan_new"), P(0, 0), step("plan_add", role="Div"), step("apply")], ["tagging.plan"],
             [H, "PdfTaggingResult.Warnings: an element that ended up without content"], steps_expect=[None, None, None, None, {"count_at_least": {"warnings": 1}}], output=out(None)))
    add(case(S, OP, "result/a-link-over-an-artifact-is-noted-in-the-warnings", link_doc().finish(), [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:0": "ARTIFACT"}})], ["tagging.happy", "tagging.options.taglinks"],
             [H, "tagging doc: a link over an artifact is left alone and noted in Warnings; the result of Tag has the plan's warnings in front"], steps_expect=[None, {"count_at_least": {"warnings": 1}}],
             output=out(None)))
    signed = (Path(__file__).resolve().parent / "data" / "sign" / "rsa-sha256.pdf").read_bytes()
    add(case(S, OP, "result/tagging-a-signed-document-warns-that-the-signature-is-invalidated", signed, [EXTRACT, step("tag", roles={"default": "P"})], ["tagging.happy"],
             [H, "PdfTaggingResult.Warnings: signatures that the change invalidates (ISO 32000-2 12.8.1: the signature covers the byte ranges of the signed revision)"],
             steps_expect=[None, {"warnings_mention": ["signature"]}], output={"text_same_as_input": True, "signature_verifies": False},
             note="the signed document is the signature suite's rsa-sha256 fixture, made by openssl with the suite's test key"))
    # -- limits ------------------------------------------------------------------------------------------------------------
    LIM = "tagging doc: calls throw PdfLimitException when the tree would be deeper than PdfLimits.MaxNestingDepth or hold too many elements (while the plan is built)"
    lim = lambda **k: {"editing": True, "limits": k}
    add(case(S, OP, "limits/a-tree-deeper-than-the-nesting-limit", two, [step("plan_new"), step("plan_repeat", role="Div", count=20, nested=True)], ["tagging.refuse"], [REF, LIM],
             steps_expect=[None, {"error": {"type": "PdfLimitException"}}], open_=lim(max_nesting_depth=8), save={"mode": "none"}))
    add(case(S, OP, "limits/a-tree-within-the-nesting-limit", two, [step("plan_new"), step("plan_repeat", role="Div", count=3, nested=True)], ["tagging.refuse"], [REF, LIM],
             steps_expect=[None, None], open_=lim(max_nesting_depth=8), save={"mode": "none"}))
    add(case(S, OP, "limits/a-tree-with-too-many-elements", two, [step("plan_new"), step("plan_repeat", role="Div", count=200)], ["tagging.refuse"], [REF, "PdfTaggingPlan.Add: more elements than PdfLimits.MaxObjects allows"],
             steps_expect=[None, {"error": {"type": "PdfLimitException"}}], open_=lim(max_objects=40), save={"mode": "none"}))
    add(case(S, OP, "limits/a-tree-within-the-object-limit", two, [step("plan_new"), step("plan_repeat", role="Div", count=5)], ["tagging.refuse"], [REF, "PdfTaggingPlan.Add"],
             steps_expect=[None, None], open_=lim(max_objects=40), save={"mode": "none"}))
    eight = blocks_doc([f"Line number {i}" for i in range(8)]).finish()
    plan8 = [EXTRACT, step("plan_new")] + [P(0, i) for i in range(8)] + [step("apply")]
    add(case(S, OP, "limits/a-page-that-the-tags-push-over-the-operator-limit", eight, plan8, ["tagging.refuse"],
             [REF, "tagging doc: PdfLimitException when a tagged page would exceed the operator limit (the page has 40 operators; every sequence adds two)"],
             steps_expect=[None] * 10 + [{"error": {"type": "PdfLimitException"}}], open_=lim(max_operators_per_page=48), output=NOT_CHANGED))
    add(case(S, OP, "limits/a-page-under-the-operator-limit-is-tagged", eight, plan8, ["tagging.refuse"], [REF, "tagging doc: the operator count of the tagged page is checked against MaxOperatorsPerPage"],
             open_=lim(max_operators_per_page=100), output=out(tree(*[N("P", f"0|Line number {i}") for i in range(8)]))))
    # -- cancellation and a foreign plan ---------------------------------------------------------------------------------------------
    add(case(S, OP, "refuse/a-cancelled-call-leaves-the-document-as-it-was", two, [EXTRACT, step("plan_new"), P(0, 0), step("apply", cancel=True)], ["tagging.refuse"],
             [REF, "PdfDocument.ApplyTagging: OperationCanceledException on cancellation; the document is then unchanged"],
             steps_expect=[None, None, None, {"error": {"type": "OperationCanceledException"}}], output=NOT_CHANGED))
    add(case(S, OP, "refuse/a-plan-made-by-another-document", two, [step("plan_new", on="other"), step("apply")], ["tagging.refuse"],
             [REF, "PdfDocument.ApplyTagging: ArgumentException when the plan belongs to another document"],
             steps_expect=[None, {"error": {"type": "ArgumentException"}}], output=NOT_CHANGED, inputs={"other": two}))
    # -- annotations whose appearance shows text -------------------------------------------------------------------------------------
    def stamp(d, p):
        form = d.form("BT /F1 14 Tf 10 10 Td (APPROVED) Tj ET")
        p.link((300, 600, 400, 640), "", subtype="Stamp", contents=None, extra={"Name": Name("Approved"), "AP": {"N": Ref(form)}})
    add(case(S, OP, "options/an-annotation-without-contents-gets-the-text-its-appearance-shows", link_doc(extra=stamp).finish(), [EXTRACT, step("tag", roles={"default": "P"})],
             ["tagging.options.tagannotations"], [H, "tagging doc: the Annot element gets an Alt made from the text the annotation's appearance stream shows, and applying the plan copies it into /Contents (ISO 14289-1 7.18.1)"],
             output=out(None, annots=[[{"struct_parent": True}, {"struct_parent": True, "contents": "APPROVED"}]])))
    def stamp_with_contents(d, p):
        form = d.form("BT /F1 14 Tf 10 10 Td (APPROVED) Tj ET")
        p.link((300, 600, 400, 640), "", subtype="Stamp", contents="Reviewed", extra={"Name": Name("Approved"), "AP": {"N": Ref(form)}})
    add(case(S, OP, "options/an-existing-contents-is-never-replaced", link_doc(extra=stamp_with_contents).finish(), [EXTRACT, step("tag", roles={"default": "P"})],
             ["tagging.options.tagannotations"], [H, "tagging doc: a /Contents that exists is never replaced"],
             output=out(None, annots=[[{"struct_parent": True}, {"struct_parent": True, "contents": "Reviewed"}]])))
    # -- pages that share a content stream -------------------------------------------------------------------------------------------
    sh = untagged([[["Shared text"]], []])
    sh.pages[1].share_contents_with = 0
    add(case(S, OP, "rewrite/pages-sharing-a-content-stream-get-their-own-rewritten-streams", sh.finish(), [EXTRACT, step("plan_new"), P(0, 0), P(1, 0), step("apply")], ["tagging.rewrite"],
             [H, "tagging doc: pages that share one content stream get their own rewritten streams"],
             output=out(tree(N("P", "0|Shared text"), N("P", "1|Shared text")), pages=[{"mcids": 1, "own_content": True}, {"mcids": 1, "own_content": True}])))
    # -- a form whose content one element owns ------------------------------------------------------------------------------------------
    def with_form(texts: int):
        d = untagged([[["Anchor text"]]])
        p = d.pages[0]
        p.xobjects["Fm"] = d.form("\n".join(f"BT /F1 12 Tf 72 {500 - 20 * i} Td (Form line {i + 1}) Tj ET" for i in range(texts)))
        p.ops.append("/Fm Do")
        return d.finish()
    for n in (2, 3):
        add(case(S, OP, f"rewrite/a-form-with-{n}-text-objects-and-one-owner-is-wrapped-whole", with_form(n),
                 [EXTRACT, step("plan_new"), step("plan_add", role="H1", content=[{"kind": "block", "page": 0, "block": 0}]),
                  step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": i} for i in range(1, n + 1)]), step("apply")],
                 ["tagging.rewrite"], [H, "tagging doc: a Form XObject drawn by Do whose content belongs to one element is wrapped whole at the Do; the original form is not copied"],
                 steps_expect=[None, None, None, None, {"forms_copied": 0}], output=out(None, form_streams=1, pages=[{"mcids": 2}])))
    return o

