import base64
import unittest

import support  # noqa: F401
from onepdf_kit import cases as cases_mod
from onepdf_kit import editread
from onepdf_kit.ops import editjudge, editsections


def load(suite):
    return cases_mod.load_suite(suite)


class PartialTests(unittest.TestCase):
    def test_listed_keys_only_and_null_means_absent(self):
        self.assertIsNone(editjudge.partial({"a": 1, "b": None}, {"a": 1, "c": 2}, "$"))
        self.assertIn("$.a", editjudge.partial({"a": 1}, {"a": 2}, "$"))
        self.assertIn("expected nothing", editjudge.partial({"b": None}, {"b": 3}, "$"))

    def test_min_in_and_nonempty(self):
        self.assertIsNone(editjudge.partial({"n": {"min": 2}}, {"n": 5}, "$"))
        self.assertIn("at least", editjudge.partial({"n": {"min": 2}}, {"n": 1}, "$"))
        self.assertIsNone(editjudge.partial({"k": {"in": [None, ""]}}, {"k": ""}, "$"))
        self.assertIsNone(editjudge.partial({"k": {"in": [None, ""]}}, {}, "$"))
        self.assertIn("one of", editjudge.partial({"k": {"in": [None, ""]}}, {"k": "x"}, "$"))
        self.assertIn("something", editjudge.partial({"w": {"nonempty": True}}, {"w": []}, "$"))

    def test_booleans_are_not_numbers(self):
        self.assertIn("expected", editjudge.partial({"f": 1}, {"f": True}, "$"))


class ReaderTests(unittest.TestCase):
    def test_pdf_dates(self):
        d = editsections.pdf_date
        self.assertEqual(d("D:20261104093000Z"), "2026-11-04T09:30:00Z")
        self.assertEqual(d("D:20261104093000Z00'00'"), "2026-11-04T09:30:00Z")
        self.assertEqual(d("D:20261104093000+02'00'"), "2026-11-04T07:30:00Z")
        self.assertEqual(d("D:20261104093000-05'30'"), "2026-11-04T15:00:00Z")
        self.assertIsNone(d("yesterday"))

    def test_shown_text(self):
        self.assertEqual(editread.shown_text(b"BT (Ada) Tj [(Lo) -20 (velace)] TJ ET"), "Ada Lovelace")
        self.assertEqual(editread.shown_text(b"BT <4164> Tj ET"), "Ad")
        self.assertEqual(editread.shown_text(rb"BT (a\(b\)) Tj ET"), "a(b)")

    def test_transformed_size_follows_the_matrix(self):
        self.assertEqual(editread.transformed_size([0, 0, 20, 100], [0, 1, -1, 0, 0, 0]), (100, 20))


class CaseTests(unittest.TestCase):
    def test_every_case_loads_and_has_known_keys(self):
        for suite, op in (("forms", "form_edit"), ("annotate", "annot_edit")):
            cs = load(suite)
            self.assertGreater(len(cs), 50)
            for c in cs:
                self.assertEqual(c.op, op)
                editjudge.check(c)

    def test_a_misspelt_key_is_refused_when_the_case_loads(self):
        c = load("forms")[0]
        c.expect.setdefault("output", {})["widgetz"] = {}
        with self.assertRaises(cases_mod.CaseError):
            editjudge.check(c)

    def test_every_absent_string_is_in_the_input(self):
        # An "absent" check that nothing could ever fail would judge nothing: the string must be in the original file,
        # as bytes (in any form) or as page text.
        for c in load("annotate"):
            want = (c.expect.get("output") or {}).get("bytes_absent") or []
            if not want:
                continue
            pdf = cases_mod.read_ref(c.base, c.operation["input"])
            rd = editread.Reading(pdf)
            for s in want:
                self.assertIsNone(editsections.section_bytes_present(rd, [s], pdf), f"{c.id}: {s!r} is not in the input")


class FailsWithoutTheChangeTests(unittest.TestCase):
    """The judge fails when the library does nothing: the unedited input is not an acceptable answer."""

    def run_unedited(self, suite, cid):
        c = [x for x in load(suite) if x.id == cid][0]
        pdf = cases_mod.read_ref(c.base, c.operation["input"])
        steps = [{"do": s["do"]} for s in c.operation["args"]["steps"]]
        resp = {"id": cid, "status": "ok", "steps": steps, "output": base64.b64encode(pdf).decode(), "is_redacted": False}
        return editjudge.judge(c, resp)

    def test_an_unfilled_form_fails(self):
        self.assertIsNotNone(self.run_unedited("forms", "own:forms/fill/text/basic-via-form"))

    def test_an_unredacted_page_fails(self):
        why = self.run_unedited("annotate", "own:annotate/regions/glyphs/tj")
        self.assertIsNotNone(why)

    def test_missing_markup_fails(self):
        self.assertIsNotNone(self.run_unedited("annotate", "own:annotate/markup/kinds/highlight"))


if __name__ == "__main__":
    unittest.main()
