"""Cases of suite `forms`, part one: filling every field type (docs/suite-forms.md)."""

from __future__ import annotations

from .edit_common import make_case, step
from .forms_common import (COMB, COMBO, EDIT, MULTILINE, MULTISEL, NO_TOGGLE, PASSWORD, RADIO, RICH, RO, FormDoc)

S12 = "ISO 32000-2 12.7.4.3 (text fields)"
S124 = "ISO 32000-2 12.7.4.4 (choice fields)"
S122 = "ISO 32000-2 12.7.4.2 (button fields)"
DOC = "docs/forms.md (filling)"
NAME_R = [20, 340, 180, 360]
MAIL_R = [20, 310, 180, 330]

OK_ERR = lambda reason, field: {"error": {"type": "PdfFormValueException", "reason": reason, "field": field}}  # noqa: E731


def std() -> FormDoc:
    """A form with a field of every kind: applicant.name, applicant.email (MaxLen 10), notes, pwd, zip, agree, size, country, langs."""
    d = FormDoc()
    g = d.group("applicant")
    d.text("name", NAME_R, parent=g)
    d.text("email", MAIL_R, parent=g, maxlen=10)
    d.text("notes", [20, 220, 180, 290], ff=MULTILINE)
    d.text("pwd", [20, 190, 180, 210], ff=PASSWORD)
    d.text("zip", [20, 160, 120, 180], ff=COMB, maxlen=5)
    d.check("agree", [20, 130, 36, 146])
    d.radio("size", [[20, 100, 36, 116], [50, 100, 66, 116], [80, 100, 96, 116]], ["S", "M", "L"])
    d.choice("country", [20, 70, 180, 90], ["Norway", "Sweden", ("DK", "Denmark")])
    d.choice("langs", [200, 60, 280, 140], ["art", "music", "sport"], combo=False, multi=True)
    return d


