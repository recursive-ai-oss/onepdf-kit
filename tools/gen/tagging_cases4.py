"""`tagging` cases: the remaining options, the rewrite, links, refusals and artifacts for untagged graphics."""

from __future__ import annotations

from .tag_common import case, step
from .tagging_cases import EXTRACT, H, OP, S, UA, out
from .tagging_docs import N, article, blocks_doc, tree
from .tagging_pdf import Name, Raw, lit, untagged

OPT = "tagging doc: PdfTagOptions"
P1 = {"default": "P"}


def link_doc(contents: str | None = None, extra=None, two=False):
    d = untagged([[["Visit the harbor site today"], ["Second paragraph here"]]], title="Links")
    p = d.pages[0]
    p.link((72 + 10 * 7.2, 716, 72 + 16 * 7.2, 733), "https://example.org/harbor", contents=contents)
    if two:
        p.annots.append(p.annots[0])
    if extra:
        extra(d, p)
    return d


def cases() -> list:
    o: list = []
    add = o.append
    A = lambda **kw: article(**kw).finish()
    lk = lambda *a, **kw: N("Link", *a, **kw)

    # -- links, annotations, figures, title, language, customize --------------------------------------------------
    add(case(S, OP, "options/taglinks-makes-a-link-element-with-an-object-reference-and-contents", link_doc().finish(), [EXTRACT, step("tag", roles=P1)],
             ["tagging.options.taglinks", "tagging.links"], [H, OPT + ".TagLinks; ISO 14289-1 7.18.5"],
             steps_expect=[None, {"annotations_tagged": 1}],
             output=out(tree(N("P", "0|Visit the", lk("0|harbor", "objr:0:0"), "0|site today"), N("P", "0|Second paragraph here")), annots=[[{"contents": {"nonempty": True}, "struct_parent": True}]])))
    add(case(S, OP, "options/taglinks-false-leaves-the-link-alone", link_doc().finish(), [EXTRACT, step("tag", roles=P1, options={"tag_links": False})], ["tagging.options.taglinks"],
             [H, OPT + ".TagLinks"], output=out(tree(N("P", "0|Visit the harbor site today"), N("P", "0|Second paragraph here")), annots=[[{"struct_parent": False}]])))
    add(case(S, OP, "links/contents-from-the-words-the-link-covers", link_doc().finish(), [EXTRACT, step("tag", roles=P1)], ["tagging.links"],
             [H, "ISO 14289-1 7.18.5; tagging doc: the annotation gets /Contents from the words if it has none"], output=out(None, annots=[[{"contents": "harbor"}]])))
    add(case(S, OP, "links/an-existing-contents-is-never-replaced", link_doc(contents="Go to the harbor").finish(), [EXTRACT, step("tag", roles=P1)], ["tagging.links"],
             [H, "tagging doc: a /Contents that exists is never replaced"], output=out(None, annots=[[{"contents": "Go to the harbor"}]])))
    add(case(S, OP, "links/alt-of-the-element-becomes-contents", link_doc().finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", **{"as": "p"}, content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="Link", parent="p", alt="Open the harbor site", content=[{"kind": "annotation", "page": 0, "index": 0}]), step("apply")], ["tagging.links"],
             [H, "ISO 14289-1 7.18.5: /Contents from the element's /Alt"], output=out(None, annots=[[{"contents": "Open the harbor site"}]])))
    add(case(S, OP, "links/inline-annotation-is-made-indirect", _inline_link(), [EXTRACT, step("tag", roles=P1)], ["tagging.links"],
             [H, "ISO 32000-2 14.7.4.3: an object reference needs an indirect object; tagging doc: annotations written inline"],
             steps_expect=[None, {"annotations_made_indirect": 1, "annotations_tagged": 1}], output=out(None, annots=[[{"struct_parent": True}]])))
    add(case(S, OP, "links/one-annotation-listed-twice-is-tagged-once-with-a-warning", link_doc(two=True).finish(), [EXTRACT, step("tag", roles=P1)], ["tagging.links"],
             [H, "tagging doc: the happy path tags the object once and warns once per page"], steps_expect=[None, {"annotations_tagged": 1, "warnings": {"nonempty": True}}],
             output=out(None, annots=[[{"struct_parent": True}, {"struct_parent": True}]], qpdf="warnings")))
    def stamp(d, p):
        p.link((300, 600, 360, 640), "", subtype="Stamp", contents=None, extra={"Name": Name("Draft")})
    add(case(S, OP, "options/tagannotations-adds-an-annot-element", link_doc(extra=stamp).finish(), [EXTRACT, step("tag", roles=P1)], ["tagging.options.tagannotations"],
             [H, OPT + ".TagAnnotations; tagging doc: an Annot element holding the annotation after each page's blocks"],
             output=out(None, annots=[[{"struct_parent": True}, {"struct_parent": True}]])))
    add(case(S, OP, "options/tagannotations-false-leaves-other-annotations-out", link_doc(extra=stamp).finish(), [EXTRACT, step("tag", roles=P1, options={"tag_annotations": False})],
             ["tagging.options.tagannotations"], [H, OPT + ".TagAnnotations"], output=out(None, annots=[[{"struct_parent": True}, {"struct_parent": False}]])))
    fig = {"figures": [{"page": 0, "rect": [95, 145, 165, 195], "alt": "A grey box"}]}
    add(case(S, OP, "options/figures-by-rectangle-and-alt", A(), [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:0": "H1", "0:2": "LI", "0:3": "TABLE"}}, options=fig)],
             ["tagging.options.figures"], [H, OPT + ".Figures, PdfTagFigure"],
             output=out(tree(*(_article_top() + [N("Figure", "0|<gfx>", alt="A grey box")])))))
    add(case(S, OP, "options/title-and-language-reach-the-file", blocks_doc(["Only text"], lang=None).finish(), [EXTRACT, step("tag", roles=P1, options={"title": "Option title", "language": "sv"})],
             ["tagging.options.title", "tagging.options.language"], [H, OPT + ".Title, Language; ISO 32000-2 14.9.2.2"],
             output=out(tree(N("P", "0|Only text")), catalog={"lang": "sv", "info_title": "Option title"}), save={"mode": "full"}))
    add(case(S, OP, "options/customize-edits-each-element", A(), [EXTRACT, step("tag", roles={"default": "P", "blocks": {"0:0": "H1", "0:2": "LI", "0:3": "TABLE"}},
             options={"customize": [{"role": "H1", "set": {"lang": "en-GB"}}, {"role": "P", "set": {"actual_text": "Paragraph"}}, {"role": "LBody", "set": {"alt": "Body"}}]})],
             ["tagging.options.customize"], [H, OPT + ".Customize is called for every element the happy path creates, before it gets children"],
             steps_expect=[None, {"customized": {"nonempty": True}}], output=out(tree(N("H1", "0|Heading one", lang="en-GB"), N("P", "0|A paragraph of text", "0|second line here", actual="Paragraph"),
                             N("L", N("LI", N("Lbl", "0|1."), N("LBody", "0|first item", alt="Body")), N("LI", N("Lbl", "0|2."), N("LBody", "0|second item", alt="Body"))),
                             *_article_top()[3:]))))

    # -- the rewrite: visible output stays identical -------------------------------------------------------------
    def two_words(ops):
        d = untagged([[["Alpha Beta"]]]); d.pages[0].ops = [ops]; return d.finish()
    plan_two = [EXTRACT, step("plan_new"), step("plan_add", role="Span", content=[{"kind": "words", "page": 0, "block": 0, "line": 0, "first": 0, "count": 1}]),
                step("plan_add", role="Span", content=[{"kind": "words", "page": 0, "block": 0, "line": 0, "first": 1, "count": 1}]), step("apply")]
    tj = "BT /F1 12 Tf 72 720 Td [(Al) 20 (pha B) -30 (eta)] TJ ET"
    add(case(S, OP, "rewrite/a-tj-array-is-split-at-string-boundaries-and-adjustments-carry-over", two_words(tj), plan_two, ["tagging.rewrite"],
             [H, MC_ + "; ISO 32000-2 9.4.3 (TJ)"], output=out(tree(N("Span", "0|Alpha"), N("Span", "0|Beta")))))
    add(case(S, OP, "rewrite/spacing-operators-survive-the-split", two_words("BT /F1 12 Tf 5 Tw 72 720 Td (Alpha Beta) Tj ET"), plan_two, ["tagging.rewrite"],
             [H, MC_ + "; ISO 32000-2 9.3.3 (Tw)"], output=out(tree(N("Span", "0|Alpha"), N("Span", "0|Beta")))))
    add(case(S, OP, "rewrite/quote-operators-and-text-leading", two_words("BT /F1 12 Tf 14 TL 72 720 Td (Alpha) ' (Beta) ' ET"), [EXTRACT, step("plan_new"),
             step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")], ["tagging.rewrite"], [H, MC_ + "; ISO 32000-2 9.4.3 (' operator)"],
             output=out(tree(N("P", "0|AlphaBeta")))))
    add(case(S, OP, "rewrite/sequences-close-at-q-and-text-object-boundaries", two_words("q BT /F1 12 Tf 72 720 Td (Alpha) Tj ET Q q BT /F1 12 Tf 72 705.6 Td (Beta) Tj ET Q"),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")], ["tagging.rewrite"],
             [H, MC_ + ": a sequence never straddles q/Q or BT/ET (the judge checks the nesting of every page)"], output=out(tree(N("P", "0|Alpha", "0|Beta")), sequences=[["P", "P"]])))
    def with_form(copies: int, owners: int):
        d = untagged([[["Anchor text"]]])
        p = d.pages[0]
        p.xobjects["Fm"] = d.form("BT /F1 12 Tf 72 500 Td (Form one) Tj ET" + ("\nBT /F1 12 Tf 72 480 Td (Form two) Tj ET" if owners == 2 else ""))
        p.ops.append("/Fm Do" + ("\nq 1 0 0 1 0 -100 cm /Fm Do Q" if copies == 2 else ""))
        return d.finish()
    add(case(S, OP, "rewrite/a-form-with-one-owner-is-wrapped-whole-at-its-do", with_form(1, 1),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}, {"kind": "block", "page": 0, "block": 1}]), step("apply")],
             ["tagging.rewrite"], [H, "tagging doc: a form whose content belongs to one element is wrapped whole at the Do"],
             steps_expect=[None, None, None, {"forms_copied": 0}], output=out(None, form_streams=1, pages=[{"mcids": 2}])))
    add(case(S, OP, "rewrite/a-form-with-several-owners-is-copied-for-the-use", with_form(1, 2),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="H1", content=[{"kind": "block", "page": 0, "block": 1}]), step("plan_add", role="H2", content=[{"kind": "block", "page": 0, "block": 2}]), step("apply")],
             ["tagging.rewrite"], [H, "tagging doc: a form with several owners is copied for that use; the original is left alone"],
             steps_expect=[None, None, None, None, None, {"forms_copied": 1}],
             output=out(tree(N("P", "0|Anchor text"), N("H1", "0|Form one:stm"), N("H2", "0|Form two:stm")), form_streams=2)))
    add(case(S, OP, "rewrite/the-same-mixed-form-drawn-twice-gets-one-copy-per-use", with_form(2, 2),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="H1", content=[{"kind": "block", "page": 0, "block": 1}]), step("plan_add", role="H2", content=[{"kind": "block", "page": 0, "block": 2}]),
              step("plan_add", role="Div", content=[{"kind": "block", "page": 0, "block": 3}]), step("plan_add", role="Div", content=[{"kind": "block", "page": 0, "block": 4}]), step("apply")],
             ["tagging.rewrite"], [H, "tagging doc: the same form drawn twice gets one copy per use"],
             steps_expect=[None] * 7 + [{"forms_copied": 2}], output=out(None, form_streams=3)))
    add(case(S, OP, "rewrite/optional-content-and-spans-are-kept", _oc_doc(), [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")],
             ["tagging.rewrite"], [H, "tagging doc: hidden content is an artifact; /OC marked content is kept"], output=out(tree(N("P", "0|Shown text")))))
    # -- artifacts for untagged graphics ---------------------------------------------------------------------------
    return o


MC_ = "ISO 32000-2 14.6 (marked content), 14.7.4.2"


def _article_top():
    from .tagging_docs import ARTICLE_TREE
    return ARTICLE_TREE["k"][0]["k"]


def _inline_link() -> bytes:
    d = untagged([[["Visit the harbor site today"]]], title="Links")
    n = d.pdf.reserve()
    d.page_extra[0] = {"Annots": [{"Type": Name("Annot"), "Subtype": Name("Link"), "Rect": [144, 716, 187, 733], "Border": [0, 0, 0], "F": 4,
                                    "A": {"S": Name("URI"), "URI": Raw(lit("https://example.org/x"))}}], "Tabs": Name("S")}
    d.pdf.set(n, b"null")
    return d.finish()


def _oc_doc() -> bytes:
    d = untagged([[["Shown text"]]])
    p = d.pages[0]
    p.ops = ["/OC /Hid BDC\nBT /F1 12 Tf 72 600 Td (Hidden text) Tj ET\nEMC", "BT /F1 12 Tf 72 720 Td (Shown text) Tj ET"]
    return d.finish()
