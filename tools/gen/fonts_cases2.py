"""More cases of the `fonts` suite: the options of `EmbedFontProgram`, `/ToUnicode` filling, matching widths of embedded CFF programs, `.notdef` text and
the font file reader. Inputs are written by tools/gen/fonts_docs.py; every glyph of the test fonts is a rectangle whose box depends on its glyph id
(tools/gen/fonts_make.py), so the glyph a code draws is read from the saved program's outline box."""

from __future__ import annotations

from gen import fonts_docs as docs
from gen import fonts_make_data as fd
from gen.create_common import ISO, case
from gen.fonts_cases import F1, TT, doc
from gen.interpret_pdf import Pdf

SPECS: list = []
OP = "fontwork"
R = "docs/fonts.md (Embedding fonts into existing documents)"
RSTD = f"{ISO} 9.6.5.4 (encodings of TrueType fonts), 9.10.3 (ToUnicode CMaps)"


def B(ch, grow=0):
    return fd.bounds(ch, grow)


def embed_case(cid, rows, refs, steps, *, pdf=None, inputs=None, **kw):
    case(SPECS, cid, "fonts", rows, refs, steps, op=OP, create=False, input_pdf=pdf or doc(), inputs=inputs or {"f": TT}, **kw)


def emb(file="f", options=None, font=None):
    o = {"codes": [65, 66, 67]}
    o.update(options or {})
    return {"do": "embed_program", "font": font or F1(), "file": file, "options": o}


def one(expect):
    return {"fonts": {"count": 1, "items": [{"expect": expect}]}}


DIFF = doc(enc="/Encoding << /Type /Encoding /Differences [65 /B /A /C] >>")
UNKNOWN = doc(enc="/Encoding << /Type /Encoding /Differences [65 /foo /B /C] >>")


