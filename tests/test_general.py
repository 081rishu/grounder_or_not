"""Check generalization to additional answers for the same policies."""

import json
import unittest
from pathlib import Path

import grounder

from tests.case_report import check_cases

DATA = Path(__file__).resolve().parents[1] / "data"


class GeneralPolicyTests(unittest.TestCase):
    def test_general_cases(self):
        policies = {}

        def run(case):
            path = DATA / case["reference"]
            if path not in policies:
                policies[path] = grounder.compile_document(path.read_text(encoding="utf-8"))
            tree = policies[path]
            return tree["reference"], grounder.verify(tree, case["answer"])

        cases = json.loads((DATA / "general_cases.json").read_text(encoding="utf-8"))
        check_cases(self, cases, run)
