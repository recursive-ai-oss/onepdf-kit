import json
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
from onepdf_kit import canon, cases as cases_mod, cli, deviations, parity, runner
from onepdf_kit.cases import Case

HERE = Path(__file__).resolve().parent
ROOT = cases_mod.ROOT
INPUT = {"path": "suites/syntax/own/header/version-1.7/input.pdf"}
GOOD = {"version": "1.7", "trailer": {"Size": {"real": 1.0}},
        "objects": [{"number": 1, "generation": 0, "value": {"dict": {"A": 1}}}]}
EXPECT = {"status": "ok", "version": "1.7", "objects": [{"number": 1, "generation": 0, "value": {"dict": {"A": 1}}}]}


def case(cid, fake="answer", answer=None, expect=None, requires=(), **extra):
    args = dict({"fake": fake, "answer": GOOD if answer is None else answer, "probe": [1, 3]}, **extra)
    return Case(id=cid, suite="syntax", origin="own", op="dump", operation={"type": "dump", "input": INPUT, "args": args},
                expect=expect or EXPECT, base=ROOT, requires=list(requires), tags=["feature:open.path"])


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "fake_adapter.py").write_text((HERE / "fake_adapter.py").read_text())
        self.manifest = {"format": "onepdf-kit-adapter/1", "name": "fake", "language": "python",
                         "command": ["python3", "fake_adapter.py"], "timeout_seconds": 1, "deviations": "deviations.json"}
        self.set_deviations([])

    def tearDown(self):
        self.tmp.cleanup()

    def set_deviations(self, entries):
        (self.dir / "adapter.json").write_text(json.dumps(self.manifest))
        deviations.write(self.dir / "deviations.json", entries)

    def run_cases(self, cs, full=True):
        return runner.run(self.dir, cs, ["syntax"], full=full)

    def statuses(self, res):
        out = {c["id"]: c["status"] for c in res["cases"]}
        return out

    def test_every_status(self):
        cs = [case("ok"), case("wrong", answer=dict(GOOD, version="1.4")), case("declines", "unsupported"),
              case("crashes", "crash"), case("needs", requires=["dump:xref"]),
              case("error-expected", "error", expect={"status": "error", "category": "limit"}, category="limit")]
        res = self.run_cases(cs)
        st = self.statuses(res)
        self.assertEqual(res["counts"]["syntax"], {"pass": 2, "fail": 2, "unsupported": 2})
        self.assertEqual(st["wrong"], "fail")
        self.assertEqual(st["crashes"], "fail")
        self.assertEqual(sorted(i for u in res["unsupported"] for i in u["cases"]), ["declines", "needs"])
        self.assertFalse(runner.ok(res))

    def test_timeout_exit_garbage_and_wrong_id_fail_only_that_case(self):
        cs = [case("sleep", "sleep"), case("exit", "exit"), case("garbage", "garbage"), case("wrong-id", "wrong-id"), case("after")]
        res = self.run_cases(cs)
        self.assertEqual(res["counts"]["syntax"], {"fail": 4, "pass": 1})
        self.assertEqual(self.statuses(res).get("after"), None)

    def test_deviation_makes_failure_and_unsupported_not_fatal(self):
        entries = [{"case": "b", "suite": "syntax", "category": "library-bug", "reason": "x"},
                   {"case": "u", "suite": "syntax", "category": "intended", "reason": "documented"},
                   {"case": "a", "suite": "syntax", "category": "intended", "reason": "passes, so stale"},
                   {"case": "gone", "suite": "syntax", "category": "intended", "reason": "no such case"}]
        self.set_deviations(entries)
        res = self.run_cases([case("a"), case("b", answer=dict(GOOD, version="9")), case("u", "unsupported")])
        st = self.statuses(res)
        self.assertEqual((st["b"], st["u"], st["a"], st["gone"]), ("deviation", "deviation", "stale", "stale"))
        self.assertFalse(runner.ok(res))
        res = self.run_cases([case("b", answer=dict(GOOD, version="9"))], full=False)
        self.assertNotIn("gone", self.statuses(res))

    def test_isolated_case_gets_a_fresh_process(self):
        count = lambda cs: self.run_cases(cs)["counts"]["syntax"]
        self.assertEqual(count([case("x"), case("a", "first-only")]), {"pass": 1, "fail": 1})
        iso = [case("x"), case("a", "first-only")]
        iso[1].isolate = True
        self.assertEqual(count(iso), {"pass": 2})

    def test_filters_are_repeatable_substrings(self):
        cs = [case("alpha/one"), case("alpha/two"), case("beta/one")]
        self.assertEqual([c.id for c in cli.select(cs, ["two", "beta"])], ["alpha/two", "beta/one"])
        self.assertEqual(len(cli.select(cs, None)), 3)

    def test_deviation_files_have_one_canonical_layout(self):
        entries = [{"case": "b", "suite": "syntax", "category": "library-bug", "reason": "x"},
                   {"case": "a", "suite": "syntax", "category": "intended", "reason": "y"}]
        text = deviations.render(entries)
        self.assertEqual(text, deviations.render(list(reversed(entries))))
        with self.assertRaises(deviations.DeviationsError):
            deviations.render([dict(entries[0], category="flaky")])

    def test_committed_deviation_files_are_canonical(self):
        for p in (ROOT / "adapters").glob("*/deviations.json"):
            text = p.read_text("utf-8")
            self.assertEqual(text, deviations.render(deviations.load_text(text)), p.as_posix())

    def test_parity_lists_what_b_passes_and_a_does_not(self):
        ids = {"syntax": ["a", "b", "c", "d"]}
        mk = lambda cases_, unsup=(): {"format": "onepdf-kit-results/1", "suites": ["syntax"], "cases": cases_,
                                       "unsupported": [{"suite": "syntax", "op": "dump", "reason": "r", "count": len(unsup), "cases": list(unsup)}] if unsup else []}
        a = mk([{"id": "b", "suite": "syntax", "status": "deviation", "category": "library-bug", "reason": "r"},
                {"id": "c", "suite": "syntax", "status": "fail", "detail": "d"}], ["d"])
        b = mk([])
        r = parity.compare(a, b, ids)
        self.assertEqual([e["id"] for e in r["recorded"]], ["b"])
        self.assertEqual(sorted(e["id"] for e in r["unrecorded"]), ["c", "d"])


