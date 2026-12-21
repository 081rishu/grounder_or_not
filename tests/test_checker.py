import json
import unittest
from pathlib import Path
from grounder import check, compile_document, verify

DATA = Path(__file__).resolve().parents[1] / "data"


class CheckerTests(unittest.TestCase):
    def test_examples(self):
        for case in json.loads((DATA / "cases.json").read_text()):
            with self.subTest(case=case["id"]):
                reference = (DATA / case["reference"]).read_text()
                result = check(reference, case["answer"])
                self.assertEqual([c["verdict"] for c in result["claims"]],
                                 [c["verdict"] for c in case["claims"]], result)
                self.assertEqual(result["summary"], case["summary"])
                for item in result["claims"]:
                    for evidence in item["evidence"]:
                        self.assertIn(evidence["quote"], reference)

    def test_roundtrip_and_conflicts(self):
        text = "The maximum leave allowance for employees is 20 days from hiring."
        tree = json.loads(json.dumps(compile_document(text)))
        self.assertEqual(verify(tree, text), check(text, text))
        self.assertEqual(verify(tree, "")["summary"], "empty")
        self.assertTrue(check(text + " " + text.replace("20", "10"), text)["claims"][0]["needs_review"])
        self.assertTrue(verify(tree, "It is free.")["claims"][0]["needs_review"])
        self.assertEqual(check("The company processes refunds.", "Refunds are processed by the company.")["summary"], "supported")
