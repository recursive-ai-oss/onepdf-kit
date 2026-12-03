"""Cases of suite `forms`, part two: reset, rename, appearance generation and styling, flattening, scripts."""

from __future__ import annotations

from .edit_common import make_case, step
from .forms_cases import DOC, MAIL_R, NAME_R, OK_ERR, S12, S122, S124, std
from .forms_common import COMB, MULTILINE, PUSH, RO, FormDoc, nums

CLAUSE_AP = "ISO 32000-2 12.7.4 (field appearances) and 12.5.5 (appearance streams)"
FLAT = "ISO 32000-2 12.5.5 (algorithm for appearance streams: the transformed /BBox is fitted onto /Rect)"
FDOC = "docs/forms.md (flattening)"
RENAME = "ISO 32000-2 12.7.4.2 (partial names; full names are unique)"
NOTES = [20, 220, 180, 290]


def flat_form() -> FormDoc:
    d = FormDoc()
    d.text("t1", [20, 340, 180, 360], v="ValueOne", ap_text="ValueOne")
    d.text("t2", [20, 310, 180, 330], v="ValueTwo", ap_text="ValueTwo")
    d.text("t3", [20, 280, 180, 300], v="ValueThree", ap_text="ValueThree")
    d.check("cb", [20, 250, 36, 266], checked=True)
    return d