def embed_options():
    # Replace: the second program's glyphs are 20 units wider, so the box of every code shows which program the font ends with
    embed_case("embed/replace-swaps-program", ["fonts.embed.replace"], [R + " (Replace swaps the program of an already embedded font)"],
               [emb(), emb("a", {"replace": True})], inputs={"f": TT, "a": "kit-alt.ttf"},
               outputs=[one({"program": {"bounds_of": {"65": B("A", 20), "66": B("B", 20), "67": B("C", 20)}, "advances_match_widths": True}})],
               report={1: {"embedded_codes": [65, 66, 67]}})
    embed_case("embed/replace-off-keeps-first-program", ["fonts.embed.replace"], [R + " (without Replace the second embedding is refused and the first program stays)"],
               [emb(), emb("a", {"replace": False})], inputs={"f": TT, "a": "kit-alt.ttf"}, failures=[{"step": 1, "kind": "embed:AlreadyEmbedded"}],
               outputs=[one({"program": {"bounds_of": {"65": B("A"), "66": B("B"), "67": B("C")}}})])
    # GlyphForCode: code 65 draws B's glyph, 66 draws A's, 67 is left to the default rules
    embed_case("embed/glyph-for-code", ["fonts.embed.glyphforcode"], [R + " (GlyphForCode chooses the glyph of a code; 0 or less leaves the choice to the default rules)"],
               [emb(options={"glyph_for_code": {"65": fd.gid("B"), "66": fd.gid("A")}})],
               outputs=[one({"program": {"bounds_of": {"65": B("B"), "66": B("A"), "67": B("C")}, "advances_match_widths": True}, "widths": [fd.adv("A"), fd.adv("B"), fd.adv("C")]})])
    embed_case("embed/glyph-for-code-nonpositive-defaults", ["fonts.embed.glyphforcode"], [R + " (return 0 or less to leave the choice to the default rules)"],
               [emb(options={"glyph_for_code": {"65": 0, "66": -1}})],
               outputs=[one({"program": {"bounds_of": {"65": B("A"), "66": B("B"), "67": B("C")}}})])
    # CidsAreGlyphIds: the CIDs 2 and 3 are glyph ids of the program; without it they are found through the font's /ToUnicode
    t0 = docs.type0("00020003", "2 [650] 3 [700]")
    embed_case("embed/cids-are-glyph-ids", ["fonts.embed.cids"], [R + " (CidsAreGlyphIds: a character id is the glyph id in the program)", f"{ISO} 9.7.4.2 (glyph selection in CIDFontType2)"],
               [emb(options={"cids_are_glyph_ids": True, "codes": None})], pdf=t0,
               outputs=[one({"subtype": "Type0", "has_tag": True, "w_map": {"2": 650, "3": 700}, "cid_to_gid": "stream",
                             "program": {"bounds_of": {"2": B("A"), "3": B("B")}, "advances_match_widths": True}})], report={0: {"embedded_codes": [2, 3]}})
    tu = "/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /X def 1 begincodespacerange <0000> <FFFF> endcodespacerange 2 beginbfchar <0002> <0042> <0003> <0041> endbfchar endcmap end end"
    t1 = docs.type0("00020003", "2 [650] 3 [700]", tu=tu)
    embed_case("embed/cids-through-unicode", ["fonts.embed.cids"], [R + " (without CidsAreGlyphIds glyphs are found through Unicode, here the /ToUnicode map: CID 2 is B, CID 3 is A)"],
               [emb(options={"cids_are_glyph_ids": False, "codes": None})], pdf=t1,
               outputs=[one({"program": {"bounds_of": {"2": B("B"), "3": B("A")}, "advances_match_widths": True}, "w_map": {"2": 650, "3": 700}})])
    embed_case("embed/cids-no-unicode-means-missing", ["fonts.embed.cids", "fonts.embed.missing"], [R + " (a composite font without /ToUnicode has no Unicode for its CIDs, so without CidsAreGlyphIds they have no glyph)"],
               [emb(options={"cids_are_glyph_ids": False, "codes": None, "missing": "use_notdef"})], pdf=t0, report={0: {"missing_codes": [2, 3], "embedded_codes": []}})
    embed_case("embed/cids-glyph-id-out-of-range", ["fonts.embed.cids", "fonts.embed.errors"], [R + " (a CID that is no glyph of the program has no glyph; Refuse says which)"],
               [emb(options={"cids_are_glyph_ids": True, "codes": None, "missing": "refuse"})], pdf=docs.type0("0002FFF0", "2 [650]"),
               failures=[{"step": 0, "kind": "embed:NoGlyphForCode"}], failure_codes={0: "65520"}, outputs=[{}])
    # WriteToUnicode: a /Differences encoding is rewritten to glyph names the program knows, so the map is written to keep the characters
    embed_case("embed/write-tounicode-on", ["fonts.embed.writetounicode"], [R + " (WriteToUnicode, default true, writes /ToUnicode where the written encoding no longer names the characters)", RSTD],
               [emb()], pdf=DIFF, report={0: {"to_unicode_written": True}},
               outputs=[dict(one({"to_unicode": {"65": "B", "66": "A", "67": "C"}}), ptext=[{"page": 0, "equals": "BAC"}])])
    embed_case("embed/write-tounicode-off", ["fonts.embed.writetounicode"], [R + " (WriteToUnicode false writes no map)"],
               [emb(options={"write_to_unicode": False})], pdf=DIFF, report={0: {"to_unicode_written": False}},
               outputs=[one({"to_unicode": None})])
    embed_case("embed/write-tounicode-not-needed", ["fonts.embed.writetounicode"], [R + " (a WinAnsi font keeps its encoding, so no map is needed)"],
               [emb()], report={0: {"to_unicode_written": False}}, outputs=[one({"to_unicode": None, "encoding": "WinAnsiEncoding"})])
    # OverrideToUnicode: an earlier entry for code 65 ('Z') stays unless the option is on
    pre = {"do": "set_to_unicode", "font": F1(), "entries": {"65": "Z"}, "code_length": 1}
    embed_case("embed/override-tounicode-off-keeps-entry", ["fonts.embed.overridetounicode"], [R + " (false adds only codes the map does not cover)"],
               [pre, emb(options={"code_to_unicode": {"65": "Y"}})], pdf=DIFF, outputs=[one({"to_unicode": {"65": "Z", "66": "A", "67": "C"}})])
    embed_case("embed/override-tounicode-on-replaces-entry", ["fonts.embed.overridetounicode"], [R + " (true writes over existing entries for the same codes)"],
               [pre, emb(options={"override_to_unicode": True, "code_to_unicode": {"65": "Y"}})], pdf=DIFF, outputs=[one({"to_unicode": {"65": "Y", "66": "A", "67": "C"}})])
    # CodeToUnicode: text for a code the encoding cannot name; it selects the glyph through the program's Unicode map and is written to /ToUnicode
    embed_case("embed/code-to-unicode-selects-glyph", ["fonts.embed.codetounicode"], [R + " (CodeToUnicode selects glyphs through the program's Unicode map and is written into /ToUnicode)"],
               [emb(options={"code_to_unicode": {"65": "Q"}})], pdf=UNKNOWN, report={0: {"embedded_codes": [65, 66, 67], "missing_codes": []}},
               outputs=[one({"to_unicode": {"65": "Q", "66": "B", "67": "C"}, "program": {"bounds_of": {"65": B("Q"), "66": B("B"), "67": B("C")}}})])
    embed_case("embed/code-to-unicode-absent-means-missing", ["fonts.embed.codetounicode", "fonts.embed.missing"], [R + " (without it the unnamed code has no glyph)"],
               [emb()], pdf=UNKNOWN, report={0: {"embedded_codes": [66, 67], "missing_codes": [65]}},
               outputs=[one({"program": {"bounds_of": {"66": B("B"), "67": B("C")}}})])
    embed_case("embed/code-to-unicode-text-only", ["fonts.embed.codetounicode"], [R + " (text of several characters goes to /ToUnicode; the glyph stays the encoding's)"],
               [emb(options={"code_to_unicode": {"65": "xy"}})],
               outputs=[one({"to_unicode": {"65": "xy", "66": "B", "67": "C"}, "program": {"bounds_of": {"65": B("A"), "66": B("B"), "67": B("C")}}})])


