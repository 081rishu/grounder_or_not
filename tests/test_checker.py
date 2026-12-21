import json
import unittest
from pathlib import Path
from grounder import check, compile_document, verify

from tests.case_report import check_cases

DATA = Path(__file__).resolve().parents[1] / "data"


class CheckerTests(unittest.TestCase):
    def test_examples(self):
        def run(case):
            reference = (DATA / case["reference"]).read_text(encoding="utf-8")
            return reference, check(reference, case["answer"])

        check_cases(self, json.loads((DATA / "cases.json").read_text(encoding="utf-8")), run)

    def test_roundtrip_and_conflicts(self):
        text = "The maximum leave allowance for employees is 20 days from hiring."
        tree = json.loads(json.dumps(compile_document(text)))
        self.assertEqual(verify(tree, text), check(text, text))
        self.assertEqual(verify(tree, "")["summary"], "empty")
        self.assertTrue(check(text + " " + text.replace("20", "10"), text)["claims"][0]["needs_review"])
        self.assertTrue(verify(tree, "It is free.")["claims"][0]["needs_review"])
        self.assertEqual(check("The company processes refunds.", "Refunds are processed by the company.")["summary"], "supported")
