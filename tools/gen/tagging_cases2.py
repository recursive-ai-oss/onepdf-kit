"""More `tagging` cases: every content-reference kind, artifacts, every option of the happy path."""

from __future__ import annotations

from .tag_common import case, step
from .tagging_cases import EXTRACT, H, OP, S, UA, out, roles
from .tagging_docs import ARTICLE_TREE, N, article, blocks_doc, tree
from .tagging_pdf import Name, Raw, lit, untagged

W = "ISO 32000-2 14.8.2.2 (artifacts)"


BODY = ["Harbor entrance depth", "Pilot station schedule", "Quay tide table", "Anchorage rules"]


def furniture_doc(pages: int = 4, with_link: bool = False):
    """Pages that each carry the same running head and foot (found by repetition) and a body line of their own."""
    d = untagged([[[BODY[i]]] for i in range(pages)], title="Annual report")
    for p in d.pages:
        p.text_at(72, 750, "Annual report 2026")
        p.text_at(72, 40, "Confidential draft")
    return d


def cases() -> list:
    o: list = []
    add = o.append
    A = lambda **kw: article(**kw).finish()
    R = lambda *a, **kw: roles(*a, **kw)

    # -- content references ---------------------------------------------------------------------------------------
    add(case(S, OP, "content/block-by-index-and-by-object", blocks_doc(["First block", "Second block"]).finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="P", content=[{"kind": "block_object", "page": 0, "block": 1}]), step("apply")], ["tagging.content"],
             [H, "tagging doc: Block(page, block or index) names every glyph of a block"], output=out(tree(N("P", "0|First block"), N("P", "0|Second block")))))
    add(case(S, OP, "content/lines-of-one-block", A(), [EXTRACT, step("plan_new"), step("plan_add", role="L", **{"as": "l"}),
             step("plan_add", role="LI", parent="l", **{"as": "a"}), step("plan_add", role="LBody", parent="a", content=[{"kind": "lines", "page": 0, "block": 2, "first": 0, "count": 1}]),
             step("plan_add", role="LI", parent="l", **{"as": "b"}), step("plan_add", role="LBody", parent="b", content=[{"kind": "lines", "page": 0, "block": 2, "first": 1, "count": 1}]),
             step("apply")], ["tagging.content"], [H, "tagging doc: Lines(page, block, firstLine, count) is a run of lines, for example one list item"],
             output=out(tree(N("L", N("LI", N("LBody", "0|1. first item")), N("LI", N("LBody", "0|2. second item")))))))
    add(case(S, OP, "content/words-split-one-text-operator", untagged([[["Alpha Beta Gamma"]]]).finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="Span", content=[{"kind": "words", "page": 0, "block": 0, "line": 0, "first": 0, "count": 1}]),
              step("plan_add", role="Span", content=[{"kind": "words", "page": 0, "block": 0, "line": 0, "first": 1, "count": 2}]), step("apply")], ["tagging.content", "tagging.rewrite"],
             [H, "tagging doc: Words(page, line, firstWord, count); a show operator is split at the glyph boundary between owners"],
             output=out(tree(N("Span", "0|Alpha"), N("Span", "0|Beta Gamma")), sequences=[["Span", "Span"]])))
    add(case(S, OP, "content/cells-of-a-table-line", A(), [EXTRACT, step("plan_new"), step("plan_add", role="Table", **{"as": "t"}), step("plan_add", role="TR", parent="t", **{"as": "r"}),
             step("plan_add", role="TD", parent="r", content=[{"kind": "cell", "page": 0, "block": 3, "line": 1, "cell": 1}]),
             step("plan_add", role="TD", parent="r", content=[{"kind": "cell", "page": 0, "block": 3, "line": 1, "cell": 0}]), step("apply")], ["tagging.content"],
             [H, "tagging doc: Cell(page, line, cellIndex) is the words of one cell; the element order is the plan's, not the page's"],
             output=out(tree(N("Table", N("TR", N("TD", "0|42"), N("TD", "0|Bob")))))))
    add(case(S, OP, "content/graphics-by-page-text-and-by-page-index", A(),
             [EXTRACT, step("plan_new"), step("plan_add", role="Figure", alt="Box", content=[{"kind": "graphics", "page": 0, "rect": [95, 145, 165, 195], "with_page_text": True}]), step("apply")],
             ["tagging.content"], [H, "tagging doc: Graphics(page or pageIndex, area) names the non-text marks whose bounds lie inside the area, give or take one point"],
             output=out(tree(N("Figure", "0|<gfx>", alt="Box")))))
    add(case(S, OP, "content/graphics-by-page-index", A(),
             [EXTRACT, step("plan_new"), step("plan_add", role="Figure", alt="Box", content=[{"kind": "graphics", "page": 0, "rect": [99.5, 149.5, 160.5, 190.5]}]), step("apply")],
             ["tagging.content"], [H, "tagging doc: the area matches within one point"], output=out(tree(N("Figure", "0|<gfx>", alt="Box")))))
    add(case(S, OP, "content/graphics-area-that-misses-the-mark-claims-nothing", A(),
             [EXTRACT, step("plan_new"), step("plan_add", role="Figure", alt="Box", content=[{"kind": "graphics", "page": 0, "rect": [300, 300, 400, 400]}]), step("apply")],
             ["tagging.content"], [H, "tagging doc: only marks inside the area are referenced"], output=out(tree(N("Figure", alt="Box")))))
    d = untagged([[["Visit the harbor site today"]]])
    p = d.pages[0]
    p.link((72 + 6 * 7.2, 716, 72 + 9 * 7.2, 733), "https://example.org/harbor")
    add(case(S, OP, "content/annotation-by-object-reference", d.finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", **{"as": "p"}, content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="Link", parent="p", alt="Harbor site", content=[{"kind": "annotation", "page": 0, "index": 0}]), step("apply")], ["tagging.content", "tagging.links"],
             [H, "ISO 32000-2 14.7.4.3 (object references), ISO 14289-1 7.18.5 (link /Contents)"],
             steps_expect=[None, None, None, None, {"annotations_tagged": 1}],
             output=out(tree(N("P", "0|Visit the harbor site today", N("Link", "objr:0:0", alt="Harbor site"))),
                        annots=[[{"contents": "Harbor site", "struct_parent": True}]])))
    return o