def embed_errors_and_program():
    t3 = Pdf("BT /F1 12 Tf 20 100 Td (A) Tj ET")
    cp = t3.stream("", "1000 0 0 0 750 750 d1 0 0 750 750 re f")
    n = t3.add(f"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 750 750] /FontMatrix [0.001 0 0 0.001 0 0] /CharProcs << /a {cp} 0 R >> /Encoding << /Type /Encoding /Differences [65 /a] >> /FirstChar 65 /LastChar 65 /Widths [1000] >>")
    t3.resources = f"/Font << /F1 {n} 0 R >>"
    embed_case("embed/type3-refused", ["fonts.embed.errors"], [R + " (a Type 3 font's glyphs are content streams, not a font program)"], [emb()], pdf=t3.finish(),
               failures=[{"step": 0, "kind": "embed:Type3Font"}], outputs=[{}])
    embed_case("embed/cid-font-type0-descendant-unsupported", ["fonts.embed.errors"], [R + " (a CIDFontType0 descendant is not a font this API embeds into)"],
               [emb(options={"codes": None})], pdf=docs.type0("00020003", "2 [650]", sub="CIDFontType0"), failures=[{"step": 0, "kind": "embed:UnsupportedFont"}], outputs=[{}])
    # the largest TrueType program a font file can hold (65 535 glyphs) is accepted whole and as a subset; the library's bound is never reached by a valid file
    embed_case("embed/largest-program-whole", ["fonts.embed.program", "fonts.embed.subset"], [R + " (a program of 65 535 glyphs, the most a TrueType file can hold, embeds whole with glyph ids kept)", "OpenType maxp: numGlyphs is a uint16"],
               [emb(options={"subset": False})], inputs={"f": "kit-huge.ttf"},
               outputs=[one({"has_tag": False, "program": {"glyph_count": 65535, "advances_match_widths": True}, "widths": [fd.adv("A"), fd.adv("B"), fd.adv("C")]})])
    # symbolic subset: the program has only a (3,0) map, so the font is written symbolic and codes reach glyphs through 0xF000 + code
    sym = docs.multi([{"base": "KitText", "flags": 4, "enc": "", "widths": [fd.adv("A"), fd.adv("B"), fd.adv("C")], "text": "ABC"}])
    embed_case("embed/symbolic-program", ["fonts.embed.program"], [R + " (symbolic fonts: codes reach glyphs through a (3,0) character map and /Encoding is removed)", f"{ISO} 9.6.5.4"],
               [emb("s")], pdf=sym, inputs={"s": "kit-symbolic.ttf"}, report={0: {"symbolic": True}},
               outputs=[one({"encoding": None, "descriptor": {"flags": 4}, "program": {"bounds_of": {"65": B("A"), "66": B("B"), "67": B("C")}, "advances_match_widths": True}})])
    embed_case("embed/program-removes-input-defect", ["fonts.embed.program"], [R + " (ISO 14289-1 7.21.4.1: every font program is embedded; 7.21.5: its advances agree with /Widths)", "ISO 14289-1 7.21.4.1, 7.21.5"],
               [emb()], outputs=[{"verapdf": {"flavour": "ua1", "absent": ["7.21.4.1", "7.21.5"]}}], expect={"input_verapdf": {"flavour": "ua1", "present": ["7.21.4.1"]}})
    wide = doc(widths=[fd.adv("A") + 50, fd.adv("B"), fd.adv("C")])
    embed_case("embed/keep-program-leaves-widths-disagreeing", ["fonts.embed.widths", "fonts.embed.program"], [R + " (KeepProgram leaves the program's advances: 7.21.5 then fails)", "ISO 14289-1 7.21.5"],
               [emb(options={"widths": "keep_program"})], pdf=wide, outputs=[{"verapdf": {"flavour": "ua1", "absent": ["7.21.4.1"], "present": ["7.21.5"]}}])
    embed_case("embed/adjust-program-satisfies-widths", ["fonts.embed.widths", "fonts.embed.program"], [R + " (AdjustProgram carries the PDF's widths into the subset: 7.21.5 holds)", "ISO 14289-1 7.21.5"],
               [emb(options={"widths": "adjust_program"})], pdf=wide, outputs=[{"verapdf": {"flavour": "ua1", "absent": ["7.21.4.1", "7.21.5"]}}])


