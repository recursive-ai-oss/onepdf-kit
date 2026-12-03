"""`structure` cases, last part: tags removed from patterns, Type 3 glyph procedures, soft-mask groups and annotation appearances,
signed documents, and a tree deeper than the nesting limit."""

from __future__ import annotations

from pathlib import Path

from .structure_cases import OP, R, S
from .tag_common import case, step
from .tagging_pdf import Name, Raw, Ref, TaggedDoc, lit

RM, RR, RD = "structure.remove", "structure.remove.result", "structure.read"
DATA = Path(__file__).resolve().parent / "data" / "structure"
NOCOMP = {"mode": "full", "options": {"compress": False}}
MARK = "/Span <</MCID 0>> BDC\n{}\nEMC"


def base():
    """A tagged page (Document > P) whose text is the only marked content the structure tree knows about."""
    d = TaggedDoc()
    p = d.page()
    p.line("Tagged paragraph", d.root_elem.add("P"))
    return d, p


def pattern_doc():
    d, p = base()
    pat = d.pdf.stream({"Type": Name("Pattern"), "PatternType": 1, "PaintType": 1, "TilingType": 1, "BBox": [0, 0, 20, 20], "XStep": 20, "YStep": 20, "Resources": {}},
                       MARK.format("0.2 0.4 0.8 rg 0 0 10 10 re f").encode())
    p.resources["Pattern"] = {"Pa1": Ref(pat)}
    p.raw("/Artifact BMC\n/Pattern cs /Pa1 scn 100 300 100 100 re f\nEMC")
    return d.finish()


def type3_doc():
    d, p = base()
    proc = d.pdf.stream({}, ("1000 0 d0\n" + MARK.format("0 0 600 600 re f")).encode())
    font = d.pdf.add({"Type": Name("Font"), "Subtype": Name("Type3"), "FontBBox": [0, 0, 1000, 1000], "FontMatrix": [0.001, 0, 0, 0.001, 0, 0],
                      "CharProcs": {"a": Ref(proc)}, "Encoding": {"Type": Name("Encoding"), "Differences": [97, Name("a")]}, "FirstChar": 97, "LastChar": 97, "Widths": [1000]})
    p.resources["Font"] = {"F2": Ref(font)}
    p.raw("/Artifact BMC\nBT /F2 24 Tf 72 300 Td (a) Tj ET\nEMC")
    return d.finish()


def softmask_doc():
    d, p = base()
    group = d.pdf.stream({"Type": Name("XObject"), "Subtype": Name("Form"), "BBox": [0, 0, 612, 792], "Group": {"S": Name("Transparency"), "CS": Name("DeviceGray")}, "Resources": {}},
                         MARK.format("0.5 g 100 300 100 100 re f").encode())
    p.resources["ExtGState"] = {"GS1": {"Type": Name("ExtGState"), "SMask": {"Type": Name("Mask"), "S": Name("Luminosity"), "G": Ref(group)}}}
    p.raw("/Artifact BMC\nq /GS1 gs 0 0 1 rg 100 300 100 100 re f Q\nEMC")
    return d.finish()


def appearance_doc():
    d, p = base()
    form = d.form(MARK.format("BT /F1 12 Tf 4 4 Td (Stamped) Tj ET"))
    p.link((300, 600, 400, 640), "", subtype="Stamp", contents="Stamp", extra={"Name": Name("Approved"), "AP": {"N": Ref(form)}})
    return d.finish()


def deep_doc(depth: int):
    d = TaggedDoc()
    p = d.page()
    e = d.root_elem
    for _ in range(depth):
        e = e.add("Div")
    p.line("Deep text", e.add("P"))
    return d.finish()


def cases() -> list:
    o: list = []
    add = o.append
    ONE = {"no_structure": True, "visible": True, "objects_absent": ["/MCID"]}
    WHERE = "structure doc: every marked-content sequence that carries an /MCID goes, in the content of pages, form XObjects, tiling patterns, Type 3 glyph procedures, soft-mask groups and annotation appearances"
    for cid, doc, what in (("a-tiling-pattern", pattern_doc(), "a tiling pattern"), ("a-type-3-glyph-procedure", type3_doc(), "a Type 3 glyph procedure"),
                           ("a-soft-mask-group", softmask_doc(), "a soft-mask group"), ("an-annotation-appearance", appearance_doc(), "an annotation appearance")):
        add(case(S, OP, f"remove/sequences-in-{cid}-go-too", doc, [step("remove_tags")], [RM, RR], [R, WHERE + f" ({what})"],
                 steps_expect=[{"sequences_removed": 2, "streams_changed": 2}], save=NOCOMP, output=ONE))
    # -- signed documents ---------------------------------------------------------------------------------------------------
    signed = (DATA / "signed-marked-content.pdf").read_bytes()
    SG = "structure doc: a full save invalidates signatures; an incremental save keeps the signed revision (ISO 32000-2 12.8.1: the signature covers the byte ranges of the signed revision)"
    add(case(S, OP, "remove/a-full-save-invalidates-a-signature", signed, [step("remove_tags")], [RM], [R, SG], steps_expect=[{"sequences_removed": 1}],
             output={"signature_verifies": False, "no_structure": True}, note="the signature is made by openssl with the suite's test key (tools/gen/structure_signed.py)"))
    add(case(S, OP, "remove/an-incremental-save-keeps-the-signed-revision", signed, [step("remove_tags")], [RM], [R, SG], steps_expect=[{"sequences_removed": 1}],
             save={"mode": "incremental"}, output={"signature_verifies": True, "prefix_of_input": True, "no_structure": True},
             note="the signature is made by openssl with the suite's test key (tools/gen/structure_signed.py)"))
    # -- the nesting limit ---------------------------------------------------------------------------------------------------------------
    LIM = "structure doc: reading is iterative, stops at PdfLimits.MaxNestingDepth levels and puts what it found in tree.Diagnostics; it never throws"
    add(case(S, OP, "read/a-tree-deeper-than-the-nesting-limit-is-cut-with-a-diagnostic", deep_doc(60), [step("tree")], [RD, "structure.damaged"], [R, LIM],
             steps_expect=[{"tree_count_max": 30, "tree_diagnostics_min": 1}], open_={"editing": False, "limits": {"max_nesting_depth": 12}}, save={"mode": "none"}))
    add(case(S, OP, "read/a-tree-within-the-nesting-limit-is-read-whole", deep_doc(6), [step("tree")], [RD], [R, LIM],
             steps_expect=[{"tree": {"element_count": 8, "diagnostics": []}}], open_={"editing": False, "limits": {"max_nesting_depth": 12}}, save={"mode": "none"}))
    return o
