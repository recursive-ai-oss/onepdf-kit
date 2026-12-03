"""The judge of the pdfa and convert suites: the veraPDF report reader and the checks on the library's violations and changes."""
import unittest

import support  # noqa: F401  (puts tools/ on the path)
from onepdf_kit import verapdf
from onepdf_kit.ops import pdfa_judge

REPORT = """<?xml version="1.0" encoding="utf-8"?><report><jobs><job><validationReport jobEndStatus="normal" profileName="PDF/A-2B validation profile" isCompliant="false">
<details><rule specification="ISO 19005-2:2011" clause="6.2.11.4.1" testNumber="1" status="failed" failedChecks="1"><description>embedded</description>
<check status="failed"><errorMessage>The font program is not embedded</errorMessage></check></rule>
<rule specification="ISO 19005-2:2011" clause="6.1.2" testNumber="1" status="passed" failedChecks="0"><description>header</description></rule></details>
</validationReport></job></jobs></report>"""


class VeraReport(unittest.TestCase):
    def test_failed_rules_only(self):
        r = verapdf.parse(REPORT)
        self.assertFalse(r.compliant)
        self.assertEqual(r.clauses(), {"6.2.11.4.1"})
        self.assertTrue(r.failed("6.2.11"))
        self.assertFalse(r.failed("6.2.1"))
        self.assertIn("not embedded", r.summary())

    def test_unprocessed_file(self):
        with self.assertRaises(RuntimeError):
            verapdf.parse(REPORT.replace('jobEndStatus="normal"', 'jobEndStatus="failed"'))


class Violations(unittest.TestCase):
    V = [{"clause": "6.2.11.4.1", "message": "x", "object": 4, "page": -1}]

    def test_sub_clause_counts_for_its_parent(self):
        self.assertIsNone(pdfa_judge._violations({"clauses": ["6.2.11"], "named_object": True}, self.V, 0))
        self.assertIsNotNone(pdfa_judge._violations({"clauses": ["6.2.4"]}, self.V, 0))

    def test_empty_and_exact(self):
        self.assertIsNotNone(pdfa_judge._violations({"empty": True}, self.V, 0))
        self.assertIsNone(pdfa_judge._violations({"empty": True}, [], 0))
        self.assertIsNotNone(pdfa_judge._violations({"clauses": ["6.2.11.4.1", "6.3"], "exact": True}, self.V, 0))

    def test_message_is_required(self):
        self.assertIsNotNone(pdfa_judge._violations({"clauses": ["6.2.11"]}, [{"clause": "6.2.11.4.1", "message": "", "object": 1, "page": 0}], 0))


class Changes(unittest.TestCase):
    C = [{"kind": "FontsEmbedded", "count": 2, "description": "d"}]

    def test_has_min_and_lacks(self):
        self.assertIsNone(pdfa_judge._changes({"has": [{"kind": "FontsEmbedded", "min": 2}], "lacks": ["EncryptionRemoved"]}, self.C))
        self.assertIsNotNone(pdfa_judge._changes({"has": [{"kind": "FontsEmbedded", "min": 3}]}, self.C))
        self.assertIsNotNone(pdfa_judge._changes({"lacks": ["FontsEmbedded"]}, self.C))
        self.assertIsNotNone(pdfa_judge._changes({"empty": True}, self.C))


if __name__ == "__main__":
    unittest.main()