def tounicode_fill():
    r = R + " (Filling in /ToUnicode)"
    # an embedded font with a /Differences encoding and no map: names from the encoding give the values
    ttf = docs.ttf_doc([fd.adv("A"), fd.adv("B"), fd.adv("C")], enc="/Encoding << /Type /Encoding /Differences [65 /B /A /C] >>", text="AB")
    case(SPECS, "tounicode/fill-from-glyph-names", "fonts", "fonts.tounicode.fill", [r, "ISO 14289-1 7.21.7"], [{"do": "add_missing_tounicode"}], op=OP, create=False, input_pdf=ttf,
         report={0: {"codes_added": 2, "fonts_changed": 1, "fonts_with_unknown_codes": 0, "entries": [{"base_font": "KitText", "codes_added": 2, "codes_from_caller": 0, "map_rewritten": False, "codes_without_unicode": []}]}},
         outputs=[one({"to_unicode": {"65": "B", "66": "A"}})])
    # a composite font whose program has no character map and no glyph names, and no /ToUnicode: nothing can say what its glyphs are, so they are listed
    anon = docs.type0("00020003", "2 [650] 3 [700]", embedded=docs.cc.font("kit-anon.ttf"), base="KitAnon")
    case(SPECS, "tounicode/fill-unreadable-codes-reported", "fonts", "fonts.tounicode.fill", [r + ": nothing is guessed, a code the chain cannot read is listed with what is known of it"], [{"do": "add_missing_tounicode"}], op=OP, create=False, input_pdf=anon,
         report={0: {"codes_added": 0, "fonts_changed": 0, "fonts_with_unknown_codes": 1, "entries": [{"base_font": "KitAnon", "codes_added": 0, "codes_from_caller": 0, "codes_without_unicode": [2, 3]}]}}, outputs=[one({"to_unicode": None})])
    case(SPECS, "tounicode/fill-caller-text", "fonts", "fonts.tounicode.fill", [r + " (CodeToText supplies text for codes no source can read; null leaves the code unmapped)"],
         [{"do": "add_missing_tounicode", "choose": {"2": "x"}}], op=OP, create=False, input_pdf=anon,
         report={0: {"codes_added": 1, "fonts_changed": 1, "fonts_with_unknown_codes": 1, "entries": [{"codes_added": 1, "codes_from_caller": 1, "codes_without_unicode": [3]}]}},
         outputs=[one({"to_unicode": {"2": "x"}, "program": {"has_name": True}})])
    # a range that crosses a boundary of the last code byte is written again as ranges within one block of 256 codes (ISO 32000-2 9.10.3)
    tu = "/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /X def 1 begincodespacerange <0000> <FFFF> endcodespacerange 1 beginbfrange <0000> <FFFF> <0000> endbfrange endcmap end end"
    wide_map = docs.type0("00020003", "2 [650] 3 [700]", tu=tu, embedded=docs.cc.font("kit-text.ttf"))
    case(SPECS, "tounicode/fill-rewrites-boundary-crossing-range", "fonts", "fonts.tounicode.fill", [r + " (a bfrange across a boundary of the last code byte is rewritten in ranges of at most 256 codes)", f"{ISO} 9.10.3"],
         [{"do": "add_missing_tounicode"}], op=OP, create=False, input_pdf=wide_map, report={0: {"entries": [{"map_rewritten": True}]}},
         outputs=[one({"to_unicode": {"2": "\u0002", "255": "\u00ff", "256": "\u0100", "300": "\u012c", "4660": "\u1234"}})])
    # encodings that already say what a code means are skipped
    case(SPECS, "tounicode/fill-skips-fonts-the-encoding-explains", "fonts", "fonts.tounicode.fill", [r + " (WinAnsi, MacRoman or Standard without /Differences are skipped)"], [{"do": "add_missing_tounicode"}], op=OP, create=False,
         input_pdf=docs.ttf_doc([fd.adv("A"), fd.adv("B"), fd.adv("C")]), report={0: {"codes_added": 0, "fonts_changed": 0, "entries": []}}, outputs=[one({"to_unicode": None})])


