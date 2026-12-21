import json
import unittest
from pathlib import Path
from unittest.mock import patch

from grounder import check, compile_document, verify
from grounder.compiler import validate
from grounder.parser import ALIASES

DATA = Path(__file__).resolve().parents[1] / "data"


class CheckerTests(unittest.TestCase):
    def test_examples(self):
        for case in json.loads((DATA / "cases.json").read_text()):
            with self.subTest(case=case["id"]):
                ref = (DATA / case["reference"]).read_text()
                result = check(ref, case["answer"])
                self.assertEqual(result["summary"], case["summary"])
                self.assertEqual([c["verdict"] for c in result["claims"]],
                                 [c["verdict"] for c in case["claims"]])
                for c in result["claims"]:
                    for evidence in c["evidence"]:
                        self.assertIn(evidence["quote"], ref)
                if case["id"] == "refunds-3":
                    self.assertEqual(result["claims"][1]["detail"], {"expected": 15, "observed": 30})
                    self.assertEqual([c["evidence"][0]["id"] for c in result["claims"]], ["R1","R2"])
                    self.assertEqual(check(ref.replace("15", "30"), case["answer"])["summary"], "supported")

    def test_roundtrip(self):
        ref = "The maximum leave allowance for employees is 20 days from hiring."
        tree = json.loads(json.dumps(compile_document(ref)))
        validate(tree)
        self.assertEqual(verify(tree, ref), check(ref, ref))
        self.assertEqual(verify(tree, ref)["summary"], "supported")
        tree["reference"] += "!"
        with self.assertRaises(ValueError):
            validate(tree)
        self.assertEqual(check(ref, "")["summary"], "empty")
        self.assertTrue(check(ref + " " + ref.replace("20", "10"), ref)["claims"][0]["needs_review"])

    def test_guards(self):
        ref = "Shipping is free."
        for answer in ("It is free.", "Shipping is free unless late.", "Between 3 and 7 days."):
            out = check(ref, answer)["claims"]
            self.assertEqual(len(out), 1)
            self.assertTrue(out[0]["needs_review"])
        self.assertEqual(check(ref, "Delivery is free.")["summary"], "unsupported")
        with patch.dict(ALIASES, delivery="shipping"):
            self.assertEqual(check(ref, "Delivery is free.")["summary"], "supported")