class CanonTests(unittest.TestCase):
    def test_types_are_strict(self):
        self.assertIsNotNone(canon.differ(1, {"real": 1.0}))
        self.assertIsNotNone(canon.differ(True, 1))
        self.assertIsNone(canon.differ({"real": 0.1}, {"real": 0.1 + 1e-12}))
        self.assertIsNotNone(canon.differ({"name": "A"}, {"string": "41"}))
        self.assertIsNone(canon.differ({"dict": {"A": [1, None]}}, {"dict": {"A": [1, None]}}))
        self.assertIn("/B", canon.differ({"dict": {"A": 1, "B": 2}}, {"dict": {"A": 1}}))

    def test_name_text_escapes_the_bytes_that_need_it(self):
        self.assertEqual(canon.name_text(b"A B#/"), "A#20B#23#2F")
        self.assertEqual(canon.name_text("é".encode()), "#C3#A9")

    def test_stream_digests_are_compared(self):
        s = lambda sha: {"stream": {"dict": {}, "raw": {"length": 1, "sha256": "a"}, "decoded": {"length": 1, "sha256": sha}}}
        self.assertIsNone(canon.differ(s("b"), s("b")))
        self.assertIn("decoded", canon.differ(s("b"), s("c")))

    def test_access_judge_checks_order_types_and_every_answer(self):
        from onepdf_kit.ops import access
        qs = [{"at": [5], "call": "keys"}, {"at": [5], "call": "int", "key": "A", "default": 0}, {"at": [5], "call": "get", "key": "A"}]
        c = Case(id="x", suite="syntax", origin="own", op="access", operation={"type": "access", "input": INPUT, "args": {"queries": qs}},
                 expect={"status": "ok", "answers": [["B", "A"], 3, {"real": 3.5}]}, base=ROOT, requires=["access"], tags=[])
        ok = {"status": "ok", "answers": [["B", "A"], 3, {"real": 3.5}]}
        self.assertIsNone(access.judge(c, ok))
        self.assertIsNotNone(access.judge(c, dict(ok, answers=[["A", "B"], 3, {"real": 3.5}])))
        self.assertIsNotNone(access.judge(c, dict(ok, answers=[["B", "A"], {"real": 3.0}, {"real": 3.5}])))   # an integer is not a real
        self.assertIsNotNone(access.judge(c, dict(ok, answers=[["B", "A"], 3, 3])))
        self.assertIsNotNone(access.judge(c, dict(ok, answers=[["B", "A"], 3])))


class CaseFilesTests(unittest.TestCase):
    def test_every_committed_case_loads_and_builds_its_request(self):
        names = cases_mod.suite_names()
        total = 0
        for n in names:
            for c in cases_mod.load_suite(n):
                from onepdf_kit import ops
                h = ops.handlers()[c.op]
                getattr(h, "check", h.request)(c)
                total += 1
        self.assertGreaterEqual(total, 0)


if __name__ == "__main__":
    unittest.main()