def widths_match():
    r = R + " (Widths of fonts that are already embedded)"
    w = [fd.adv("A") + 50, fd.adv("B"), fd.adv("C") - 30]
    prog = {"A": fd.adv("A"), "B": fd.adv("B"), "C": fd.adv("C")}
    case(SPECS, "widths/match-rewrites-cff-charstring-widths", "fonts", "fonts.widths.match", [r, "Adobe Technical Note 5177 section 3.1 (the width is the first operand of a charstring)"],
         [{"do": "match_widths"}], op=OP, create=False, input_pdf=docs.cff_doc(w),
         report={0: {"fonts_rewritten": 1, "entries": [{"outcome": "Matched", "base_font": "KitTextCFF",
                                                      "width_changes": [{"code": 65, "pdf_width": w[0], "program_width": prog["A"]}, {"code": 67, "pdf_width": w[2], "program_width": prog["C"]}]}]}},
         outputs=[one({"widths": w, "program": {"kind": "cff", "cff_widths": {"A": w[0], "B": w[1], "C": w[2]}, "glyph_count": len(fd.ORDER), "charset": fd.ORDER}})])
    case(SPECS, "widths/match-already-matching", "fonts", "fonts.widths.match", [r], [{"do": "match_widths"}], op=OP, create=False,
         input_pdf=docs.cff_doc([prog["A"], prog["B"], prog["C"]]), report={0: {"fonts_rewritten": 0, "entries": [{"outcome": "AlreadyMatching", "width_changes": []}]}},
         outputs=[one({"program": {"cff_widths": {"A": prog["A"], "B": prog["B"], "C": prog["C"]}}})])
    case(SPECS, "widths/match-tolerance-ignores-small-differences", "fonts", "fonts.widths.match", [r + " (Tolerance, in 1/1000 em, is how small a difference is ignored)"],
         [{"do": "match_widths", "tolerance": 60}], op=OP, create=False, input_pdf=docs.cff_doc(w),
         report={0: {"fonts_rewritten": 0, "entries": [{"outcome": "AlreadyMatching"}]}}, outputs=[one({"program": {"cff_widths": prog}})])
    case(SPECS, "widths/match-tolerance-below-difference-rewrites", "fonts", "fonts.widths.match", [r],
         [{"do": "match_widths", "tolerance": 40}], op=OP, create=False, input_pdf=docs.cff_doc(w),
         report={0: {"fonts_rewritten": 1, "entries": [{"outcome": "Matched", "width_changes": [{"code": 65}]}]}},
         outputs=[one({"program": {"cff_widths": {"A": w[0], "B": w[1], "C": w[2]}}})])
    case(SPECS, "widths/match-truetype-is-not-rewritten", "fonts", "fonts.widths.match", [r + " (TrueType, OpenType and Type 1 programs are examined but not rewritten)"],
         [{"do": "match_widths"}], op=OP, create=False, input_pdf=docs.ttf_doc(w), report={0: {"fonts_rewritten": 0, "entries": [{"outcome": "UnsupportedProgram"}]}},
         outputs=[one({"widths": w, "program": {"advances_match_widths": False}})])
    case(SPECS, "widths/match-satisfies-the-widths-clause", "fonts", "fonts.widths.match", [r, "ISO 14289-1 7.21.5"], [{"do": "match_widths"}], op=OP, create=False, input_pdf=docs.cff_doc(w),
         outputs=[{"verapdf": {"flavour": "ua1", "absent": ["7.21.5"]}}], expect={"input_verapdf": {"flavour": "ua1", "present": ["7.21.5"]}})


