"""Pure parts of the read-back judge: page labels, graph signatures, printer's marks geometry, P values."""

import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from onepdf_kit import readback  # noqa: E402


class ReadbackTests(unittest.TestCase):
    def test_label_numbers(self):
        f = readback._label_number
        self.assertEqual([f("/r", n) for n in (1, 4, 9, 14)], ["i", "iv", "ix", "xiv"])
        self.assertEqual([f("/A", n) for n in (1, 26, 27)], ["A", "Z", "AA"])
        self.assertEqual(f("/D", 7), "7")

    def test_marks_geometry(self):
        media, bleed = [0, 0, 100, 100], [20, 20, 80, 80]
        ok = b"5 10 m 15 10 l S 50 2 m 50 12 l S"
        self.assertIsNone(readback._marks_outside_slug(ok, media, bleed))
        self.assertIn("inside the bleed", readback._marks_outside_slug(b"30 30 m 40 40 l S", media, bleed))
        self.assertIn("outside the media", readback._marks_outside_slug(b"-5 10 m 15 10 l S", media, bleed))

    def test_values_compare_loosely_where_qpdf_does(self):
        self.assertTrue(readback.veq({"real": 2.0}, 2))
        self.assertTrue(readback.veq(1, {"real": 1.0}))
        self.assertFalse(readback.veq({"name": "A"}, {"name": "B"}))
        self.assertTrue(readback.veq({"ref": "any"}, {"ref": [3, 0]}))


if __name__ == "__main__":
    unittest.main()
