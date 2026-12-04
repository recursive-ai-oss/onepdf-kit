"""veraPDF 1.28.2 refuses about 2 % of valid AES-256 (R6) files as a wrong password: the runner asks for the output again."""
import os
import stat
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
from onepdf_kit import runner, verapdf

GOOD = """<report><jobs><job><validationReport jobEndStatus="normal" profileName="PDF/A-2B" isCompliant="true"><details/></validationReport></job></jobs></report>"""
WRONG_PW = """<report><jobs><job><taskResult type="PARSE" isSuccess="false"><exceptionMessage>Couldn't parse the file: encrypted PDF with unknown or wrong password</exceptionMessage></taskResult></job></jobs></report>"""

R6 = b"%PDF-2.0\n1 0 obj\n<</Filter/Standard/V 5/R 6/Length 256/O(x)/U(y)>>\nendobj\ntrailer<</Encrypt 1 0 R>>\n"
R4 = R6.replace(b"/R 6", b"/R 4")


class Adapter:
    """Every request returns a different file, as AES-256 output does; `files` is the sequence of outputs."""
    def __init__(self, files):
        self.files, self.calls = list(files), 0

    def run(self, *a):
        self.calls += 1
        return {"status": "ok", "pdf": self.files.pop(0)}


class Handler:
    def request(self, case):
        return {}, {}

    def judge(self, case, resp):
        rep = verapdf.validate(resp["pdf"], "2b")
        return None if rep.compliant else "not compliant"


class Case:
    id, op, requires = "x", "dump", []


class WrongPasswordRetry(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.old = {k: os.environ.get(k) for k in ("VERAPDF", "KIT_CACHE")}
        os.environ["KIT_CACHE"] = str(self.dir / "cache")
        verapdf._MEMO.clear()
        runner.RETRIES.clear()
        # A fake veraPDF that refuses any file containing the marker "BAD" and accepts the rest.
        tool = self.dir / "fakevera"
        (self.dir / "good.xml").write_text(GOOD)
        (self.dir / "bad.xml").write_text(WRONG_PW)
        tool.write_text(f"#!/bin/sh\nfor last; do :; done\nif grep -q BAD \"$last\"; then cat '{self.dir / 'bad.xml'}'; "
                        f"elif [ \"$1\" = --version ]; then echo 'veraPDF 1.28.2'; else cat '{self.dir / 'good.xml'}'; fi\n")
        tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
        os.environ["VERAPDF"] = str(tool)

    def tearDown(self):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        verapdf._MEMO.clear()
        runner.RETRIES.clear()
        self.tmp.cleanup()

    def judge(self, files):
        a = Adapter(files)
        return runner.judge_case(Case(), a, Handler(), {"dump"}), a.calls

    def test_a_refused_output_is_asked_for_again_and_passes(self):
        (status, why), calls = self.judge([R6 + b"BAD1", R6 + b"ok2"])
        self.assertEqual((status, why, calls), ("pass", "", 2))
        self.assertEqual(runner.RETRIES, [{"id": "x", "attempts": 2, "outcome": "pass"}])

    def test_two_retries_are_allowed(self):
        (status, _), calls = self.judge([R6 + b"BAD1", R6 + b"BAD2", R6 + b"ok3"])
        self.assertEqual((status, calls), ("pass", 3))
        self.assertEqual(runner.RETRIES[0]["attempts"], 3)

    def test_still_refused_after_three_attempts_fails_with_the_reason(self):
        (status, why), calls = self.judge([R6 + b"BAD1", R6 + b"BAD2", R6 + b"BAD3", R6 + b"ok4"])
        self.assertEqual((status, calls), ("fail", 3))
        self.assertIn("wrong password", why)
        self.assertIn("3 attempts", why)
        self.assertEqual(runner.RETRIES, [{"id": "x", "attempts": 3, "outcome": "fail"}])

    def test_a_clean_first_attempt_records_nothing(self):
        (status, _), calls = self.judge([R6 + b"ok1"])
        self.assertEqual((status, calls), ("pass", 1))
        self.assertEqual(runner.RETRIES, [])

    def test_a_refusal_of_a_file_that_is_not_r6_is_not_retried(self):
        (status, why), calls = self.judge([R4 + b"BAD1", R4 + b"ok2"])
        self.assertEqual((status, calls), ("fail", 1))
        self.assertIn("witness failure", why)
        self.assertEqual(runner.RETRIES, [])


if __name__ == "__main__":
    unittest.main()