def notdef():
    r = R + " (.notdef text)"
    rn = {"page": 0, "font": "KitText", "font_resource": "F1", "codes": [255], "notdef_text": "\u00ff"}
    runs = [
        {**rn, "source": "PageContent", "render_mode": "Fill", "visible": True, "oc_visible": True, "shown_codes": [65, 255, 67], "text": "A\u00ffC", "groups": []},
        {**rn, "source": "PageContent", "render_mode": "Invisible", "visible": False, "oc_visible": True, "shown_codes": [255, 66], "text": "\u00ffB", "groups": []},
        {**rn, "source": "PageContent", "render_mode": "Fill", "visible": False, "oc_visible": False, "shown_codes": [67, 255], "text": "C\u00ff", "groups": ["Hidden"]},
        {**rn, "source": "Form", "render_mode": "Fill", "visible": True, "oc_visible": True, "shown_codes": [65, 255], "text": "A\u00ff", "groups": []},
        {**rn, "source": "AnnotationAppearance", "render_mode": "Fill", "visible": True, "oc_visible": True, "shown_codes": [66, 255], "text": "B\u00ff", "groups": []},
    ]
    nd = docs.notdef_doc()
    ed = {"open": {"editing": True}}
    case(SPECS, "notdef/find-sources-visibility-and-groups", "fonts", ["fonts.notdef.find"], [r, f"{ISO} 9.3.6 (text rendering mode 3 is invisible), 8.11.4 (optional content)"],
         [{"do": "find_notdef"}], op=OP, create=False, input_pdf=nd, report={0: {"runs": runs}}, extra_args=ed, outputs=[{}])
    keep = lambda t, page=0: {"reason": "Visible", "font": "KitText", "page": page, "text": t}  # noqa: E731
    full_page = [[65, 255, 67], [255, 66], [67, 255]]
    case(SPECS, "notdef/remove-invisible-only-by-default", "fonts", ["fonts.notdef.remove", "fonts.notdef.scope"], [r + " (the default Scope removes only text that is not visible)"],
         [{"do": "remove_notdef"}], op=OP, create=False, input_pdf=nd, extra_args=ed,
         report={0: {"glyphs_removed": 2, "operators_changed": 2, "streams_changed": 1, "removed": [runs[1], runs[2]], "kept": [keep("A\u00ffC"), keep("A\u00ff"), keep("B\u00ff")]}},
         outputs=[{"shown": {"page": [[65, 255, 67], [66], [67]], "forms": [[[65, 255]]], "annots": [[[66, 255]]]}}])
    case(SPECS, "notdef/remove-all-scope", "fonts", ["fonts.notdef.remove", "fonts.notdef.scope"], [r + " (Scope All removes visible .notdef too)"],
         [{"do": "remove_notdef", "options": {"scope": "All"}}], op=OP, create=False, input_pdf=nd, extra_args=ed,
         report={0: {"glyphs_removed": 5, "operators_changed": 5, "streams_changed": 3, "removed": runs, "kept": []}},
         outputs=[{"shown": {"page": [[65, 67], [66], [67]], "forms": [[[65]]], "annots": [[[66]]]}, "ptext": [{"page": 0, "contains": "A C"}]}])
    case(SPECS, "notdef/remove-dry-run-changes-nothing", "fonts", ["fonts.notdef.remove", "fonts.notdef.dryrun"], [r + " (DryRun reports what would change and changes nothing)"],
         [{"do": "remove_notdef", "options": {"dry_run": True, "scope": "All"}}], op=OP, create=False, input_pdf=nd, extra_args=ed,
         report={0: {"glyphs_removed": 5, "streams_changed": 3, "removed": runs}},
         outputs=[{"shown": {"page": [[65, 255, 67], [255, 66], [67, 255]], "forms": [[[65, 255]]], "annots": [[[66, 255]]]}}])
    case(SPECS, "notdef/remove-include-filter-by-page-and-font", "fonts", ["fonts.notdef.remove", "fonts.notdef.include"], [r + " (Include filters the runs; one that is excluded is kept with the reason ExcludedByCaller)"],
         [{"do": "remove_notdef", "options": {"scope": "All", "include_only_font": "NoSuchFont"}}], op=OP, create=False, input_pdf=nd, extra_args=ed,
         report={0: {"glyphs_removed": 0, "removed": [], "kept": [{"reason": "ExcludedByCaller", "text": "A\u00ffC"}, {"reason": "ExcludedByCaller"}, {"reason": "ExcludedByCaller"}, {"reason": "ExcludedByCaller"}, {"reason": "ExcludedByCaller"}]}},
         outputs=[{"shown": {"page": full_page, "forms": [[[65, 255]]], "annots": [[[66, 255]]]}}])
    case(SPECS, "notdef/remove-include-keeps-matching-runs", "fonts", ["fonts.notdef.remove", "fonts.notdef.include"], [r + " (Include true for every run of the named font)"],
         [{"do": "remove_notdef", "options": {"scope": "All", "include_only_font": "KitText"}}], op=OP, create=False, input_pdf=nd, extra_args=ed,
         report={0: {"glyphs_removed": 5, "kept": []}}, outputs=[{"shown": {"page": [[65, 67], [66], [67]], "forms": [[[65]]], "annots": [[[66]]]}}])


