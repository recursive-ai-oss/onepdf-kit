"""The signature judge's partial comparison and its DER reader (tools/onepdf_kit/sigjudge.py)."""

import unittest

from support import *  # noqa: F401,F403  (puts tools/ on the path)

from onepdf_kit import sigjudge


class Subset(unittest.TestCase):
    def test_states_only_what_it_checks(self):
        self.assertIsNone(sigjudge.subset({"a": 1}, {"a": 1, "b": 2}))
        self.assertIn("expected 2", sigjudge.subset({"a": 2}, {"a": 1}))

    def test_not_equal_marker(self):
        self.assertIsNone(sigjudge.subset({"chain": "!trusted"}, {"chain": "expired"}))
        self.assertIsNotNone(sigjudge.subset({"chain": "!trusted"}, {"chain": "trusted"}))

    def test_contains_and_changes(self):
        act = {"warnings": ["Revocation was not checked"], "changes": [{"category": "annotation", "allowed": False}]}
        self.assertIsNone(sigjudge.subset({"warnings_contains": ["revocation"], "disallowed_any": True,
                                           "categories_include": ["annotation"]}, act))
        self.assertIsNotNone(sigjudge.subset({"disallowed_any": False}, act))
        self.assertIsNotNone(sigjudge.subset({"warnings_contains": ["weak"]}, act))

    def test_lists_compare_in_order_and_length(self):
        self.assertIsNone(sigjudge.subset([{"a": 1}, {"a": 2}], [{"a": 1, "x": 0}, {"a": 2}]))
        self.assertIsNotNone(sigjudge.subset([{"a": 1}], []))


class Der(unittest.TestCase):
    def test_reads_short_and_long_lengths(self):
        self.assertEqual(sigjudge.der_read(bytes([0x04, 3, 1, 2, 3])), (4, 2, 5))
        data = bytes([0x04, 0x82, 0x01, 0x00]) + bytes(256)
        self.assertEqual(sigjudge.der_read(data), (4, 4, 260))

    def test_trims_zero_padding(self):
        der = bytes([0x30, 2, 5, 0])
        self.assertEqual(sigjudge.trim_der(der + bytes(10)), der)


if __name__ == "__main__":
    unittest.main()