def cases() -> list:
    C = []

    def add(cid, d, steps, steps_expect, out, rows, refs, **kw):
        C.append(make_case("forms", "form_edit", cid, d.finish() if isinstance(d, FormDoc) else d, steps, steps_expect, out, rows, refs, **kw))

    # -- reset -------------------------------------------------------------------------------------------
    d = FormDoc()
    d.text("a", NAME_R, v="typed", dv="Default", ap_text="typed")
    add("reset/text-to-default", d, [step("reset", field="a")], None,
        {"fields": {"a": {"value": "Default"}}, "widgets": {"a": [{"text": "Default", "bbox_fits": True}]}}, ["forms.reset"],
        ["ISO 32000-2 12.7.4.1 Table 226 (/DV is the default value a reset restores)", DOC + " (reset)"])
    d = FormDoc()
    d.text("a", NAME_R, v="typed", ap_text="typed")
    add("reset/text-without-default-is-empty", d, [step("reset", field="a")], None,
        {"fields": {"a": {"value": None}}, "widgets": {"a": [{"text_empty": True}]}}, ["forms.reset"], ["ISO 32000-2 12.7.4.1", DOC + " (no /DV means empty)"])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146], checked=True)
    add("reset/checkbox-goes-off", d, [step("reset", field="agree")], None,
        {"fields": {"agree": {"as": ["Off"]}}}, ["forms.reset"], ["ISO 32000-2 12.7.4.2.3", DOC + " (off for buttons)"])
    d = FormDoc()
    d.radio("size", [[20, 100, 36, 116], [50, 100, 66, 116]], ["S", "M"], selected="M", extra="/DV /S")
    add("reset/radio-to-default-state", d, [step("reset", field="size")], None,
        {"fields": {"size": {"value": {"name": "S"}, "as": ["S", "Off"]}}}, ["forms.reset"], ["ISO 32000-2 12.7.4.2.4 (/DV names the default state)", DOC])
    d = FormDoc()
    d.choice("country", [20, 70, 180, 90], ["Norway", "Sweden"], v="Sweden", extra="/DV (Atlantis)")
    add("reset/default-outside-options-is-kept-as-is", d, [step("reset", field="country")], None,
        {"fields": {"country": {"value": "Atlantis"}}}, ["forms.reset"], [DOC + " (a default that is not among the options is stored as it is)"])
    d = FormDoc()
    d.text("a", NAME_R, v="typed", dv="D1")
    d.text("ro", MAIL_R, ff=RO, v="kept", dv="D2")
    d.check("agree", [20, 130, 36, 146], checked=True)
    d.radio("size", [[20, 100, 36, 116], [50, 100, 66, 116]], ["S", "M"], selected="M")
    d.choice("country", [20, 70, 180, 90], ["Norway", "Sweden"], v="Norway")
    d.push("go", [200, 20, 250, 40])
    d.sig("sg", [200, 60, 280, 100], signed=True)
    all_state = {"a": {"value": "D1"}, "ro": {"value": "kept"}, "agree": {"as": ["Off"]}, "size": {"as": ["Off", "Off"]}, "country": {"value": None}}
    add("reset/all-skips-read-only-buttons-and-signatures", d, [step("reset")], [{"count": 4}],
        {"fields": all_state, "field_names": ["a", "ro", "agree", "size", "country", "go", "sg"]}, ["forms.reset"],
        [DOC + " (ResetAll skips read-only fields, push buttons and signatures; it returns the number of fields reset)"])
    add("reset/all-with-override-read-only", d, [step("reset", options={"override_read_only": True})], [{"count": 5}],
        {"fields": {**all_state, "ro": {"value": "D2"}}}, ["forms.reset"], [DOC + " (OverrideReadOnly resets read-only fields too)"])
    add("reset/read-only-field-refused", d, [step("reset", field="ro")], [OK_ERR("ReadOnly", "ro")], {"fields": {"ro": {"value": "kept"}}},
        ["forms.reset", "forms.fill.errors"], [DOC + " (Reset throws for a read-only field unless overridden)"])
    add("reset/push-button-refused", d, [step("reset", field="go")], [OK_ERR("WrongType", "go")], None, ["forms.reset", "forms.fill.errors"],
        [DOC + " (Reset throws for a push button)"])
    add("reset/signature-refused", d, [step("reset", field="sg")], [OK_ERR("WrongType", "sg")], None, ["forms.reset", "forms.fill.errors"],
        [DOC + " (Reset throws for a signature)"])
    g = FormDoc()
    p = g.group("parent")
    g.text("kid", NAME_R, parent=p, v="x")
    add("reset/parent-refused", g, [step("reset", field="parent")], [OK_ERR("NotTerminal", "parent")], None, ["forms.reset", "forms.fill.errors"],
        [DOC + " (Reset throws for a field with children)"])

    # -- rename ------------------------------------------------------------------------------------------
    add("rename/terminal-field-keeps-widgets", std(), [step("rename", field="applicant.name", name="fullName")], None,
        {"field_names": ["applicant.fullName", "applicant.email", "notes", "pwd", "zip", "agree", "size", "country", "langs"],
         "widgets": {"applicant.fullName": [{"rect": NAME_R}]}, "acroform": {"fields": 8}}, ["forms.rename"], [RENAME, DOC.replace("filling", "renaming")])
    add("rename/via-field", std(), [step("rename", field="notes", name="comments", via="field")], None,
        {"field_names": ["applicant.name", "applicant.email", "comments", "pwd", "zip", "agree", "size", "country", "langs"]}, ["forms.rename"], [RENAME])
    d = FormDoc()
    d.text("a", NAME_R, v="kept value", ap_text="kept value")
    add("rename/keeps-value-and-appearance", d, [step("rename", field="a", name="b")], None,
        {"fields": {"b": {"value": "kept value"}}, "widgets": {"b": [{"ap_unchanged": "a", "text": "kept value"}]}}, ["forms.rename"], [RENAME])
    add("rename/parent-renames-every-descendant", std(), [step("rename", field="applicant", name="human")], None,
        {"field_names": ["human.name", "human.email", "notes", "pwd", "zip", "agree", "size", "country", "langs"]}, ["forms.rename"],
        [RENAME + ": renaming a parent changes the full name of every descendant"])
    add("rename/radio-group", std(), [step("rename", field="size", name="shirt")], None,
        {"field_names": ["applicant.name", "applicant.email", "notes", "pwd", "zip", "agree", "shirt", "country", "langs"]}, ["forms.rename"], [RENAME])
    add("rename/same-name-is-a-no-op", std(), [step("rename", field="notes", name="notes")], None,
        {"field_names": ["applicant.name", "applicant.email", "notes", "pwd", "zip", "agree", "size", "country", "langs"]}, ["forms.rename"],
        [RENAME, DOC + " (renaming to the current name does nothing)"])
    add("rename/clash-is-refused", std(), [step("rename", field="applicant.email", name="name")], [OK_ERR("NameInUse", "applicant.email")],
        {"field_names": ["applicant.name", "applicant.email", "notes", "pwd", "zip", "agree", "size", "country", "langs"]}, ["forms.rename", "forms.fill.errors"],
        [RENAME])
    add("rename/parent-onto-a-field-name-is-refused", std(), [step("rename", field="applicant", name="notes")], [OK_ERR("NameInUse", "applicant")], None,
        ["forms.rename", "forms.fill.errors"], [RENAME])
    d = FormDoc()
    ga, gb = d.group("A"), d.group("B")
    d.text("x", NAME_R, parent=ga)
    d.text("x", MAIL_R, parent=gb)
    add("rename/descendant-clash-is-refused", d, [step("rename", field="A", name="B")], [OK_ERR("NameInUse", "A")],
        {"field_names": ["A.x", "B.x"]}, ["forms.rename", "forms.fill.errors"], [RENAME + ": B.x would exist twice"])
    add("rename/name-with-a-period-is-refused", std(), [step("rename", field="notes", name="a.b")], [OK_ERR("InvalidName", "notes")], None,
        ["forms.rename", "forms.fill.errors"], [RENAME + ": the period separates the parts of a full name"])
    add("rename/empty-name-is-refused", std(), [step("rename", field="notes", name="")], [OK_ERR("InvalidName", "notes")], None,
        ["forms.rename", "forms.fill.errors"], [RENAME])
    add("rename/unknown-field", std(), [step("rename", field="missing", name="x")], [OK_ERR("UnknownField", "missing")], None,
        ["forms.rename", "forms.fill.errors"], [RENAME])
    add("rename/incremental-save", std(), [step("rename", field="notes", name="comments")], None,
        {"prefix": True, "field_names": ["applicant.name", "applicant.email", "comments", "pwd", "zip", "agree", "size", "country", "langs"]},
        ["forms.rename"], [RENAME, "ISO 32000-2 7.5.6 (incremental updates)"], save={"mode": "incremental"})

    # -- generating missing appearances ----------------------------------------------------------------
    def bare() -> FormDoc:
        d = FormDoc()
        d.text("name", NAME_R, v="Generated")
        d.text("notes", NOTES, ff=MULTILINE, v="one two three four five six seven eight nine ten", da="/Helv 10 Tf 0 g")
        d.choice("country", [20, 70, 180, 90], ["Norway", ("DK", "Denmark")], v="DK")
        d.choice("lang", [200, 60, 280, 140], ["en", "fr", "de"], combo=False, v="fr")
        d.check("agree", [20, 130, 36, 146], checked=True, ap=False)
        d.push("go", [200, 20, 250, 40])
        return d
    gen_expect = {"widgets": {"name": [{"ap": "stream", "text": "Generated", "bbox_fits": True}],
                              "notes": [{"ap": "stream", "text_contains": ["onetwothree"], "bbox_fits": True}],
                              "country": [{"ap": "stream", "text": "Denmark", "bbox_fits": True}],
                              "lang": [{"ap": "stream", "text_contains": ["fr"], "bbox_fits": True}],
                              "agree": [{"state_streams": ["Yes"], "bbox_fits": False}],
                              "go": [{"ap": "stream", "text_contains": ["Go"], "bbox_fits": True}]}}
    gen_expect["widgets"]["agree"] = [{"state_streams": ["Yes"]}]
    add("appearance-generate/every-widget", bare(), [step("generate_missing")], [{"count": 6}], gen_expect, ["forms.appearance.generate"],
        [CLAUSE_AP, DOC + " (GenerateMissingAppearances returns the number stored)"])
    add("appearance-generate/via-save-incremental", bare(), [step("generate_missing")], [{"count": 6}], {**gen_expect, "prefix": True},
        ["forms.appearance.generate"], [CLAUSE_AP], save={"mode": "incremental"})
    d = bare()
    d.need = True
    add("appearance-generate/clears-need-appearances", d, [step("generate_missing")], None, {**gen_expect, "acroform": {"need_appearances": False}},
        ["forms.appearance.generate", "forms.fill.appearances"], ["ISO 32000-2 12.7.3 Table 224", DOC + " (cleared once every widget has an appearance)"])
    d = FormDoc(need=True)
    d.text("name", NAME_R, v="Now current", ap_text="stale text")
    d.check("agree", [20, 130, 36, 146], checked=True)
    add("appearance-generate/need-appearances-rebuilds-text-keeps-button-art", d, [step("generate_missing")], None,
        {"widgets": {"name": [{"text": "Now current", "bbox_fits": True}], "agree": [{"ap_unchanged": True}]}, "acroform": {"need_appearances": False}},
        ["forms.appearance.generate"], [DOC + " (under /NeedAppearances text and choice fields are rebuilt, button art stays as stored)"])
    d = FormDoc()
    d.text("name", NAME_R, v="Stored", ap_text="Stored")
    add("appearance-generate/nothing-missing-changes-nothing", d, [step("generate_missing")], [{"count": 0}],
        {"widgets": {"name": [{"ap_unchanged": True}]}}, ["forms.appearance.generate"], [DOC])

    # -- styling -------------------------------------------------------------------------------------------
    def styled() -> FormDoc:
        d = FormDoc()
        d.text("name", NAME_R, v="Styled", ap_text="Styled")
        return d
    TBL = "ISO 32000-2 12.5.6.19 Table 192 (/MK: /BG background, /BC border colour)"
    add("appearance-style/background-rgb", styled(), [step("appearance", field="name", background={"rgb": [1, 1, 0.8]})], [{"count": 1}],
        {"widgets": {"name": [{"mk": {"BG": [1, 1, 0.8]}, "content_regex": [r"(?m)^\s*1(\.0+)? 1(\.0+)? 0?\.80* rg"], "text": "Styled", "bbox_fits": True}]}},
        ["forms.appearance.style"], [TBL, DOC + " (SetFieldAppearance returns the widgets rebuilt)"])
    add("appearance-style/via-field", styled(), [step("appearance", field="name", background={"gray": 0.5}, via="field")], [{"count": 1}],
        {"widgets": {"name": [{"mk": {"BG": [0.5]}, "content_regex": [r"0?\.50* g\b"]}]}}, ["forms.appearance.style"], [TBL])
    add("appearance-style/background-cmyk", styled(), [step("appearance", field="name", background={"cmyk": [0, 0.5, 1, 0]})], [{"count": 1}],
        {"widgets": {"name": [{"mk": {"BG": [0, 0.5, 1, 0]}, "content_regex": [r"0 0?\.50* 1(\.0+)? 0 k\b"]}]}}, ["forms.appearance.style"], [TBL])
    d = FormDoc()
    d.text("name", NAME_R, v="Styled", ap_text="Styled", mk="/BG [1 0 0]")
    add("appearance-style/transparent-background-removes-it", d, [step("appearance", field="name", background="transparent")], [{"count": 1}],
        {"widgets": {"name": [{"mk": {"BG": None}}]}}, ["forms.appearance.style"], [TBL + ": an absent or empty array means transparent"])
    add("appearance-style/border-colour", styled(), [step("appearance", field="name", border_color={"rgb": [0, 0, 1]})], [{"count": 1}],
        {"widgets": {"name": [{"mk": {"BC": [0, 0, 1]}, "content_regex": [r"0 0 1(\.0+)? RG\b"]}]}}, ["forms.appearance.style"], [TBL])
    d = FormDoc()
    d.text("name", NAME_R, v="Styled", ap_text="Styled", mk="/BC [0 0 0]")
    add("appearance-style/transparent-border-removes-it", d, [step("appearance", field="name", border_color="transparent")], [{"count": 1}],
        {"widgets": {"name": [{"mk": {"BC": None}}]}}, ["forms.appearance.style"], [TBL])
    DA = "ISO 32000-2 12.7.4.3 Table 228 (/DA: the default appearance string: font, size and colour operators)"
    add("appearance-style/text-colour-gray", styled(), [step("appearance", field="name", text_color={"gray": 0.1})], [{"count": 1}],
        {"widgets": {"name": [{"da_regex": [r"/Helv 12 Tf", r"0?\.10* g\b"], "content_regex": [r"0?\.10* g\b"], "text": "Styled"}]}}, ["forms.appearance.style"],
        [DA, DOC + " (the font and other operators of /DA are kept)"])
    add("appearance-style/text-colour-rgb", styled(), [step("appearance", field="name", text_color={"rgb": [1, 0, 0]})], [{"count": 1}],
        {"widgets": {"name": [{"da_regex": [r"1(\.0+)? 0 0 rg\b"], "content_regex": [r"1(\.0+)? 0 0 rg\b"]}]}}, ["forms.appearance.style"], [DA])
    add("appearance-style/text-colour-cmyk", styled(), [step("appearance", field="name", text_color={"cmyk": [0, 0, 0, 1]})], [{"count": 1}],
        {"widgets": {"name": [{"da_regex": [r"0 0 0 1(\.0+)? k\b"]}]}}, ["forms.appearance.style"], [DA])
    add("appearance-style/font-size", styled(), [step("appearance", field="name", font_size=18)], [{"count": 1}],
        {"widgets": {"name": [{"da_regex": [r"/Helv 18 Tf"], "content_regex": [r"\b18 Tf\b"], "text": "Styled"}]}}, ["forms.appearance.style"], [DA])
    add("appearance-style/font-size-zero-is-automatic", styled(), [step("appearance", field="name", font_size=0)], [{"count": 1}],
        {"widgets": {"name": [{"da_regex": [r"/Helv 0 Tf"], "text": "Styled", "bbox_fits": True}]}}, ["forms.appearance.style"], [DA + ": size 0 is automatic"])
    add("appearance-style/all-settings-at-once", styled(),
        [step("appearance", field="name", background={"rgb": [1, 1, 0.8]}, border_color={"gray": 0}, text_color={"gray": 0.2}, font_size=10)], [{"count": 1}],
        {"widgets": {"name": [{"mk": {"BG": [1, 1, 0.8], "BC": [0]}, "da_regex": [r"/Helv 10 Tf", r"0?\.20* g\b"], "text": "Styled"}]}},
        ["forms.appearance.style"], [TBL, DA])
    d = FormDoc()
    g = d.group("g")
    d.text("a", NAME_R, parent=g, v="A", ap_text="A")
    d.text("b", MAIL_R, parent=g, v="B", ap_text="B")
    d.sig("sg", [200, 20, 280, 60], parent=g)
    d.text("c", [20, 250, 180, 270], v="C", ap_text="C")
    add("appearance-style/parent-restyles-every-terminal-field", d, [step("appearance", field="g", font_size=20)], [{"count": 2}],
        {"widgets": {"g.a": [{"da_own": True, "da_regex": [r"/Helv 20 Tf"]}], "g.b": [{"da_own": True, "da_regex": [r"/Helv 20 Tf"]}],
                     "c": [{"da_own": False, "da_regex": [r"/Helv 12 Tf"]}]}},
        ["forms.appearance.style"], [DA + " is inheritable (12.7.4.3)", "docs/forms.md (each terminal field in scope gets its own /DA; signatures below a parent are skipped)"])
    add("appearance-style/signature-field-refused", d, [step("appearance", field="g.sg", font_size=20)], [OK_ERR("WrongType", "g.sg")], None,
        ["forms.appearance.style", "forms.fill.errors"], ["docs/forms.md (a signature field named directly is refused with WrongType)"])
    add("appearance-style/unknown-field", styled(), [step("appearance", field="nobody", font_size=20)], [OK_ERR("UnknownField", "nobody")], None,
        ["forms.appearance.style", "forms.fill.errors"], ["docs/forms.md"])
    add("appearance-style/font-size-out-of-range", styled(), [step("appearance", field="name", font_size=1001)],
        [{"error": {"type": "ArgumentOutOfRangeException"}}], {"widgets": {"name": [{"ap_unchanged": True}]}}, ["forms.appearance.style"],
        ["docs/forms.md (a size outside 0..1000 is an ArgumentOutOfRangeException)"])
    add("appearance-style/transparent-text-colour-refused", styled(), [step("appearance", field="name", text_color="transparent")],
        [{"error": {}}], None, ["forms.appearance.style"], ["docs/forms.md (text colour must not be transparent)"])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146], checked=True)
    add("appearance-style/checkbox-states-are-redrawn", d, [step("appearance", field="agree", background={"rgb": [0.9, 0.9, 1]}, border_color={"gray": 0})],
        [{"count": 1}], {"widgets": {"agree": [{"mk": {"BG": [0.9, 0.9, 1]}, "state_streams": ["Yes", "Off"], "ap_changed": True}]}},
        ["forms.appearance.style"], ["docs/forms.md (for check boxes every state in /AP /N is redrawn)"])
    add("appearance-style/incremental-save", styled(), [step("appearance", field="name", background={"gray": 0.9})], [{"count": 1}],
        {"prefix": True, "widgets": {"name": [{"mk": {"BG": [0.9]}}]}}, ["forms.appearance.style"], [TBL, "ISO 32000-2 7.5.6"], save={"mode": "incremental"})

    # -- flattening ----------------------------------------------------------------------------------------
    flat_text = {"contains": [[0, "ValueOne"], [0, "ValueTwo"], [0, "ValueThree"], [0, "Static page text 1"]]}
    add("flatten/basic", flat_form(), [step("flatten")], [{"result": {"drawn": 4, "removed": 4, "fields_removed": 4, "signed_kept": 0, "form_removed": True}}],
        {"acroform": "absent", "pages": [{"annot_count": 0, "xobjects": 4, "content": {"starts_with": "q", "contains": ["Do"], "q_balanced": True}}], "text": flat_text},
        ["forms.flatten"], [FLAT, FDOC])
    d = FormDoc(content=["1 0 0 1 50 50 cm BT /F1 12 Tf 0 0 Td (Leaky state) Tj ET"])
    d.text("t1", [20, 340, 180, 360], v="ValueOne", ap_text="ValueOne")
    add("flatten/wraps-original-content-in-q", d, [step("flatten")], None,
        {"pages": [{"annot_count": 0, "content": {"starts_with": "q", "q_balanced": True, "regex": [r"\Aq\s+1 0 0 1 50 50 cm", r"ET\s+Q\s+q\s"]}}],
         "text": {"contains": [[0, "ValueOne"], [0, "Leaky state"]]}}, ["forms.flatten"],
        [FLAT, FDOC + " (the original content is wrapped in q and Q so a leaked graphics state cannot move the art)"])
    for name, bbox, rect, matrix, cm in (("translate", [10, 10, 110, 30], [50, 50, 150, 70], None, [1, 0, 0, 1, 40, 40]),
                                         ("scale", [0, 0, 100, 20], [10, 100, 210, 120], None, [2, 0, 0, 1, 10, 100]),
                                         ("matrix", [0, 0, 20, 100], [30, 200, 130, 220], [0, 1, -1, 0, 0, 0], [1, 0, 0, 1, 130, 200])):
        d = FormDoc()
        ap = d.p.stream(f"/Type /XObject /Subtype /Form /BBox {nums(bbox)} " + (f"/Matrix {nums(matrix)} " if matrix else "") +
                        f"/Resources << /Font << /Helv {d.font} 0 R >> >>", "BT /Helv 12 Tf 10 10 Td (Placed) Tj ET")
        d.annot(f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (w) /V (Placed) /Rect {nums(rect)} /P {d.page_nums[0]} 0 R /F 4 /AP << /N {ap} 0 R >> >>")
        d.top.append(d.annots[0][-1])
        add(f"flatten/placement-{name}", d, [step("flatten")], None,
            {"pages": [{"annot_count": 0, "content": {"cm": [cm], "q_balanced": True}}]}, ["forms.flatten"], [FLAT + " (algorithm 8.1: the matrix A that maps the transformed box onto /Rect)"])
    d = FormDoc()
    d.text("name", [20, 340, 180, 360], v="TextValue", ap_text="TextValue")
    d.sig("signed", [20, 200, 180, 240], signed=True)
    d.sig("blank", [20, 150, 180, 190])
    add("flatten/signed-signature-kept", d, [step("flatten")], [{"result": {"signed_kept": 1, "form_removed": False}}],
        {"field_names": ["signed"], "pages": [{"annot_count": 1, "annot_subtypes": ["Widget"]}], "text": {"contains": [[0, "TextValue"]]},
         "fields": {"signed": {"has_key": {"V": True}}}}, ["forms.flatten"],
        ["ISO 32000-2 12.8 (a signed field's value is the signature, flattening it would delete the signature)", FDOC + " (signed signature fields stay)"])
    d = FormDoc()
    d.text("shown", [20, 340, 180, 360], v="VisibleText", ap_text="VisibleText")
    d.text("hidden", [20, 300, 180, 320], v="HiddenText", ap_text="HiddenText", flags=2)
    add("flatten/hidden-annotations-are-dropped", d, [step("flatten")], [{"result": {"drawn": 1, "removed": 2}}],
        {"pages": [{"annot_count": 0}], "acroform": "absent", "text": {"contains": [[0, "VisibleText"]], "absent": [[0, "HiddenText"]]}}, ["forms.flatten"],
        ["ISO 32000-2 12.5.3 Table 167 (Hidden: the annotation is not displayed or printed)", FDOC + " (hidden annotations are dropped)"])
    d = FormDoc()
    d.p.set(d.p.reserve(), "<< /Type /OCG /Name (Layer) >>")
    ocg = d.p.next - 1
    d.text("shown", [20, 340, 180, 360], v="VisibleText", ap_text="VisibleText")
    d.text("off", [20, 300, 180, 320], v="OffLayerText", ap_text="OffLayerText", extra=f"/OC {ocg} 0 R")
    d.catalog_extra = f"/OCProperties << /OCGs [{ocg} 0 R] /D << /OFF [{ocg} 0 R] >> >>"
    add("flatten/optional-content-off-is-not-drawn", d, [step("flatten")], [{"result": {"drawn": 1, "removed": 2}}],
        {"pages": [{"annot_count": 0}], "text": {"contains": [[0, "VisibleText"]], "absent": [[0, "OffLayerText"]]}}, ["forms.flatten"],
        ["ISO 32000-2 8.11.3.3 (an annotation in a group that is off is not shown)", FDOC + " (annotations hidden by optional content are not drawn but removed)"])

    # fields option
    def mixed(popup: bool = False) -> FormDoc:
        d = FormDoc()
        d.text("t1", [20, 340, 180, 360], v="ValueOne", ap_text="ValueOne")
        hl = d.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 100 12]", "1 1 0 rg 0 0 100 12 re f")
        pop = d.p.reserve() if popup else None
        link_pop = f" /Popup {pop} 0 R" if popup else ""
        h = d.annot(f"<< /Type /Annot /Subtype /Highlight /Rect [20 300 120 312] /QuadPoints [20 312 120 312 20 300 120 300] /C [1 1 0] /P {d.page_nums[0]} 0 R /F 4 /AP << /N {hl} 0 R >>{link_pop} >>")
        d.annot(f"<< /Type /Annot /Subtype /Link /Rect [20 260 120 280] /Border [0 0 0] /A << /S /URI /URI (https://example.com/) >> /P {d.page_nums[0]} 0 R >>")
        if popup:
            d.p.set(pop, f"<< /Type /Annot /Subtype /Popup /Rect [200 300 300 360] /Parent {h} 0 R /Open true /P {d.page_nums[0]} 0 R >>")
            d.annots[0].append(pop)
        return d
    add("flatten/fields-false-keeps-widgets", mixed(), [step("flatten", options={"fields": False})], [{"result": {"drawn": 0}}],
        {"field_names": ["t1"], "pages": [{"annot_subtypes": ["Widget", "Highlight", "Link"]}]}, ["forms.flatten.fields"],
        [FDOC + " (Fields = false leaves form fields alone)"])
    add("flatten/fields-true-by-default", mixed(), [step("flatten")], [{"result": {"drawn": 1}}],
        {"acroform": "absent", "pages": [{"annot_subtypes": ["Highlight", "Link"]}], "text": {"contains": [[0, "ValueOne"]]}}, ["forms.flatten.fields"],
        [FDOC + " (Fields defaults to true; markup and links stay without IncludeMarkup)"])
    add("flatten/include-markup", mixed(), [step("flatten", options={"include_markup": True})], [{"result": {"drawn": 2}}],
        {"acroform": "absent", "pages": [{"annot_subtypes": ["Link"], "content": {"q_balanced": True, "contains": ["Do"]}}], "text": {"contains": [[0, "ValueOne"]]}},
        ["forms.flatten.markup"], [FDOC + " (IncludeMarkup draws and removes annotations other than widgets, links and pop-ups)"])
    add("flatten/markup-only", mixed(), [step("flatten", options={"include_markup": True, "fields": False})], [{"result": {"drawn": 1}}],
        {"field_names": ["t1"], "pages": [{"annot_subtypes": ["Widget", "Link"]}]}, ["forms.flatten.markup", "forms.flatten.fields"],
        [FDOC])
    d = mixed(popup=True)
    add("flatten/popups-go-with-their-parent", d, [step("flatten", options={"include_markup": True})], None,
        {"pages": [{"annot_subtypes": ["Link"]}]}, ["forms.flatten.markup"], [FDOC + " (pop-ups go with their parent annotation)"])
    # field names
    d = FormDoc()
    g = d.group("applicant")
    d.text("name", NAME_R, parent=g, v="NameText", ap_text="NameText")
    d.text("email", MAIL_R, parent=g, v="MailText", ap_text="MailText")
    d.text("other", [20, 250, 180, 270], v="OtherText", ap_text="OtherText")
    add("flatten/field-names-a-parent-takes-its-children", d, [step("flatten", options={"field_names": ["applicant"]})], None,
        {"field_names": ["other"], "pages": [{"annot_count": 1}], "text": {"contains": [[0, "NameText"], [0, "MailText"]], "absent": []}}, ["forms.flatten.names"],
        [FDOC + " (FieldNames: each name with all fields under it)"])
    add("flatten/field-names-one-leaf", d, [step("flatten", options={"field_names": ["other"]})], None,
        {"field_names": ["applicant.name", "applicant.email"], "pages": [{"annot_count": 2}], "text": {"contains": [[0, "OtherText"]]}},
        ["forms.flatten.names"], [FDOC])
    add("flatten/field-names-unknown-is-refused", d, [step("flatten", options={"field_names": ["nobody"]})], [OK_ERR("UnknownField", "nobody")],
        {"field_names": ["applicant.name", "applicant.email", "other"], "pages": [{"annot_count": 3}]}, ["forms.flatten.names", "forms.fill.errors"],
        [FDOC + " (an unknown name throws PdfFormValueException; nothing is flattened)"])
    # visibility
    def vis() -> FormDoc:
        d = FormDoc()
        d.text("a", [20, 340, 180, 360], v="AAAprint", ap_text="AAAprint", flags=4)
        d.text("b", [20, 310, 180, 330], v="BBBplain", ap_text="BBBplain", flags=0)
        d.text("c", [20, 280, 180, 300], v="CCCnoview", ap_text="CCCnoview", flags=36)
        return d
    add("flatten/visibility-view", vis(), [step("flatten", options={"visibility": "view"})], [{"result": {"drawn": 2, "removed": 3}}],
        {"pages": [{"annot_count": 0}], "text": {"contains": [[0, "AAAprint"], [0, "BBBplain"]], "absent": [[0, "CCCnoview"]]}}, ["forms.flatten.visibility"],
        ["ISO 32000-2 12.5.3 Table 167 (NoView, Print flags)", FDOC + " (View: not Hidden and not NoView)"])
    add("flatten/visibility-default-is-view", vis(), [step("flatten")], [{"result": {"drawn": 2}}],
        {"text": {"contains": [[0, "AAAprint"], [0, "BBBplain"]], "absent": [[0, "CCCnoview"]]}}, ["forms.flatten.visibility"], [FDOC])
    add("flatten/visibility-print", vis(), [step("flatten", options={"visibility": "print"})], [{"result": {"drawn": 2, "removed": 3}}],
        {"pages": [{"annot_count": 0}], "text": {"contains": [[0, "AAAprint"], [0, "CCCnoview"]], "absent": [[0, "BBBplain"]]}}, ["forms.flatten.visibility"],
        ["ISO 32000-2 12.5.3 Table 167 (Print)", FDOC + " (Print: the Print flag set and not Hidden)"])
    add("flatten/visibility-none-is-refused", vis(), [step("flatten", options={"visibility": "none"})], [{"error": {}}],
        {"pages": [{"annot_count": 3}]}, ["forms.flatten.visibility"], [FDOC + " (PdfAnnotationMode.None is not allowed)"])
    # appearances
    d = FormDoc()
    d.text("bare", [20, 340, 180, 360], v="GeneratedValue")
    add("flatten/generate-appearances-draws-missing-ones", d, [step("flatten")], [{"result": {"drawn": 1}}],
        {"pages": [{"annot_count": 0}], "text": {"contains": [[0, "GeneratedValue"]]}}, ["forms.flatten.appearances"],
        [FDOC + " (a missing appearance is generated in memory and drawn)"])
    add("flatten/generate-appearances-off-draws-nothing", d, [step("flatten", options={"generate_appearances": False})], [{"result": {"drawn": 0}}],
        {"pages": [{"annot_count": 0}], "text": {"absent": [[0, "GeneratedValue"]]}}, ["forms.flatten.appearances"],
        [FDOC + " (GenerateAppearances = false: the widget without an appearance is removed and nothing is drawn)"])
    add("flatten/nothing-to-flatten", FormDoc(), [step("flatten")], [{"result": {"drawn": 0, "removed": 0, "form_removed": True}}],
        {"acroform": "absent"}, ["forms.flatten"], [FDOC])
    add("flatten/incremental-save", flat_form(), [step("flatten")], None,
        {"prefix": True, "acroform": "absent", "text": flat_text}, ["forms.flatten"], [FLAT, "ISO 32000-2 7.5.6"], save={"mode": "incremental"})
    add("flatten/deterministic", flat_form(), [step("flatten")], None, {"deterministic": True}, ["forms.flatten"],
        ["docs/forms.md (the same input and calls give the same bytes)"], save={"mode": "full", "document_id": "00112233445566778899aabbccddeeff"})

    # -- scripts -------------------------------------------------------------------------------------------
    d = FormDoc(acro_extra="/CO []")
    d.text("name", NAME_R, extra="/AA << /K << /S /JavaScript /JS (event.value = 'KEYSTROKE';) >> /F << /S /JavaScript /JS (event.value = event.value.toUpperCase();) >> /V << /S /JavaScript /JS (event.rc = false;) >> >>")
    d.text("total", MAIL_R, extra="/AA << /C << /S /JavaScript /JS (event.value = 'CALCULATED';) >> >>")
    d.catalog_extra = "/OpenAction << /S /JavaScript /JS (app.alert('opened');) >> /Names << /JavaScript << /Names [(init) << /S /JavaScript /JS (this.getField('name').value = 'BOOT';) >>] >> >>"
    add("scripts/never-run", d, [step("set_value", field="name", value="abc")], None,
        {"fields": {"name": {"value": "abc", "aa_kept": True}, "total": {"value": None, "aa_kept": True}},
         "objects": [{"path": "Root/OpenAction/S", "equals": "/JavaScript"}]}, ["forms.scripts"],
        ["ISO 32000-2 12.6.4.17 and 12.7.5.3 (format, keystroke, validate and calculate actions are data to a library that does not run JavaScript)",
         DOC + " (field scripts never run; values are stored exactly as given)"])
    add("scripts/never-run-on-reset", d, [step("set_value", field="name", value="abc"), step("reset")], None,
        {"fields": {"name": {"value": None}, "total": {"value": None}}}, ["forms.scripts"], [DOC])
    return C
