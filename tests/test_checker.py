import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from grounder import check, compile_document, verify
from grounder.nli import Reviewer

DATA = Path(__file__).resolve().parents[1] / "data"


class CheckerTests(unittest.TestCase):
    def test_examples(self):
        for c in json.loads((DATA / "cases.json").read_text()):
            with self.subTest(case=c["id"]):
                reference = (DATA / c["reference"]).read_text()
                result = check(reference, c["answer"])
                self.assertEqual(result["summary"], c["summary"])
                self.assertEqual([x["verdict"] for x in result["claims"]],
                                 [x["verdict"] for x in c["claims"]])
                for got, want in zip(result["claims"], c["claims"]):
                    if got["verdict"] != "unsupported":
                        self.assertEqual(got["evidence"][0]["quote"],
                                         reference.splitlines()[want["evidence_line"]-1])

    def test_roundtrip(self):
        policy = (DATA / "refunds.txt").read_text()
        tree = json.loads(json.dumps(compile_document(policy)))
        answer = "The maximum refund window for unopened items is 30 days from purchase."
        self.assertEqual(verify(tree, answer), check(policy, answer))
        self.assertEqual(verify(tree, answer)["claims"][0]["detail"], dict(expected=15, observed=30))
        self.assertEqual(check(policy.replace("15", "30"), answer)["summary"], "supported")
        self.assertEqual(verify(tree, "")["summary"], "empty")

    def test_review(self):
        stub = Mock(return_value=dict(label="entailment"))
        policy = "The maximum refund window for unopened items is 15 days from purchase."
        for answer in (policy, policy.replace("15", "30"), "Shipping is free."):
            check(policy, answer, stub)
        stub.assert_not_called()
        paraphrase = "The deadline for unopened items is a fortnight."
        claim = check(policy, paraphrase, stub)["claims"][0]
        stub.assert_called_once_with(policy, paraphrase)
        self.assertEqual(claim["verdict"], "unsupported")
        self.assertTrue(claim["needs_review"])

    def test_setup_and_limit(self):
        with self.assertRaises(ValueError):
            Reviewer(DATA / "missing")
        reviewer = Reviewer.__new__(Reviewer)
        reviewer.limit = 20
        reviewer.tokenize = Mock(return_value={"input_ids": SimpleNamespace(shape=(1, 30))})
        self.assertEqual(reviewer("A", "B")["reason"], "pair_too_long")