def cases() -> list:
    C = []

    def add(cid, d, steps, steps_expect, out, rows, refs, **kw):
        C.append(make_case("forms", "form_edit", cid, d.finish() if isinstance(d, FormDoc) else d, steps, steps_expect, out, rows, refs, **kw))

    # -- text --------------------------------------------------------------------------------------------
    for via in ("form", "field"):
        d = std()
        add(f"fill/text/basic-via-{via}", d, [step("set_value", field="applicant.name", value="Ada Lovelace", via=via)], None,
            {"fields": {"applicant.name": {"value": "Ada Lovelace"}, "applicant.email": {"value": None}},
             "field_names": ["applicant.name", "applicant.email", "notes", "pwd", "zip", "agree", "size", "country", "langs"],
             "widgets": {"applicant.name": [{"ap": "stream", "text": "Ada Lovelace", "bbox_fits": True}]},
             "acroform": {"need_appearances": False}},
            ["forms.fill.text"], [S12, DOC])
    d = std()
    add("fill/text/pdfdoc-encoding", d, [step("set_value", field="applicant.name", value="Café")], None,
        {"fields": {"applicant.name": {"value": "Café", "raw_v_hex": "436166e9"}}}, ["forms.fill.text"],
        ["ISO 32000-2 7.9.2.2 (text strings: PDFDocEncoding when every character has a code)", S12])
    add("fill/text/utf16-encoding", std(), [step("set_value", field="applicant.name", value="Zoë ☃")], None,
        {"fields": {"applicant.name": {"value": "Zoë ☃", "raw_v_hex": "feff" + "Zoë ☃".encode("utf-16-be").hex()}}}, ["forms.fill.text"],
        ["ISO 32000-2 7.9.2.2 (text strings: UTF-16BE with a byte-order mark otherwise)", S12])
    d = FormDoc()
    d.text("old", NAME_R, v="old value", ap_text="old value")
    add("fill/text/null-removes-value", d, [step("set_value", field="old", value=None)], None,
        {"fields": {"old": {"value": None}}, "widgets": {"old": [{"text_empty": True}]}}, ["forms.fill.text"], [S12, DOC + " (a value of null removes /V)"])
    d = FormDoc()
    d.text("memo", [20, 200, 180, 300], ff=RICH, v="plain", extra="/RV (<body><p>rich</p></body>)")
    add("fill/text/rich-text-drops-stale-rv", d, [step("set_value", field="memo", value="new plain text")], None,
        {"fields": {"memo": {"value": "new plain text", "rv": "absent"}}}, ["forms.fill.text"],
        ["ISO 32000-2 12.7.4.3 Table 229 (/RV is the rich text form of /V; a stale one must not survive a new /V)", DOC])
    d = FormDoc()
    d.text("notes", [20, 200, 100, 300], ff=MULTILINE)
    words = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
    add("fill/text/multiline-wraps", d, [step("set_value", field="notes", value=words)], None,
        {"fields": {"notes": {"value": words}}, "widgets": {"notes": [{"ap": "stream", "text": words, "bbox_fits": True, "min_text_ops": 2}]}},
        ["forms.fill.text"], ["ISO 32000-2 12.7.4.3 Table 228 (Multiline: text wraps within the field)", DOC])
    d = FormDoc()
    d.text("pwd", [20, 200, 180, 220], ff=PASSWORD)
    add("fill/text/password-not-shown", d, [step("set_value", field="pwd", value="s3cretvalue")], None,
        {"fields": {"pwd": {"value": "s3cretvalue"}}, "widgets": {"pwd": [{"ap": "stream", "bbox_fits": True, "content_absent": ["s3cretvalue"]}]}},
        ["forms.fill.text"], ["ISO 32000-2 12.7.4.3 Table 228 (Password: the value is not echoed in the field's appearance)", DOC])
    d = FormDoc()
    d.text("zip", [20, 200, 120, 220], ff=COMB, maxlen=5)
    add("fill/text/comb-cells", d, [step("set_value", field="zip", value="90210")], None,
        {"fields": {"zip": {"value": "90210"}}, "widgets": {"zip": [{"ap": "stream", "text": "90210", "bbox_fits": True}]}},
        ["forms.fill.text"], ["ISO 32000-2 12.7.4.3 Table 228 (Comb: one character per equal cell, up to /MaxLen)", DOC])
    d = FormDoc()
    d.text("centered", [20, 200, 180, 220], extra="/Q 1")
    add("fill/text/quadding-keeps-q", d, [step("set_value", field="centered", value="mid")], None,
        {"fields": {"centered": {"value": "mid"}}, "widgets": {"centered": [{"ap": "stream", "text": "mid", "bbox_fits": True}]},
         "objects": [{"path": "Root/AcroForm/Fields/0/Q", "equals": 1}]}, ["forms.fill.text"], ["ISO 32000-2 12.7.4.3 Table 229 (/Q quadding is kept)", DOC])

    # -- max length --------------------------------------------------------------------------------------
    d = FormDoc()
    d.text("code", NAME_R, maxlen=4)
    add("fill/maxlength/exactly-maxlen", d, [step("set_value", field="code", value="abcd"), step("properties", field="code")],
        [None, {"max_length": 4}], {"fields": {"code": {"value": "abcd"}}}, ["forms.fill.maxlength"], [S12 + " /MaxLen", DOC])
    add("fill/maxlength/one-over-is-refused", d, [step("set_value", field="code", value="abcde")], [OK_ERR("TooLong", "code")],
        {"fields": {"code": {"value": None}}}, ["forms.fill.maxlength", "forms.fill.errors"], [S12 + " /MaxLen", DOC + " (TooLong; nothing changes)"])
    add("fill/maxlength/counts-code-points", d, [step("set_value", field="code", value="a😀b\U0001F600")], None,
        {"fields": {"code": {"value": "a😀b\U0001F600"}}}, ["forms.fill.maxlength"], [S12 + " /MaxLen counts characters, not UTF-16 units", DOC + " (/MaxLen counts code points)"])
    add("fill/maxlength/astral-over-limit", d, [step("set_value", field="code", value="a😀b😀c")], [OK_ERR("TooLong", "code")], None,
        ["forms.fill.maxlength"], [S12 + " /MaxLen", DOC])
    add("fill/maxlength/truncate", d, [step("set_value", field="code", value="abcdefgh", options={"truncate": True})], None,
        {"fields": {"code": {"value": "abcd"}}}, ["forms.fill.maxlength"], [DOC + " (TruncateToMaxLength cuts to the first /MaxLen code points)"])
    add("fill/maxlength/truncate-never-splits-a-pair", d, [step("set_value", field="code", value="a😀b😀c", options={"truncate": True})], None,
        {"fields": {"code": {"value": "a😀b😀"}}}, ["forms.fill.maxlength"], [DOC + " (code points are counted, so a surrogate pair is never cut)"])
    d = FormDoc()
    parent = d.group("outer", extra="/MaxLen 3")
    d.text("inner", NAME_R, parent=parent)
    add("fill/maxlength/inherited", d, [step("set_value", field="outer.inner", value="abcd")], [OK_ERR("TooLong", "outer.inner")], None,
        ["forms.fill.maxlength"], ["ISO 32000-2 12.7.4.1 (/MaxLen is inheritable)", DOC])

    # -- read-only ---------------------------------------------------------------------------------------
    d = FormDoc()
    d.text("locked", NAME_R, ff=RO, v="fixed")
    add("fill/readonly/refused-then-overridden", d,
        [step("set_value", field="locked", value="changed"), step("set_value", field="locked", value="changed", options={"override_read_only": True})],
        [OK_ERR("ReadOnly", "locked"), None], {"fields": {"locked": {"value": "changed"}}, "widgets": {"locked": [{"ap": "stream", "text": "changed"}]}},
        ["forms.fill.readonly", "forms.fill.errors"], ["ISO 32000-2 12.7.4.1 Table 226 (ReadOnly)", DOC])
    add("fill/readonly/refusal-changes-nothing", d, [step("set_value", field="locked", value="changed")], [OK_ERR("ReadOnly", "locked")],
        {"fields": {"locked": {"value": "fixed"}}}, ["forms.fill.readonly"], ["ISO 32000-2 12.7.4.1 Table 226 (ReadOnly)", DOC])
    d = FormDoc()
    d.check("locked", [20, 300, 36, 316], ff=RO)
    add("fill/readonly/checkbox", d, [step("set_checked", field="locked", checked=True)], [OK_ERR("ReadOnly", "locked")],
        {"fields": {"locked": {"value": {"name": "Off"}}}}, ["forms.fill.readonly"], ["ISO 32000-2 12.7.4.1 Table 226 (ReadOnly)", DOC])

    # -- check boxes -------------------------------------------------------------------------------------
    for via in ("form", "field"):
        d = std()
        add(f"fill/checkbox/check-via-{via}", d, [step("set_checked", field="agree", checked=True, via=via)], None,
            {"fields": {"agree": {"value": {"name": "Yes"}, "as": ["Yes"]}}, "widgets": {"agree": [{"state_streams": ["Yes", "Off"]}]}},
            ["forms.fill.checkbox"], [S122, DOC])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146], checked=True)
    add("fill/checkbox/uncheck", d, [step("set_checked", field="agree", checked=False)], None,
        {"fields": {"agree": {"value": {"name": "Off"}, "as": ["Off"]}}}, ["forms.fill.checkbox"], [S122, DOC])
    add("fill/checkbox/by-state-name", std(), [step("set_value", field="agree", value="Yes")], None,
        {"fields": {"agree": {"value": {"name": "Yes"}, "as": ["Yes"]}}}, ["forms.fill.checkbox"], [S122, DOC + " (the value is an on-state name)"])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146], checked=True)
    add("fill/checkbox/off-by-name-and-null", d, [step("set_value", field="agree", value="Off")], None,
        {"fields": {"agree": {"value": {"name": "Off"}, "as": ["Off"]}}}, ["forms.fill.checkbox"], [S122, DOC + " (Off or null turn the box off)"])
    add("fill/checkbox/off-by-null", d, [step("set_value", field="agree", value=None)], None,
        {"fields": {"agree": {"as": ["Off"]}}}, ["forms.fill.checkbox"], [S122, DOC])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146], on="On")
    add("fill/checkbox/custom-on-state", d, [step("set_checked", field="agree", checked=True)], None,
        {"fields": {"agree": {"value": {"name": "On"}, "as": ["On"]}}}, ["forms.fill.checkbox"],
        ["ISO 32000-2 12.7.4.2.3 (the on state is whatever name the appearance dictionary has besides Off)", DOC + " (SetChecked uses the first widget's on-state)"])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146], ap=False)
    add("fill/checkbox/without-appearance-uses-yes", d, [step("set_checked", field="agree", checked=True)], None,
        {"fields": {"agree": {"value": {"name": "Yes"}, "as": ["Yes"]}}, "widgets": {"agree": [{"state_streams": ["Yes"]}]}},
        ["forms.fill.checkbox", "forms.fill.appearances"], [S122, DOC + " (Yes when no appearance names an on-state; the missing on appearance is stored)"])
    add("fill/checkbox/not-in-options", std(), [step("set_value", field="agree", value="Maybe")], [OK_ERR("NotInOptions", "agree")],
        {"fields": {"agree": {"value": {"name": "Off"}}}}, ["forms.fill.checkbox", "forms.fill.errors"], [S122, DOC])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146])
    add("fill/checkbox/stored-art-is-kept", d, [step("set_checked", field="agree", checked=True)], None,
        {"fields": {"agree": {"as": ["Yes"]}}, "widgets": {"agree": [{"ap_unchanged": True}]}}, ["forms.fill.checkbox", "forms.fill.appearances"],
        [DOC + " (stored art for the state is kept)"])

    # -- radio buttons -----------------------------------------------------------------------------------
    for via in ("form", "field"):
        add(f"fill/radio/select-via-{via}", std(), [step("set_value", field="size", value="M", via=via)], None,
            {"fields": {"size": {"value": {"name": "M"}, "as": ["Off", "M", "Off"]}}}, ["forms.fill.radio"], [S122 + " (radio buttons)", DOC])
    d = FormDoc()
    d.radio("size", [[20, 100, 36, 116], [50, 100, 66, 116], [80, 100, 96, 116]], ["S", "M", "L"], selected="S")
    add("fill/radio/move-selection", d, [step("set_value", field="size", value="L")], None,
        {"fields": {"size": {"value": {"name": "L"}, "as": ["Off", "Off", "L"]}}}, ["forms.fill.radio"], [S122, DOC])
    add("fill/radio/deselect-all", d, [step("set_checked", field="size", checked=False)], None,
        {"fields": {"size": {"value": {"name": "Off"}, "as": ["Off", "Off", "Off"]}}}, ["forms.fill.radio"], [S122, DOC + " (Off or SetChecked(false) turns every widget off)"])
    add("fill/radio/not-in-options", d, [step("set_value", field="size", value="XL")], [OK_ERR("NotInOptions", "size")],
        {"fields": {"size": {"value": {"name": "S"}, "as": ["S", "Off", "Off"]}}}, ["forms.fill.radio", "forms.fill.errors"], [S122, DOC])
    d = FormDoc()
    d.radio("size", [[20, 100, 36, 116], [50, 100, 66, 116], [80, 100, 96, 116]], ["0", "1", "2"], opt=["Small", "Medium", "Large"])
    add("fill/radio/opt-by-option-text", d, [step("set_value", field="size", value="Medium")], None,
        {"fields": {"size": {"value": {"name": "1"}, "as": ["Off", "1", "Off"]}}}, ["forms.fill.radio"],
        ["ISO 32000-2 12.7.4.2.4 (with /Opt the appearance states are the indices into it)", DOC + " (the option text is accepted as the value)"])
    add("fill/radio/opt-by-state-name", d, [step("set_value", field="size", value="2")], None,
        {"fields": {"size": {"value": {"name": "2"}, "as": ["Off", "Off", "2"]}}}, ["forms.fill.radio"], ["ISO 32000-2 12.7.4.2.4", DOC])
    d = FormDoc()
    d.radio("pick", [[20, 100, 36, 116], [50, 100, 66, 116], [80, 100, 96, 116], [110, 100, 126, 116]], ["A", "B", "A", "B"])
    add("fill/radio/same-state-first-only", d, [step("set_value", field="pick", value="A")], None,
        {"fields": {"pick": {"value": {"name": "A"}, "as": ["A", "Off", "Off", "Off"]}}}, ["forms.fill.radio"],
        ["ISO 32000-2 12.7.4.2.4 (without RadiosInUnison only one button of the group is on)", DOC + " (only the first widget with the state turns on)"])
    d = FormDoc()
    d.radio("pick", [[20, 100, 36, 116], [50, 100, 66, 116], [80, 100, 96, 116], [110, 100, 126, 116]], ["A", "B", "A", "B"], unison=True)
    add("fill/radio/radios-in-unison", d, [step("set_value", field="pick", value="A")], None,
        {"fields": {"pick": {"value": {"name": "A"}, "as": ["A", "Off", "A", "Off"]}}}, ["forms.fill.radio"],
        ["ISO 32000-2 12.7.4.2.4 Table 226 (RadiosInUnison: buttons with the same state turn on together)", DOC])
    d = FormDoc()
    d.radio("size", [[20, 100, 36, 116], [50, 100, 66, 116], [80, 100, 96, 116]], ["S", "M", "L"], ff=RADIO | NO_TOGGLE, selected="S")
    add("fill/radio/no-toggle-to-off-select", d, [step("set_value", field="size", value="M")], None,
        {"fields": {"size": {"value": {"name": "M"}, "as": ["Off", "M", "Off"]}}}, ["forms.fill.radio"],
        ["ISO 32000-2 12.7.4.2.4 Table 226 (NoToggleToOff: exactly one button is on)", DOC])

    # -- choice fields -----------------------------------------------------------------------------------
    d = FormDoc()
    d.choice("country", [20, 70, 180, 90], ["Norway", "Sweden", ("DK", "Denmark")])
    add("fill/choice/combo-export-value", d, [step("set_value", field="country", value="DK")], None,
        {"fields": {"country": {"value": "DK"}}, "widgets": {"country": [{"ap": "stream", "text": "Denmark", "bbox_fits": True}]}}, ["forms.fill.choice"],
        [S124 + " (/V holds the export value, the appearance shows the display text)", DOC])
    add("fill/choice/combo-display-text-resolves", d, [step("set_value", field="country", value="Denmark")], None,
        {"fields": {"country": {"value": "DK"}}}, ["forms.fill.choice"], [S124, DOC + " (a display text is resolved to the export value)"])
    add("fill/choice/combo-plain-option", d, [step("set_value", field="country", value="Sweden")], None,
        {"fields": {"country": {"value": "Sweden"}}, "widgets": {"country": [{"text": "Sweden"}]}}, ["forms.fill.choice"], [S124, DOC])
    add("fill/choice/combo-not-in-options", d, [step("set_value", field="country", value="Finland")], [OK_ERR("NotInOptions", "country")],
        {"fields": {"country": {"value": None}}}, ["forms.fill.choice", "forms.fill.errors"], [S124, DOC])
    d = FormDoc()
    d.choice("country", [20, 70, 180, 90], ["Norway", "Sweden"], ff=EDIT)
    add("fill/choice/editable-combo-accepts-any-text", d, [step("set_value", field="country", value="Finland")], None,
        {"fields": {"country": {"value": "Finland"}}, "widgets": {"country": [{"text": "Finland"}]}}, ["forms.fill.choice"],
        ["ISO 32000-2 12.7.4.4 Table 230 (Edit: the user may type a value that is not in the list)", DOC])
    d = FormDoc()
    d.choice("lang", [20, 40, 120, 120], ["en", ("fr", "Français"), "de"], combo=False)
    add("fill/choice/list-box-single", d, [step("set_value", field="lang", value="fr")], None,
        {"fields": {"lang": {"value": "fr"}}, "widgets": {"lang": [{"ap": "stream", "bbox_fits": True, "text_contains": ["Français"]}]}}, ["forms.fill.choice"],
        [S124 + " (a list box's appearance shows its options)", DOC])
    add("fill/choice/list-box-not-in-options", d, [step("set_value", field="lang", value="es")], [OK_ERR("NotInOptions", "lang")], None,
        ["forms.fill.choice", "forms.fill.errors"], [S124, DOC])
    add("fill/choice/clear-with-null", d, [step("set_value", field="lang", value="fr"), step("set_value", field="lang", value=None)], None,
        {"fields": {"lang": {"value": None}}}, ["forms.fill.choice"], [S124, DOC])
    add("fill/choice/via-field", d, [step("set_value", field="lang", value="de", via="field")], None,
        {"fields": {"lang": {"value": "de"}}}, ["forms.fill.choice"], [S124, DOC])

    # -- multi-select ------------------------------------------------------------------------------------
    d = FormDoc()
    d.choice("interests", [20, 40, 120, 120], ["art", "music", ("sp", "sport"), "travel"], combo=False, multi=True)
    add("fill/multi/selects-in-option-order", d, [step("set_values", field="interests", values=["sport", "art"])], None,
        {"fields": {"interests": {"value": ["art", "sp"], "i": [0, 2]}}}, ["forms.fill.multi"],
        [S124 + " (/V is an array of the selected export values, /I their option indices in ascending order)", DOC])
    add("fill/multi/drops-duplicates", d, [step("set_values", field="interests", values=["music", "art", "music"])], None,
        {"fields": {"interests": {"value": ["art", "music"], "i": [0, 1]}}}, ["forms.fill.multi"], [S124, DOC + " (duplicates dropped)"])
    add("fill/multi/empty-clears", d, [step("set_values", field="interests", values=["art"]), step("set_values", field="interests", values=[])], None,
        {"fields": {"interests": {"value": None}}}, ["forms.fill.multi"], [S124, DOC + " (zero values clear)"])
    add("fill/multi/not-in-options", d, [step("set_values", field="interests", values=["art", "boating"])], [OK_ERR("NotInOptions", "interests")],
        {"fields": {"interests": {"value": None}}}, ["forms.fill.multi", "forms.fill.errors"], [S124, DOC])
    add("fill/multi/via-field", d, [step("set_values", field="interests", values=["travel"], via="field")], None,
        {"fields": {"interests": {"i": [3]}}}, ["forms.fill.multi"], [S124, DOC])
    d = FormDoc()
    d.choice("lang", [20, 40, 120, 120], ["en", "fr", "de"], combo=False)
    add("fill/multi/single-select-list-refuses-several", d, [step("set_values", field="lang", values=["en", "fr"])], [OK_ERR("NotMultiSelect", "lang")],
        {"fields": {"lang": {"value": None}}}, ["forms.fill.multi", "forms.fill.errors"], [S124 + " (only a list box with MultiSelect holds several values)", DOC])
    d = FormDoc()
    d.choice("country", [20, 70, 180, 90], ["Norway", "Sweden"])
    add("fill/multi/combo-refuses-several", d, [step("set_values", field="country", values=["Norway", "Sweden"])], [OK_ERR("NotMultiSelect", "country")],
        None, ["forms.fill.multi", "forms.fill.errors"], [S124, DOC])
    add("fill/multi/combo-takes-one", d, [step("set_values", field="country", values=["Sweden"])], None,
        {"fields": {"country": {"value": "Sweden"}}}, ["forms.fill.multi"], [S124, DOC + " (one value for any choice field)"])

    # -- errors ------------------------------------------------------------------------------------------
    add("fill/errors/unknown-field", std(), [step("set_value", field="nobody", value="x")], [OK_ERR("UnknownField", "nobody")], None,
        ["forms.fill.errors"], [DOC + " (UnknownField)"])
    add("fill/errors/wrong-type-check-for-text", std(), [step("set_checked", field="applicant.name", checked=True)], [OK_ERR("WrongType", "applicant.name")],
        {"fields": {"applicant.name": {"value": None}}}, ["forms.fill.errors"], [DOC + " (WrongType: a check for a text field)"])
    add("fill/errors/checkbox-text-is-not-an-on-state", std(), [step("set_value", field="agree", value="text")], [OK_ERR("NotInOptions", "agree")], None,
        ["forms.fill.errors"], [DOC + " (a text that is no on-state of the check box)"])
    d = FormDoc()
    d.push("go", [20, 20, 70, 40])
    add("fill/errors/wrong-type-push-button", d, [step("set_value", field="go", value="x")], [OK_ERR("WrongType", "go")], None,
        ["forms.fill.errors"], [DOC + " (WrongType: a value for a push button)"])
    d = FormDoc()
    d.sig("signature", [20, 20, 120, 60])
    add("fill/errors/wrong-type-signature", d, [step("set_value", field="signature", value="x")], [OK_ERR("WrongType", "signature")], None,
        ["forms.fill.errors"], [DOC + " (WrongType: a value for a signature)"])
    add("fill/errors/not-terminal", std(), [step("set_value", field="applicant", value="x")], [OK_ERR("NotTerminal", "applicant")], None,
        ["forms.fill.errors"], [DOC + " (NotTerminal: fill the leaves)"])
    add("fill/errors/not-editable", std(), [step("set_value", field="applicant.name", value="x")], [{"error": {"type": "InvalidOperationException"}}], None,
        ["forms.fill.errors"], [DOC + " (a document that is not editable throws InvalidOperationException)"], open_={"allow_editing": False})
    add("fill/errors/nothing-changes-after-a-refusal", std(),
        [step("set_value", field="applicant.email", value="far too long for the field"), step("set_value", field="applicant.name", value="Kept")],
        [OK_ERR("TooLong", "applicant.email"), None], {"fields": {"applicant.email": {"value": None}, "applicant.name": {"value": "Kept"}}},
        ["forms.fill.errors"], [DOC + " (a refused call changes nothing; later calls work)"])
    d = FormDoc()
    d.text("a", NAME_R)
    add("fill/errors/exception-is-an-argument-exception", d, [step("set_value", field="a.b", value="x")],
        [{"error": {"type": "PdfFormValueException", "reason": "UnknownField"}}], None, ["forms.fill.errors"],
        [DOC + " (PdfFormValueException is an ArgumentException: the reason and the field name travel with it)"])

    # -- appearances and /NeedAppearances -----------------------------------------------------------------
    d = FormDoc()
    d.text("a", NAME_R, v="before", ap_text="before")
    add("fill/appearances/off-changes-only-value", d,
        [step("set_value", field="a", value="after", options={"generate_appearances": False})], None,
        {"fields": {"a": {"value": "after"}}, "widgets": {"a": [{"ap_unchanged": True, "text": "before"}]}}, ["forms.fill.appearances"],
        [DOC + " (GenerateAppearances = false changes only /V and /AS)"])
    d = FormDoc()
    d.check("agree", [20, 130, 36, 146])
    add("fill/appearances/off-changes-as-for-buttons", d,
        [step("set_checked", field="agree", checked=True, options={"generate_appearances": False})], None,
        {"fields": {"agree": {"value": {"name": "Yes"}, "as": ["Yes"]}}, "widgets": {"agree": [{"ap_unchanged": True}]}}, ["forms.fill.appearances"],
        [DOC + " (only /V and /AS change)"])
    d = FormDoc()
    d.text("a", NAME_R, v="before", ap_text="before")
    add("fill/appearances/on-replaces-stored-appearance", d, [step("set_value", field="a", value="after")], None,
        {"widgets": {"a": [{"ap": "stream", "text": "after", "bbox_fits": True, "ap_changed": True}]}}, ["forms.fill.appearances"],
        [DOC + " (text fields: the stored appearance is replaced)"])
    d = FormDoc(need=True)
    d.text("a", NAME_R)
    d.text("b", MAIL_R)
    add("fill/appearances/need-appearances-stays-while-a-widget-has-none", d, [step("set_value", field="a", value="one")], None,
        {"acroform": {"need_appearances": True}, "widgets": {"a": [{"ap": "stream", "text": "one"}], "b": [{"ap": "none"}]}}, ["forms.fill.appearances"],
        ["ISO 32000-2 12.7.3 Table 224 (NeedAppearances)", DOC + " (cleared only when every widget has a normal appearance)"])
    add("fill/appearances/need-appearances-cleared-when-all-have-one", d,
        [step("set_value", field="a", value="one"), step("set_value", field="b", value="two")], None,
        {"acroform": {"need_appearances": False}, "widgets": {"a": [{"ap": "stream", "text": "one"}], "b": [{"ap": "stream", "text": "two"}]}},
        ["forms.fill.appearances"], ["ISO 32000-2 12.7.3 Table 224 (NeedAppearances)", DOC])
    add("fill/appearances/need-appearances-kept-when-generation-is-off", d,
        [step("set_value", field="a", value="one", options={"generate_appearances": False}), step("set_value", field="b", value="two", options={"generate_appearances": False})], None,
        {"acroform": {"need_appearances": True}, "widgets": {"a": [{"ap": "none"}], "b": [{"ap": "none"}]}}, ["forms.fill.appearances"],
        [DOC + " (with GenerateAppearances = false /NeedAppearances is left as it is)"])
    d = FormDoc(need=True)
    d.text("a", NAME_R, v="filled elsewhere", ap_text="stale")
    d.text("b", MAIL_R, ap_text="old")
    add("fill/appearances/need-appearances-rebuilds-others-when-clearing", d,
        [step("set_value", field="b", value="two")], None,
        {"acroform": {"need_appearances": False}, "widgets": {"a": [{"ap": "stream", "text": "filled elsewhere", "bbox_fits": True}], "b": [{"ap": "stream", "text": "two"}]}},
        ["forms.fill.appearances"], [DOC + " (when the flag is cleared, text fields not filled by the caller are rebuilt first)"])
    return C
