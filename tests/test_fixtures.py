"""Validate the example data independently of the future checker."""

import json
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
        cls.cases.extend(json.loads((DATA / "general_cases.json").read_text(encoding="utf-8")))

    def test_references_and_evidence(self):
        ids = [case["id"] for case in self.cases]
        self.assertEqual(len(ids), len(set(ids)))
        for case in self.cases:
            with self.subTest(case=case["id"]):
                text = (DATA / case["reference"]).read_text(encoding="utf-8")
                lines = text.splitlines()
                self.assertTrue(case["answer"].strip())
                self.assertTrue(case["claims"])
                for claim in case["claims"]:
                    self.assertIn(claim["verdict"], {"supported", "unsupported", "contradicted"})
                    line = claim["evidence_line"]
                    if line is None:
                        self.assertEqual(claim["verdict"], "unsupported")
                    else:
                        self.assertIn(line, range(1, len(lines) + 1))
                        self.assertTrue(lines[line - 1].strip())

    def test_summaries(self):
        self.assertEqual(
            {case["summary"] for case in self.cases},
            {"supported", "unsupported", "mixed"},
        )
        for case in self.cases:
            with self.subTest(case=case["id"]):
                flags = [c["verdict"] == "supported" for c in case["claims"]]
                expected = "supported" if all(flags) else "mixed" if any(flags) else "unsupported"
                self.assertEqual(case["summary"], expected)
