"""`structure` cases: damaged trees read with diagnostics, missing content, `IsTagged`, and `RemoveTags`."""

from __future__ import annotations

from .structure_cases import KEEP, OP, R, S, base_k, rich
from .tag_common import case, step
from .tagging_docs import N, tree
from .tagging_pdf import Name, Raw, Ref, TaggedDoc, lit, untagged

D = "structure doc: damaged trees: reading never throws and never loops; each element is read once; what was found goes in tree.Diagnostics"


def small():
    """Document > [H1 "Head", P "Body one", P "Body two"], with the elements returned for damaging."""
    d = TaggedDoc()
    p = d.page()
    h, a, b = d.root_elem.add("H1"), d.root_elem.add("P"), d.root_elem.add("P")
    p.line("Head", h); p.gap(); p.line("Body one", a); p.gap(); p.line("Body two", b)
    return d, h, a, b


def cases() -> list:
    o: list = []
    add = o.append
    def damaged(cid, tweak, count, why, rows=("structure.damaged",), extra=None, steps=None, exp_steps=None):
        d, h, a, b = small()
        pdf = d.finish(tweak=lambda ctx: tweak(ctx, d, h, a, b))
        st = steps or [step("tree"), step("is_tagged")]
        ex = exp_steps or [{"tree": {"element_count": count, "diagnostics": {"nonempty": True}}}, {"is_tagged": True}]
        add(case(S, OP, "damaged/" + cid, pdf, st, list(rows), [R, D, why], steps_expect=ex, save={"mode": "none"}, output=None))
    damaged("an-element-that-lists-itself", lambda c, d, h, a, b: c.dicts[a.ref].update(K=[Ref(a.ref), *([c.dicts[a.ref]["K"]] if not isinstance(c.dicts[a.ref]["K"], list) else c.dicts[a.ref]["K"])]), 4,
            "ISO 32000-2 14.7.2: the structure hierarchy is a tree, not a graph (a cycle)")
    damaged("an-element-listed-twice", lambda c, d, h, a, b: c.dicts[d.root_elem.ref].update(K=[Ref(h.ref), Ref(a.ref), Ref(b.ref), Ref(h.ref)]), 4, "ISO 32000-2 14.7.2: an element has one parent (a shared element)")
    damaged("a-parent-that-does-not-list-the-element", lambda c, d, h, a, b: c.dicts[h.ref].update(P=Ref(a.ref)), 4, "ISO 32000-2 Table 355: /P is the parent that lists the element")
    damaged("a-kid-that-is-not-an-element-or-reference", lambda c, d, h, a, b: c.dicts[d.root_elem.ref].update(K=[Ref(h.ref), Ref(a.ref), Ref(b.ref), Raw(b"(junk)")]), 4,
            "ISO 32000-2 14.7.4: /K holds structure elements, marked-content references or object references")
    damaged("integer-content-without-a-page", lambda c, d, h, a, b: c.dicts[h.ref].pop("Pg"), 4, "ISO 32000-2 14.7.4.2: an integer kid needs the page from /Pg")
    damaged("the-same-marked-content-listed-twice", lambda c, d, h, a, b: c.dicts[a.ref].update(K=[1, 1]), 4, "ISO 32000-2 14.7.4.4: each marked-content sequence belongs to one element")
    damaged("a-cycle-through-two-elements", lambda c, d, h, a, b: (c.dicts[h.ref].update(K=[0, Ref(a.ref)]), c.dicts[a.ref].update(K=[1, Ref(h.ref)])), 4, "ISO 32000-2 14.7.2: a cycle of two")
    # the tree stays editable on what was read
    d, h, a, b = small()
    pdf = d.finish(tweak=lambda ctx: ctx.dicts[h.ref].update(P=Ref(a.ref)))
    add(case(S, OP, "damaged/edits-work-on-what-was-read", pdf, [step("set_prop", path=[0, 0], prop="alt", value="Edited"), step("tree")], ["structure.damaged"], [R, D + "; edits on a damaged tree work on what was read"],
             steps_expect=[None, {"tree": {"element_count": 4}}], save={"mode": "none"}, output=None))
    # missing content
    def missing(cid, tweak, expect, why):
        d, h, a, b = small()
        pdf = d.finish(tweak=lambda ctx: tweak(ctx, d, h, a, b))
        add(case(S, OP, "missing/" + cid, pdf, [step("tree"), step("find_missing")], ["structure.missing"], [R, why], steps_expect=[None, {"missing": expect}], save={"mode": "none"}, output=None))
    missing("a-reference-no-sequence-carries", lambda c, d, h, a, b: c.dicts[b.ref].update(K=[2, 99]), [{"mcid": 99, "page_index": 0}], "structure doc: FindMissingContent lists the references whose MCID no sequence carries")
    missing("none-missing-in-a-sound-tree", lambda c, d, h, a, b: None, [], "structure doc: FindMissingContent lists nothing for a sound tree")
    missing("another-unused-identifier", lambda c, d, h, a, b: c.dicts[a.ref].update(K=[1, 7]), [{"mcid": 7, "page_index": 0}],
            "structure doc: FindMissingContent reads the content streams")
    # is tagged
    t, p = TaggedDoc(), None
    p = t.page(); p.line("T", t.root_elem.add("P"))
    add(case(S, OP, "istagged/a-tagged-file", t.finish(), [step("is_tagged")], ["structure.istagged"], [R], steps_expect=[{"is_tagged": True}], save={"mode": "none"}, output=None))
    add(case(S, OP, "istagged/an-untagged-file", untagged([[["x"]]]).finish(), [step("is_tagged"), step("tree")], ["structure.istagged"], [R], steps_expect=[{"is_tagged": False}, {"tree": None}], save={"mode": "none"}, output=None))
    t = TaggedDoc(markinfo=True); p = t.page(); p.line("T", t.root_elem.add("P"))
    t2 = TaggedDoc(tagged=False, markinfo=True); t2.page().line("Only the mark")
    add(case(S, OP, "istagged/a-mark-info-alone", t2.finish(), [step("is_tagged")], ["structure.istagged"], [R + "; /MarkInfo /Marked true declares the file tagged"], steps_expect=[{"is_tagged": True}], save={"mode": "none"}, output=None))
    t3 = TaggedDoc(tagged=False, markinfo=False); pg = t3.page(); pg.ops.append("/P <</MCID 0>> BDC\nBT /F1 12 Tf 72 720 Td (Marked only) Tj ET\nEMC")
    add(case(S, OP, "istagged/marked-content-alone-is-not-seen-by-istagged", t3.finish(), [step("is_tagged"), step("remove_tags", options={"dry_run": True})], ["structure.istagged", "structure.remove"], [R + "; structure doc: marked content with identifiers and no tree is not seen by IsTagged, a dry-run RemoveTags finds it"],
            steps_expect=[{"is_tagged": False}, {"sequences_removed": 1}], save={"mode": "none"}, output=None))
    return o + remove_cases()


