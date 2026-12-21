"""Show the labeled policy passage separately from evidence the checker found."""

import sys
from itertools import zip_longest


REASONS = {
    "matching_rule": "the policy backs this claim",
    "no_evidence": "no matching rule found",
    "unparsed_claim": "the checker could not interpret this claim",
    "scope_mismatch": "the conditions, units or dates differ",
    "polarity_conflict": "the policy says the opposite",
    "conflicting_rules": "the policy rules conflict or are incomplete",
}


def case_report(case, reference, result):
    policy = reference.splitlines()
    lines = [f"{case['id']}  |  data/{case['reference']}", f"  Answer: {case['answer']}"]
    errors = []
    pairs = zip_longest(case["claims"], result["claims"], fillvalue={})
    for i, (expected, actual) in enumerate(pairs, 1):
        want = expected.get("verdict", "no extra claim")
        got = actual.get("verdict", "missing claim")
        lines.append(f"  Claim {i}: {actual.get('text', '(not extracted)')}")
        number = expected.get("evidence_line")
        if number:
            lines.append(f"    Policy line {number}: {policy[number - 1]}")
        elif expected:
            lines.append("    Policy: no relevant passage")
        quotes = [item["quote"] for item in actual.get("evidence", [])]
        if number and quotes == [policy[number - 1]]:
            lines.append(f"    Checker cited line {number}")
        else:
            lines.append("    Checker cited: " + (" | ".join(quotes) or "no passage"))
        if any(quote not in reference for quote in quotes):
            errors.append(f"Claim {i} cites text outside the policy")
        if want != got:
            errors.append(f"Claim {i} expected {want}, got {got}")
        code = actual.get("reason", "")
        reason = REASONS.get(code, code.replace("_", " "))
        if detail := actual.get("detail"):
            reason = f"policy maximum {detail['expected']}, answer says {detail['observed']}"
        if actual.get("needs_review"):
            reason += " (review needed)"
        lines.append(f"    Expected {want} | Got {got} | {reason}".rstrip(" |"))

    if case["summary"] != result["summary"]:
        errors.append(f"Expected summary {case['summary']}, got {result['summary']}")
    status = "FAIL" if errors else "PASS"
    lines.append(f"  {status}  |  Summary expected {case['summary']}, got {result['summary']}")
    return "\n".join(lines), errors


def check_cases(test, cases, run):
    verbose = "-v" in sys.argv or "--verbose" in sys.argv
    passed = 0
    for case in cases:
        with test.subTest(case=case["id"]):
            reference, result = run(case)
            report, errors = case_report(case, reference, result)
            if verbose:
                print("\n" + report, file=sys.stderr)
            if errors:
                test.fail("\n" + report + "\n" + "\n".join(errors))
            passed += 1
    if verbose:
        print(f"\n{passed}/{len(cases)} answers passed", file=sys.stderr)
