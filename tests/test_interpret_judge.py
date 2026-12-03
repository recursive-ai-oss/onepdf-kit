import unittest

import support  # noqa: F401
from onepdf_kit.ops import interpret as interp
from onepdf_kit.ops import interpret_dlist as dl
from onepdf_kit.ops import interpret_extra as ex

TEXT = """onepdf-display-list 6
page box=0 0 200 200 name=CropBox rotate=0 unit=1 scale=1 size=200 200 base=[1 0 0 -1 0 200]
  begin-annot /Square rect=0 0 100 100 flags=4
    gs ctm=[1 0 0 -1 0 200] fill=rgb(0 1 0) stroke=rgb(1 0 0) lw=4 cap=0 join=0 miter=10 dash=[] phase=0 flat=1 ri=RelativeColorimetric fa=1 sa=1 bm=Normal sm=0 ais=0 op=000
    fillstroke nonzero M 10 10 L 90 10 L 90 90 L 10 90 Z
  end-annot
end-page
"""


class ArtTests(unittest.TestCase):
    def test_a_shape_is_found_by_state_and_device_box(self):
        art = [{"subtype": "Square", "shapes": [{"kind": "paint", "box": [10, 110, 90, 190], "lw": 4, "stroke": "rgb(1 0 0)", "fill": "rgb(0 1 0)"}]}]
        self.assertIsNone(ex.judge_art(art, TEXT))

    def test_a_wrong_box_colour_or_count_is_reported(self):
        for shape in ({"box": [10, 110, 90, 192]}, {"stroke": "rgb(0 0 1)"}, {"lw": 3}):
            art = [{"shapes": [dict({"kind": "paint"}, **shape)]}]
            self.assertIn("matching", ex.judge_art(art, TEXT))
        self.assertIn("records", ex.judge_art([{"count": {"paint": 2}}], TEXT))
        self.assertIn("brackets", ex.judge_art([{}, {}], TEXT))

    def test_max_zero_means_none(self):
        self.assertIsNone(ex.judge_art([{"shapes": [{"kind": "text", "max": 0}]}], TEXT))
        self.assertIn("matching", ex.judge_art([{"shapes": [{"kind": "paint", "max": 0}]}], TEXT))


class InvariantTests(unittest.TestCase):
    EX = {"invariants_only": True, "invariants": {"finite": True, "items_sane": True, "min_records": 3}}

    def test_a_complete_finite_page_passes(self):
        resp = {"items": [{"bounds": None}, {"bounds": [10, 110, 90, 190]}, {"bounds": [None] * 4}]}
        self.assertIsNone(interp.judge_invariants(self.EX, TEXT, resp))

    def test_each_broken_invariant_is_reported(self):
        ok = {"items": [{"bounds": [1, 2, 3, 4]}]}
        self.assertIn("not a complete page", interp.judge_invariants(self.EX, TEXT.replace("end-page\n", ""), ok))
        self.assertIn("bracket", interp.judge_invariants(self.EX, TEXT.replace("  end-annot\n", ""), ok))
        self.assertIn("non-finite", interp.judge_invariants(self.EX, TEXT.replace("M 10 10", "M nan 10"), ok))
        self.assertIn("non-finite", interp.judge_invariants(self.EX, TEXT.replace("M 10 10", "M -huge 10"), ok))
        self.assertIn("not ordered", interp.judge_invariants(self.EX, TEXT, {"items": [{"bounds": [5, 2, 3, 4]}]}))
        self.assertIn("not finite", interp.judge_invariants(self.EX, TEXT, {"items": [{"bounds": [1, None, 3, 4]}]}))
        self.assertIn("no items", interp.judge_invariants(self.EX, TEXT, {}))
        self.assertIn("at least", interp.judge_invariants({"invariants": {"min_records": 99}}, TEXT, ok))

    def test_the_mask_for_a_graphics_state_font_name(self):
        line = "text font=/F1 size=14 mode=0 tc=0 tw=0 th=1 rise=0 tm=[1 0 0 1 0 0] vert=0 adv=1 0 codes=41 glyphs=[65@0,0,0.6]"
        self.assertEqual(dl.masked(line, {"font_name"}).split(" ")[1], "font=#")
        self.assertEqual(dl.masked(line, set()).split(" ")[1], "font=/F1")


if __name__ == "__main__":
    unittest.main()