def remove_cases() -> list:
    o: list = []
    add = o.append
    RM, RR = "structure.remove", "structure.remove.result"
    rd = lambda: rich().finish()
    full = {"mark_info_removed": True, "structure_tree_removed": True, "struct_parents_removed": 2, "sequences_removed": 11, "streams_changed": 1}
    ONE = {"no_structure": True, "visible": True, "text_same_as_input": True}
    add(case(S, OP, "remove/everything-goes-and-the-page-reads-the-same", rd(), [step("remove_tags")], [RM, RR], [R, "structure doc: RemoveTags removes the tree, /MarkInfo, /StructParents and every sequence with an /MCID"],
             steps_expect=[{"mark_info_removed": True, "structure_tree_removed": True, "sequences_removed": 11, "streams_changed": 1, "struct_parents_removed": 2, "actual_text_kept": 0, "artifact_sequences_removed": 0, "warnings": []}],
             output={**ONE, "sequences": [[]]}))
    add(case(S, OP, "remove/convert-to-bmc-keeps-the-tag", rd(), [step("remove_tags", options={"marked_content": "ConvertToBmc"})], [RM], [R, "structure doc: with ConvertToBmc a sequence becomes a plain BMC with the same tag"],
             output={**ONE, "pages": [{"mcids": 0, "plain": 11}]}))
    d = TaggedDoc(); p = d.page(); e = d.root_elem.add("P"); p.line("Real", e); p.raw("/Artifact <</Type /Pagination /Subtype /Footer>> BDC\nBT /F1 12 Tf 72 40 Td (Foot) Tj ET\nEMC")
    add(case(S, OP, "remove/artifact-marks-stay-by-default", d.finish(), [step("remove_tags")], [RM, RR], [R, "structure doc: /Artifact sequences stay"],
             steps_expect=[{"sequences_removed": 1, "artifact_sequences_removed": 0}], output={**ONE, "sequences": [["Artifact[Pagination]/Footer"]]}))
    add(case(S, OP, "remove/artifact-marks-go-on-request", d.finish(), [step("remove_tags", options={"remove_artifact_marks": True})], [RM, RR], [R, "structure doc: RemoveArtifactMarks = true drops artifact marks as well"],
             steps_expect=[{"sequences_removed": 1, "artifact_sequences_removed": 1}], output={**ONE, "sequences": [[]]}))
    d = TaggedDoc(); p = d.page(); e = d.root_elem.add("Span")
    p.raw("/Span <</MCID 0 /ActualText (Replacement)>> BDC\nBT /F1 12 Tf 72 720 Td (Original) Tj ET\nEMC"); p.mcid = 1; p.mc_owner[0] = e; e.kids.append(("mc", 0, 0)); e.page = 0
    add(case(S, OP, "remove/a-sequence-with-actual-text-keeps-it", d.finish(), [step("remove_tags")], [RM, RR], [R, "structure doc: a sequence whose property list has /ActualText keeps a BDC with that text alone"],
             steps_expect=[{"actual_text_kept": 1, "sequences_removed": 1}], output={**ONE, "sequences": [["Span"]], "pages": [{"mcids": 0, "contains": ["ActualText"]}]}))
    add(case(S, OP, "remove/a-dry-run-reads-everything-and-changes-nothing", rd(), [step("remove_tags", options={"dry_run": True}), step("is_tagged")], [RM, RR], [R, "structure doc: DryRun returns the same counts and changes nothing"],
             steps_expect=[{"mark_info_removed": True, "structure_tree_removed": True, "sequences_removed": 11, "streams_changed": 1, "struct_parents_removed": 2}, {"is_tagged": True}],
             output={"catalog": {"marked": True, "struct_tree": True}, "visible": True}))
    add(case(S, OP, "remove/a-dry-run-needs-no-editing", rd(), [step("remove_tags", options={"dry_run": True})], [RM], [R, "structure doc: a dry run does not need AllowEditing"],
             steps_expect=[{"sequences_removed": 11}], open_={"editing": False}, save={"mode": "none"}))
    def form_doc(two_pages: bool):
        d = TaggedDoc(); p = d.page(); e = d.root_elem.add("P")
        p.xobjects["Fm"] = d.form("/P <</MCID 0>> BDC\nBT /F1 12 Tf 72 500 Td (Shared form) Tj ET\nEMC")
        p.ops.append("/Fm Do\n/Fm Do")
        if two_pages:
            q = d.page(); q.xobjects["Fm"] = p.xobjects["Fm"]; q.ops.append("/Fm Do")
        return d
    add(case(S, OP, "remove/a-shared-form-is-edited-once", form_doc(True).finish(), [step("remove_tags")], [RM, RR], [R, "structure doc: sequences in form XObjects are removed; a form used several times, on several pages, is edited once"],
             steps_expect=[{"sequences_removed": 1, "streams_changed": 1}], output={"no_structure": True, "visible": True}))
    add(case(S, OP, "remove/the-parent-key-of-an-annotation-goes", rd(), [step("remove_tags")], [RM, RR], [R, "structure doc: every /StructParent goes, on annotations as well"],
             output={**ONE, "annots": [[{"struct_parent": False}]]}))
    half = lambda **kw: TaggedDoc(**kw)
    t = half(); p = t.page(); p.line("Tree and no mark", t.root_elem.add("P"))
    add(case(S, OP, "remove/a-tree-without-mark-info", _no_markinfo(), [step("remove_tags")], [RM, RR], [R, "structure doc: the call cleans half-tagged files: a tree without /MarkInfo"],
             steps_expect=[{"structure_tree_removed": True, "mark_info_removed": False}], output=ONE))
    t2 = TaggedDoc(tagged=False, markinfo=True); t2.page().line("Only the mark")
    add(case(S, OP, "remove/a-mark-info-alone", t2.finish(), [step("remove_tags")], [RM, RR], [R, "structure doc: a /MarkInfo alone"], steps_expect=[{"mark_info_removed": True, "structure_tree_removed": False, "sequences_removed": 0}], output=ONE))
    t3 = TaggedDoc(tagged=False, markinfo=False); pg = t3.page(); pg.ops.append("/P <</MCID 0>> BDC\nBT /F1 12 Tf 72 720 Td (Marked only) Tj ET\nEMC")
    add(case(S, OP, "remove/marked-content-with-identifiers-and-no-tree", t3.finish(), [step("remove_tags")], [RM, RR], [R, "structure doc: marked content with identifiers and no tree"],
             steps_expect=[{"sequences_removed": 1, "structure_tree_removed": False}], output=ONE))
    t4 = untagged([[["Untagged"]]])
    add(case(S, OP, "remove/an-untagged-file-changes-nothing", t4.finish(), [step("remove_tags")], [RM, RR], [R], steps_expect=[{"mark_info_removed": False, "structure_tree_removed": False, "sequences_removed": 0, "streams_changed": 0, "struct_parents_removed": 0}], output=ONE))
    d = TaggedDoc(); p = d.page(); e = d.root_elem.add("P"); p.line("Text", e); p.raw("/OC /Hid BDC\nBT /F1 12 Tf 72 300 Td (Optional) Tj ET\nEMC\n/Span BMC\nBT /F1 12 Tf 72 280 Td (Spanned) Tj ET\nEMC")
    add(case(S, OP, "remove/optional-content-and-plain-spans-stay", d.finish(), [step("remove_tags")], [RM], [R, "structure doc: marked content without an /MCID stays"], output={**ONE, "sequences": [["OC", "Span"]]}))
    add(case(S, OP, "remove/then-the-file-can-be-tagged-again", rd(), [step("remove_tags"), step("extract"), step("tag", roles={"default": "P"})], [RM], [R, "structure doc: afterwards Tag and ApplyTagging accept the file"],
             output={"visible": True, "text_same_as_input": True, "catalog": {"marked": True, "struct_tree": True}}))
    return o


def _no_markinfo() -> bytes:
    t = TaggedDoc(markinfo=False); p = t.page(); p.line("Tree and no mark", t.root_elem.add("P")); return t.finish()
