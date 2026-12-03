import unittest

import support  # noqa: F401
from onepdf_kit.ops import inspect as insp


def obj(value, n=30):
    return {"number": n, "generation": 0, "value": value}


class PartialTests(unittest.TestCase):
    def test_neighbours_must_keep_their_value(self):
        want = {"number": 30, "dict": {"B": 2}, "string_keys": ["S"]}
        ok = [obj({"dict": {"A": 1, "B": 2}})]
        self.assertIsNone(insp._partial(want, ok))
        self.assertIsNotNone(insp._partial(want, [obj({"dict": {"A": 1, "B": 3}})]))
        self.assertIsNotNone(insp._partial(want, [obj({"dict": {"A": 1}})]))          # the neighbour was lost with the damage
        self.assertIsNotNone(insp._partial(want, [obj({"dict": {"B": {"real": 2.0}}})]))   # type is strict

    def test_a_kept_damaged_string_must_be_a_string(self):
        want = {"number": 30, "dict": {"T": 3}, "string_keys": ["S"]}
        self.assertIsNone(insp._partial(want, [obj({"dict": {"T": 3}})]))
        self.assertIsNone(insp._partial(want, [obj({"dict": {"T": 3, "S": {"string": "4142"}}})]))
        self.assertIsNotNone(insp._partial(want, [obj({"dict": {"T": 3, "S": 7}})]))

    def test_array_tail(self):
        want = {"number": 30, "array_tail": [2, 3]}
        self.assertIsNone(insp._partial(want, [obj([1, 2, 3])]))
        self.assertIsNone(insp._partial(want, [obj([2, 3])]))
        self.assertIsNotNone(insp._partial(want, [obj([3])]))
        self.assertIsNotNone(insp._partial(want, [obj([2, 4])]))
        self.assertIsNotNone(insp._partial(want, [obj({"dict": {}})]))

    def test_missing_object(self):
        self.assertIsNotNone(insp._partial({"number": 30, "dict": {}}, [obj({"dict": {}}, 31)]))


if __name__ == "__main__":
    unittest.main()