def file_reader():
    r = "docs/fonts.md (Low level: PdfFontFile)"
    wide_adv = lambda ch: fd.adv(ch) + 100  # noqa: E731
    rep = lambda **k: {0: k}  # noqa: E731
    kinds = [("file/open-opentype-cff", "kit-text.otf", {"kind": "OpenTypeCff", "postscript_name": "KitTextCFF", "has_glyph_names": True, "has_unicode_cmap": True, "units_per_em": 1000,
                                                       "name_glyphs": [2, 68, 0], "unicode_glyphs": [2, 68, 0], "glyph_names": [".notdef", "A"], "advances": [fd.adv("A"), fd.adv("B")]}),
             ("file/open-bare-cff", "kit-text.cff", {"kind": "Cff", "postscript_name": "KitTextCFF", "has_glyph_names": True, "has_unicode_cmap": False, "has_symbolic_cmap": False,
                                                     "name_glyphs": [2, 68, 0], "unicode_glyphs": [0, 0, 0], "glyph_names": [".notdef", "A"], "advances": [fd.adv("A"), fd.adv("B")], "units_per_em": 1000,
                                                     "fs_type": 0, "rights": "Installable"}),
             ("file/open-symbolic-cmap", "kit-symbolic.ttf", {"kind": "TrueType", "has_symbolic_cmap": True, "has_unicode_cmap": False, "symbolic_glyphs": [2, 3, 0], "unicode_glyphs": [0, 0, 0]}),
             ("file/open-without-cmap", "kit-nocmap.ttf", {"kind": "TrueType", "has_symbolic_cmap": False, "has_unicode_cmap": False, "unicode_glyphs": [0, 0, 0], "symbolic_glyphs": [0, 0, 0]})]
    for cid, f, rp in kinds:
        step = {"do": "font_file", "file": "f", "unicode": [65, 0xE9, 0x10000], "names": ["A", "eacute", "nothing"], "glyph_names": [0, 2], "advances": [2, 3], "symbolic": [65, 66, 0x7F0]}
        case(SPECS, cid, "fonts", ["fonts.file.open", "fonts.file.lookup"], [r, "OpenType cmap, post, CFF tables"], [step], op=OP, create=False, input_pdf=doc(), inputs={"f": f}, report=rep(**rp), outputs=[{}])
    case(SPECS, "file/open-collection-face-index", "fonts", ["fonts.file.open"], [r + " (a collection yields the face at FaceIndex)"],
         [{"do": "font_file", "file": "f", "face_index": 1, "advances": [2]}], op=OP, create=False, input_pdf=doc(), inputs={"f": "kit-text.ttc"},
         report=rep(kind="TrueType", postscript_name="KitFaceOne", advances=[wide_adv("A")]), outputs=[{}])
    case(SPECS, "file/open-face-index-out-of-range", "fonts", ["fonts.file.open"], [r + " (a face the collection does not have is refused)"],
         [{"do": "font_file", "file": "f", "face_index": 5}], op=OP, create=False, input_pdf=doc(), inputs={"f": "kit-text.ttc"}, failures=[{"step": 0, "kind": "format"}], outputs=[{}])
    case(SPECS, "file/open-negative-face-index", "fonts", ["fonts.file.open"], [r + " (a negative FaceIndex is an argument error)"],
         [{"do": "font_file", "file": "f", "face_index": -1}], op=OP, create=False, input_pdf=doc(), inputs={"f": TT}, failures=[{"step": 0, "kind": "argument"}], outputs=[{}])
    case(SPECS, "file/open-damaged-refused", "fonts", ["fonts.file.open"], [r + " (damaged data is a format error)"],
         [{"do": "font_file", "file": "f"}], op=OP, create=False, input_pdf=doc(), inputs={"f": "kit-damaged.bin"}, files={"kit-damaged.bin": b"OTTO\x00\x01\x00\x00 this is not a font program"}, failures=[{"step": 0, "kind": "format"}], outputs=[{}])
    case(SPECS, "file/try-advance-never-throws", "fonts", ["fonts.file.lookup"], [r + " (TryGetAdvanceWidth returns false for a glyph outside the font and never throws)"],
         [{"do": "font_file", "file": "f", "try": [2, 3, 9999, -1]}], op=OP, create=False, input_pdf=doc(), inputs={"f": TT},
         report=rep(try_ok=[True, True, False, False], try_values=[fd.adv("A"), fd.adv("B"), 0, 0]), outputs=[{}])
    case(SPECS, "file/advance-of-missing-glyph", "fonts", ["fonts.file.lookup"], [r + " (GetAdvanceWidth is checked against the glyph range)"],
         [{"do": "font_file", "file": "f", "advances": [2, 9999]}], op=OP, create=False, input_pdf=doc(), inputs={"f": TT}, failures=[{"step": 0, "kind": "argument"}], outputs=[{}])
    rights = [("restricted", 0x0002, "Restricted", False, True), ("preview", 0x0004, "PreviewAndPrint", True, True), ("editable", 0x0008, "Editable", True, True),
              ("nosubset", 0x0100, "Installable", True, False), ("bitmaponly", 0x0200, "BitmapOnly", False, True), ("restricted-preview-mix", 0x0006, "PreviewAndPrint", True, True)]
    for nm, bits, name, emb_ok, sub_ok in rights:
        case(SPECS, f"file/rights-{nm}", "fonts", ["fonts.file.rights"], [r, "OpenType OS/2 table, fsType (bit 1 restricted, 2 preview and print, 3 editable, 8 no subsetting, 9 bitmap only)"]
             + (["OpenType OS/2, fsType (https://learn.microsoft.com/en-us/typography/opentype/spec/os2): Restricted License embedding takes effect only when bit 1 is the only one of bits 0-3 set; OS/2 versions 0-2 give the least restrictive set bit precedence and applications may assume that for a mix"] if nm == "restricted-preview-mix" else []),
             [{"do": "font_file", "file": "f"}], op=OP, create=False, input_pdf=doc(), inputs={"f": f"kit-text-{nm}.ttf"},
             report=rep(fs_type=bits, rights=name, allows_embedding=emb_ok, allows_subsetting=sub_ok), outputs=[{}])
    case(SPECS, "file/rights-installable", "fonts", ["fonts.file.rights"], [r, "OpenType OS/2 table, fsType 0"], [{"do": "font_file", "file": "f"}], op=OP, create=False, input_pdf=doc(),
         inputs={"f": TT}, report=rep(fs_type=0, rights="Installable", allows_embedding=True, allows_subsetting=True), outputs=[{}])


def build():
    embed_options()
    embed_errors_and_program()
    tounicode_fill()
    widths_match()
    notdef()
    file_reader()


def cases():
    SPECS.clear()
    build()
    return list(SPECS)
