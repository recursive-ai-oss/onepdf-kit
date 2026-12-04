"""A veraPDF report that has no validationReport (the tool's PARSE failure) must not crash a run."""
import hashlib
import os
import stat
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
from onepdf_kit import runner, verapdf

GOOD = """<report><jobs><job><validationReport jobEndStatus="normal" profileName="PDF/A-2B" isCompliant="true"><details/></validationReport></job></jobs></report>"""
PARSE = """<report><jobs><job><taskResult type="PARSE" isSuccess="false"><exceptionMessage>boom</exceptionMessage></taskResult></job></jobs></report>"""


class Adapter:
    def run(self, *a):
        return {"status": "ok"}


class Handler:
    def __init__(self, pdf):
        self.pdf = pdf

    def request(self, case):
        return {}, {}

    def judge(self, case, resp):
        rep = verapdf.validate(self.pdf, "2b")
        return None if rep.compliant else "not compliant"


class Case:
    id, op, requires = "x", "dump", []


class CachedFailureReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.saved = {k: os.environ.get(k) for k in ("KIT_CACHE", "VERAPDF")}
        os.environ["KIT_CACHE"] = str(self.dir / "cache")
        verapdf._VERSION[:] = ["9.9.9"]
        verapdf._MEMO.clear()
        self.pdf = b"%PDF-1.7 not a real file"
        key = hashlib.sha256(self.pdf).hexdigest() + "-2b"
        self.entry = self.dir / "cache" / "verapdf-results" / "9.9.9" / (key + ".xml")
        self.entry.parent.mkdir(parents=True)

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        verapdf._VERSION.clear()
        verapdf._MEMO.clear()
        self.tmp.cleanup()

    def tool(self, report):
        p = self.dir / "fakevera"
        (self.dir / "report.xml").write_text(report)
        p.write_text(f"#!/bin/sh\ncat '{self.dir / 'report.xml'}'\n")
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
        os.environ["VERAPDF"] = str(p)

    def test_cached_parse_failure_is_discarded_and_revalidated(self):
        self.entry.write_text(PARSE)
        self.tool(GOOD)
        self.assertEqual(runner.judge_case(Case(), Adapter(), Handler(self.pdf), {"dump"}), ("pass", ""))
        self.assertIn("<validationReport", self.entry.read_text())

    def test_a_report_the_tool_cannot_give_fails_the_case_with_a_reason(self):
        self.entry.write_text(PARSE)
        self.tool(PARSE)
        status, why = runner.judge_case(Case(), Adapter(), Handler(self.pdf), {"dump"})
        self.assertEqual(status, "fail")
        self.assertIn("witness failure", why)
        self.assertFalse(self.entry.exists())


if __name__ == "__main__":
    unittest.main()
