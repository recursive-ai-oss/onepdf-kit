"""`tagging` cases: artifacts and every option of the happy path."""

from __future__ import annotations

from .tag_common import case, step
from .tagging_cases import EXTRACT, H, OP, S, UA, out
from .tagging_cases2 import BODY, W, furniture_doc
from .tagging_docs import ARTICLE_TREE, N, article, blocks_doc, tree
from .tagging_pdf import Raw, lit, untagged

OPT = "tagging doc: PdfTagOptions"


def cases() -> list:
    o: list = []
    add = o.append
    A = lambda **kw: article(**kw).finish()
    kinds = ["Plain", "Header", "Footer", "Watermark", "Layout", "Page"]
    d = blocks_doc([f"Artifact {k}" for k in kinds] + ["Real text"])
    add(case(S, OP, "artifacts/every-explicit-kind", d.finish(),
             [EXTRACT, step("plan_new")] + [step("plan_artifact", content={"kind": "block", "page": 0, "block": i}, kind=k) for i, k in enumerate(kinds)]
             + [step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": len(kinds)}]), step("apply")], ["tagging.artifacts"],
             [H, W + ": Type Pagination with Subtype Header, Footer, Watermark; Layout and Page types; a bare /Artifact"],
             output=out(tree(N("P", "0|Real text")), sequences=[["Artifact", "Artifact[Pagination]/Header", "Artifact[Pagination]/Footer", "Artifact[Pagination]/Watermark",
                                                                 "Artifact[Layout]", "Artifact[Page]", "P"]])))
    add(case(S, OP, "artifacts/headers-and-footers-found-by-repetition", furniture_doc().finish(),
             [step("extract", detect_headers_and_footers=True), step("plan_new"), step("plan_artifact_headers_footers"),
              ] + [step("plan_add", role="P", content=[{"kind": "block", "page": i, "block": 1}]) for i in range(4)] + [step("apply")], ["tagging.artifacts"],
             [H, W + "; pagination artifacts (Header, Footer)"],
             output=out(tree(*[N("P", f"{i}|{BODY[i]}") for i in range(4)]),
                        sequences=[["P", "Artifact[Pagination]/Header", "Artifact[Pagination]/Footer"]] * 4)))
    add(case(S, OP, "artifacts/an-elements-claim-beats-the-header-and-footer-sweep", furniture_doc().finish(),
             [step("extract", detect_headers_and_footers=True), step("plan_new"), step("plan_add", role="H1", content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_artifact_headers_footers")] + [step("plan_add", role="P", content=[{"kind": "block", "page": i, "block": 1}]) for i in range(4)] + [step("apply")],
             ["tagging.artifacts"], [H, "tagging doc: ArtifactHeadersAndFooters marks every block flagged as a running header or footer; an element's claim on the same content wins"],
             output=out(tree(N("H1", "0|Annual report 2026"), *[N("P", f"{i}|{BODY[i]}") for i in range(4)]),
                        sequences=[["P", "H1", "Artifact[Pagination]/Footer"]] + [["P", "Artifact[Pagination]/Header", "Artifact[Pagination]/Footer"]] * 3)))
    add(case(S, OP, "artifacts/unreferenced-marks-text-and-invisible-text-are-artifacts", A(),
             [EXTRACT, step("plan_new"), step("plan_add", role="H1", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")], ["tagging.artifacts"],
             [H, W + ": rules, backgrounds, shapes and text the plan leaves out"],
             output=out(tree(N("H1", "0|Heading one")), pages=[{"mcids": 1, "artifacts": 11}])))
    d = blocks_doc(["Visible words"])
    d.pages[0].raw("BT /F1 12 Tf 3 Tr 72 400 Td (Hidden words) Tj ET")
    add(case(S, OP, "artifacts/invisible-text-layer-is-an-artifact", d.finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")], ["tagging.artifacts"],
             [H, W + "; ISO 32000-2 9.3.6 (text rendering mode 3)"], output=out(tree(N("P", "0|Visible words")), pages=[{"mcids": 1, "artifacts": 1}])))
    d = blocks_doc(["Body"])
    d.pages[0].raw("/Artifact <</Type /Pagination /Subtype /Footer>> BDC\nBT /F1 12 Tf 72 100 Td (Old footer) Tj ET\nEMC")
    add(case(S, OP, "artifacts/existing-artifact-sequences-are-rebuilt-so-text-can-become-content", d.finish(),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]),
              step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 1}]), step("apply")], ["tagging.artifacts"],
             [H, "tagging doc: artifact sequences the file already had are removed and rebuilt, so nothing ends up as tagged content inside an artifact"],
             output=out(tree(N("P", "0|Body"), N("P", "0|Old footer")), sequences=[["P", "P"]])))
    add(case(S, OP, "artifacts/other-marked-content-is-kept", _span_doc(),
             [EXTRACT, step("plan_new"), step("plan_add", role="P", content=[{"kind": "block", "page": 0, "block": 0}]), step("apply")], ["tagging.artifacts", "tagging.rewrite"],
             [H, "tagging doc: other marked content the file had (/Span, /OC) is kept as it was"],
             output=out(tree(N("P", "0|Inside a span")))))

    # -- happy path options ---------------------------------------------------------------------------------------
    R = {"default": "P", "blocks": {"0:0": "H1", "0:2": "LI", "0:3": "TABLE"}}
    def ro(**opt):
        return [EXTRACT, step("tag", roles=R, options=opt)]
    li = lambda lbl, body: N("LI", N("Lbl", lbl), N("LBody", body)) if lbl else N("LI", N("LBody", body))
    base_k = ARTICLE_TREE["k"][0]["k"]
    add(case(S, OP, "options/splitblocks-false-keeps-the-block-as-one-item", A(), ro(split_list_blocks=False), ["tagging.options.splitblocks"], [H, OPT + ".SplitListBlocks"],
             output=out(tree(base_k[0], base_k[1], N("L", N("LI", N("Lbl", "0|1."), N("LBody", "0|first item", "0|2. second item"))), base_k[3]))))
    add(case(S, OP, "options/splitlabels-false-leaves-the-label-in-the-body", A(), ro(split_list_labels=False), ["tagging.options.splitlabels"], [H, OPT + ".SplitListLabels"],
             output=out(tree(base_k[0], base_k[1], N("L", N("LI", N("LBody", "0|1. first item")), N("LI", N("LBody", "0|2. second item"))), base_k[3]))))
    d = untagged([[["A- first entry", "B- second entry"]]])
    add(case(S, OP, "options/islistlabel-names-the-labels", d.finish(), [EXTRACT, step("tag", roles={"default": "LI"}, options={"is_list_label": ["A-", "B-"]})],
             ["tagging.options.islistlabel"], [H, OPT + ".IsListLabel"],
             output=out(tree(N("L", N("LI", N("Lbl", "0|A-"), N("LBody", "0|first entry")), N("LI", N("Lbl", "0|B-"), N("LBody", "0|second entry")))))))
    add(case(S, OP, "options/default-labels-do-not-know-a-letter-and-dash-so-the-block-is-one-item", untagged([[["A- first entry", "B- second entry"]]]).finish(),
             [EXTRACT, step("tag", roles={"default": "LI"})], ["tagging.options.islistlabel"], [H, OPT + ".IsListLabel default recognises a bullet or a number, not 'A-'; a block with no label word is one item"],
             output=out(tree(N("L", N("LI", N("LBody", "0|A- first entry", "0|B- second entry")))))))
    th = lambda t, sc=None: N("TH", t, scope=sc) if sc else N("TH", t)
    tb = lambda *rows: N("Table", *rows)
    add(case(S, OP, "options/headerrows-zero-has-no-header-cells", A(), ro(table_header_rows=0), ["tagging.options.headerrows"], [H, OPT + ".TableHeaderRows"],
             output=out(tree(base_k[0], base_k[1], base_k[2], tb(N("TR", N("TD", "0|Name"), N("TD", "0|Age")), N("TR", N("TD", "0|Bob"), N("TD", "0|42")), N("TR", N("TD", "0|Ann"), N("TD", "0|37")))))))
    add(case(S, OP, "options/headerrows-two", A(), ro(table_header_rows=2), ["tagging.options.headerrows"], [H, OPT + ".TableHeaderRows"],
             output=out(tree(base_k[0], base_k[1], base_k[2], tb(N("TR", th("0|Name", "Column"), th("0|Age", "Column")), N("TR", th("0|Bob", "Column"), th("0|42", "Column")),
                                                                 N("TR", N("TD", "0|Ann"), N("TD", "0|37")))))))
    add(case(S, OP, "options/headercolumns-one-and-the-two-scopes", A(), ro(table_header_columns=1), ["tagging.options.headercolumns", "tagging.options.rowscope", "tagging.options.columnscope"], [H, OPT + ".TableHeaderColumns, HeaderRowScope, HeaderColumnScope"],
             output=out(tree(base_k[0], base_k[1], base_k[2], tb(N("TR", th("0|Name", "Column"), th("0|Age", "Column")), N("TR", th("0|Bob", "Row"), N("TD", "0|42")),
                                                                 N("TR", th("0|Ann", "Row"), N("TD", "0|37")))))))
    add(case(S, OP, "options/header-scopes-are-configurable", A(), ro(table_header_columns=1, header_row_scope="Both", header_column_scope="Column"),
             ["tagging.options.rowscope", "tagging.options.columnscope"], [H, OPT + ".HeaderRowScope, HeaderColumnScope"],
             output=out(tree(base_k[0], base_k[1], base_k[2], tb(N("TR", th("0|Name", "Both"), th("0|Age", "Both")), N("TR", th("0|Bob", "Column"), N("TD", "0|42")),
                                                                 N("TR", th("0|Ann", "Column"), N("TD", "0|37")))))))
    fd = furniture_doc(4).finish()
    add(case(S, OP, "options/furniture-default-makes-headers-and-footers-artifacts", fd,
             [step("extract", detect_headers_and_footers=True), step("tag", roles={"default": "P"})], ["tagging.options.furniture"], [H, OPT + ".KeepHeadersAndFooters (default false)"],
             steps_expect=[None, {"asked": [f"{i}:1" for i in range(4)]}],
             output=out(tree(*[N("P", f"{i}|{BODY[i]}") for i in range(4)]), sequences=[["P", "Artifact[Pagination]/Header", "Artifact[Pagination]/Footer"]] * 4)))
    add(case(S, OP, "options/keep-headers-and-footers-asks-for-them", fd,
             [step("extract", detect_headers_and_footers=True), step("tag", roles={"default": "P"}, options={"keep_headers_and_footers": True})], ["tagging.options.furniture"],
             [H, OPT + ".KeepHeadersAndFooters"], steps_expect=[None, {"asked": [f"{i}:{b}" for i in range(4) for b in range(3)]}],
             output=out(tree(*[x for i in range(4) for x in (N("P", f"{i}|Annual report 2026"), N("P", f"{i}|{BODY[i]}"), N("P", f"{i}|Confidential draft"))]))))
    return o


def _span_doc() -> bytes:
    d = blocks_doc(["Placeholder"])
    d.pages[0].ops = ["/Span BMC\nBT /F1 12 Tf 72 720 Td (Inside a span) Tj ET\nEMC"]
    return d.finish()
