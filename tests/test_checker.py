import json
import unittest
from pathlib import Path
from unittest.mock import patch

from grounder import compile_document, verify
from grounder.compiler import candidates

DATA = Path(__file__).resolve().parents[1] / "data"


class CheckerTests(unittest.TestCase):
    def setUp(self):
        self.policy = (DATA / "refunds.txt").read_text()
        self.tree = compile_document(self.policy)

    def test_examples(self):
        for case in json.loads((DATA / "cases.json").read_text()):
            with self.subTest(case=case["id"]):
                tree = compile_document((DATA / case["reference"]).read_text())
                result = verify(json.loads(json.dumps(tree)), case["answer"])
                self.assertEqual(result["summary"], case["summary"])
                self.assertEqual([x["verdict"] for x in result["claims"]],
                                 [x["verdict"] for x in case["claims"]])

    def test_integrity(self):
        self.assertEqual(verify(self.tree, "")["summary"], "empty")
        self.tree["reference"] += " "
        with self.assertRaises(ValueError):
            verify(self.tree, "")

    def test_retrieval(self):
        for i, rule in enumerate(self.tree["rules"]):
            self.tree["vectors"][rule["id"]] = [float(i != 3)]
        with patch("grounder.compiler.embed", return_value=[1]):
            hits, nearest = candidates(self.tree, dict(text="x", subject="return shipping", predicate="x"))
            self.assertEqual(nearest, ["R1", "R2", "R3"])
            self.assertIn("R4", [r["id"] for r in hits])

    def test_recompile(self):
        answer = json.loads((DATA / "cases.json").read_text())[2]["answer"]
        before = verify(self.tree, answer)["claims"][1]
        self.assertEqual(before["detail"], {"expected": 15, "observed": 30})
        self.assertEqual(before["evidence"][0]["id"], "R2")
        revised = compile_document(self.policy.replace("15 days", "30 days"))
        self.assertEqual(verify(revised, answer)["summary"], "supported")

    def test_review(self):
        self.assertTrue(verify(self.tree, "It is free.")["claims"][0]["needs_review"])
        self.assertEqual(verify(self.tree, "Return shipping is free.")["claims"][0]["verdict"], "contradicted")
