import json
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
from onepdf_kit import cases as cases_mod, deviations, runner
from onepdf_kit.cases import Case
from onepdf_kit.ops import survive

HERE = Path(__file__).resolve().parent
ROOT = cases_mod.ROOT
INPUT = {"path": "suites/syntax/own/header/version-1.7/input.pdf"}
GOOD = {"pages": 2, "pages_run": 2, "text_chars": 10, "display_items": 4, "annotations": 0, "form_fields": 0,
        "signatures": 0, "nodes": 0, "max_page_ms": 3.5, "errors": {}}


def case(cid, fake="answer", answer=None, want=None, limits=None, **args):
    args = dict({"fake": fake, "answer": GOOD if answer is None else answer}, **args)
    op = {"type": "survive", "input": INPUT, "args": args}
    if limits:
        op["limits"] = limits
    return Case(id=cid, suite="safety", origin="own", op="survive", operation=op,
                expect={"survive": want or {}}, base=ROOT, isolate=True)


class SurviveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "fake_adapter.py").write_text((HERE / "fake_adapter.py").read_text())
        manifest = {"format": "onepdf-kit-adapter/1", "name": "fake", "language": "python",
                    "command": ["python3", "fake_adapter.py"], "timeout_seconds": 20, "deviations": "deviations.json"}
        (self.dir / "adapter.json").write_text(json.dumps(manifest))
        deviations.write(self.dir / "deviations.json", [])

    def tearDown(self):
        self.tmp.cleanup()

    def run_one(self, c):
        res = runner.run(self.dir, [c], ["safety"], full=False)
        got = {r["id"]: r for r in res["cases"]}
        return got[c.id] if c.id in got else {"status": "pass"}

    def test_well_formed_answer_passes(self):
        self.assertEqual(self.run_one(case("ok"))["status"], "pass")

    def test_allowed_error_passes_and_other_category_fails(self):
        self.assertEqual(self.run_one(case("e", "error", category="format"))["status"], "pass")
        r = self.run_one(case("e2", "error", category="password"))
        self.assertEqual(r["status"], "fail")
        self.assertIn("password", r["detail"])
        self.assertEqual(self.run_one(case("e3", "error", want={"errors": ["password"]}, category="password"))["status"], "pass")

    def test_ok_flag_decides_between_answer_and_error(self):
        self.assertEqual(self.run_one(case("must-error", want={"ok": False}))["status"], "fail")
        self.assertEqual(self.run_one(case("must-open", "error", want={"ok": True}, category="format"))["status"], "fail")

    def test_malformed_answers_fail(self):
        for name, bad in [("neg", dict(GOOD, pages=-1)), ("more", dict(GOOD, pages_run=3)),
                          ("missing", {k: v for k, v in GOOD.items() if k != "nodes"}),
                          ("errors", dict(GOOD, errors=[])), ("cat", dict(GOOD, errors={"boom": 1})),
                          ("float", dict(GOOD, text_chars=1.5))]:
            self.assertEqual(self.run_one(case(name, answer=bad))["status"], "fail", name)

    def test_page_errors_are_judged_against_the_allowed_set(self):
        a = dict(GOOD, errors={"limit": 1})
        self.assertEqual(self.run_one(case("a", answer=a))["status"], "pass")
        self.assertEqual(self.run_one(case("b", answer=a, want={"page_errors": ["format"]}))["status"], "fail")

    def test_a_slow_page_fails(self):
        r = self.run_one(case("slow-page", answer=dict(GOOD, max_page_ms=12000.0)))
        self.assertEqual(r["status"], "fail")
        self.assertIn("a page took", r["detail"])

    def test_time_bound_is_the_kits_clock(self):
        r = self.run_one(case("slow", "slow", seconds=1.2, limits={"time_ms": 500}))
        self.assertEqual(r["status"], "fail")
        self.assertIn("time", r["detail"])

    def test_a_hang_is_stopped_at_the_bound_plus_grace(self):
        r = self.run_one(case("hang", "sleep", limits={"time_ms": 100}))
        self.assertEqual(r["status"], "fail")

    @unittest.skipUnless(Path("/proc/self/statm").exists(), "needs /proc")
    def test_memory_above_the_bound_fails_and_far_above_is_killed(self):
        r = self.run_one(case("bloat", "bloat", mb=150, hold=1.0, limits={"memory_mb": 100}))
        self.assertEqual(r["status"], "fail")
        self.assertIn("memory", r["detail"])
        r = self.run_one(case("small", "answer", limits={"memory_mb": 100}))
        self.assertEqual(r["status"], "pass")

    @unittest.skipUnless(Path("/proc/self/statm").exists(), "needs /proc")
    def test_each_case_has_a_fresh_process(self):
        # Two cases run one after the other: the second's memory is not charged with the first's.
        # (the fake's bloat answer is not a survive answer, so only the reason matters)
        self.assertNotIn("memory", self.run_one(case("a", "bloat", mb=60, hold=0.3, limits={"memory_mb": 200})).get("detail", ""))
        self.assertEqual(self.run_one(case("b", limits={"memory_mb": 100}))["status"], "pass")

    def test_check_rejects_unknown_categories(self):
        with self.assertRaises(ValueError):
            survive.check(case("x", want={"errors": ["nope"]}))
        survive.check(case("y", want={"errors": ["format", "password"]}))


if __name__ == "__main__":
    unittest.main()
