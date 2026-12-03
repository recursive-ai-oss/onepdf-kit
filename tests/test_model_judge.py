import unittest

import support  # noqa: F401
from onepdf_kit import cases as cases_mod
from onepdf_kit.cases import Case
from onepdf_kit.ops import model


def case(expect_model, status="ok", **extra):
    return Case(id="own:model/test", suite="model", origin="own", op="model", operation={"type": "model", "args": {"view": "rect"}},
                expect={"status": status, "model": expect_model, **extra}, base=cases_mod.ROOT)


def ok(**body):
    return {"id": "1", "status": "ok", **body}


class ModelJudgeTests(unittest.TestCase):
    def test_listed_fields_are_judged_and_others_ignored(self):
        c = case({"a": 1, "b": [1, 2]})
        self.assertIsNone(model.judge(c, ok(a=1, b=[1, 2], extra="x")))
        self.assertIn("model/a", model.judge(c, ok(a=2, b=[1, 2])))
        self.assertIn("expected 2 elements", model.judge(c, ok(a=1, b=[1])))
        self.assertIn("missing", model.judge(c, ok(b=[1, 2])))

    def test_null_means_absent_and_numbers_have_a_tolerance(self):
        c = case({"gone": None, "x": 0.5})
        self.assertIsNone(model.judge(c, ok(x=0.5000000001)))
        self.assertIn("expected no value", model.judge(c, ok(gone=3, x=0.5)))
        self.assertIn("model/x", model.judge(c, ok(x=0.6)))

    def test_booleans_are_not_numbers(self):
        self.assertIn("model/f", model.judge(case({"f": 1}), ok(f=True)))
        self.assertIn("model/f", model.judge(case({"f": True}), ok(f=1)))

    def test_errors(self):
        c = case(None, status="error", category="format")
        self.assertIsNone(model.judge(c, {"id": "1", "status": "error", "error": {"category": "format"}}))
        self.assertIn("expected error", model.judge(c, ok()))
        self.assertIn("refused", model.judge(case({}), {"id": "1", "status": "error", "error": {"category": "format", "message": "x"}}))


if __name__ == "__main__":
    unittest.main()
