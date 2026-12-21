"""Shared behavioral tests for any solution exposing the grounder API."""

import json
import unittest
from pathlib import Path

import grounder

DATA = Path(__file__).resolve().parents[1] / "data"


@unittest.skipUnless(hasattr(grounder, "verify"), "The scaffold has no checker")
class GeneralPolicyTests(unittest.TestCase):
    def test_general_cases(self):
        policies = {}
        for case in json.loads((DATA / "general_cases.json").read_text(encoding="utf-8")):
            with self.subTest(case=case["id"]):
                path = DATA / case["reference"]
                if path not in policies:
                    policies[path] = grounder.compile_document(path.read_text(encoding="utf-8"))
                result = grounder.verify(policies[path], case["answer"])
                self.assertEqual(
                    [claim["verdict"] for claim in result["claims"]],
                    [claim["verdict"] for claim in case["claims"]],
                )
                self.assertEqual(result["summary"], case["summary"])
