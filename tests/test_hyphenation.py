import unittest

import support  # noqa: F401
from onepdf_kit import cases as cases_mod
from onepdf_kit.cases import Case
from onepdf_kit.ops import hyphenate

from gen import hyph_ref, hyph_layout


def case(expect, args=None):
    return Case(id="own:hyphenation/x", suite="hyphenation", origin="own", op="hyphenate",
                operation={"type": "hyphenate", "args": args or {}}, expect=expect, base=cases_mod.ROOT)


class ReferenceTests(unittest.TestCase):
    def test_liang_example_by_hand(self):
        # hy3ph, he2n, hena4, hen5at, 1na, n2at, 1tio, 2io, o2n give votes 3 at 2, 2 at 5, 5 at 6, 4 at 7, 2 at 8, 2 at 10.
        h = hyph_ref.Hyphenator(["hy3ph", "he2n", "hena4", "hen5at", "1na", "n2at", "1tio", "2io", "o2n"], left_min=1, right_min=1, min_word_length=1)
        self.assertEqual(h.breaks("hyphenation"), [2, 6])

    def test_minimums_and_exceptions(self):
        h = hyph_ref.Hyphenator(["a1b"], ["ab-ab"], left_min=2, right_min=2, min_word_length=4)
        self.assertEqual(h.breaks("abab"), [2])          # exception, 2 letters each side
        self.assertEqual(h.breaks("aba"), [])            # shorter than the minimum length
        self.assertEqual(h.breaks("ababab"), [3])   # patterns: points 1, 3, 5; only 3 keeps 2 letters on both sides

    def test_layout_rule(self):
        self.assertEqual(hyph_layout.lines_of("hyphenation", {"hyphenation": [2, 6]}, 42), ["hyphen\u00ad", "ation"])
        self.assertEqual(hyph_layout.lines_of("hyphenation", {"hyphenation": [2, 6]}, 41), ["hy\u00ad", "phen\u00ad", "ation"])


class JudgeTests(unittest.TestCase):
    def test_subset_and_set(self):
        c = case({"value": {"breaks": {"hyphenation": [2, 6]}, "left_min": 2}})
        ok = {"status": "ok", "value": {"breaks": {"hyphenation": [2, 6]}, "left_min": 2, "language": "en-us"}}
        self.assertIsNone(hyphenate.judge(c, ok))
        bad = {"status": "ok", "value": {"breaks": {"hyphenation": [2, 7]}, "left_min": 2}}
        self.assertIn("expected [2, 6]", hyphenate.judge(c, bad))
        s = case({"value_set": ["a", "b"]})
        self.assertIsNone(hyphenate.judge(s, {"status": "ok", "value": ["b", "a"]}))
        self.assertIsNotNone(hyphenate.judge(s, {"status": "ok", "value": ["a"]}))
        self.assertIsNotNone(hyphenate.judge(c, {"status": "error", "error": {"message": "x"}}))
        self.assertIsNone(hyphenate.judge(case({"value": None}), {"status": "ok", "value": None}))


if __name__ == "__main__":
    unittest.main()
