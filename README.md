# Grounder or Not · grammar edition

Check English answer claims against a policy with Python 3.11+ and the standard library. Run from the repository root.

```sh
echo 'Return shipping is free. Refund tracking is available.' | python3 -m grounder check data/refunds.txt /dev/stdin
python3 -m grounder compile data/refunds.txt -o policy.json
python3 -m grounder verify policy.json data/refunds.txt
python3 -m unittest discover -s tests -v
```

The first command returns mixed. The first claim contradicts the policy and the second is supported. JSON includes verbatim evidence and reason codes. Invalid files exit with status 2.

For repeated checks in Python use `tree = grounder.compile_document(reference)` once and call `grounder.verify(tree, answer)`. The CLI validates persisted JSON by rebuilding and comparing the tree on load. Regenerate after changing policy text or aliases.

## Coverage

The parser recognizes explicit maximum windows with a group and time anchor, simple properties and negation, obligations, only-if requirements, conditional choices and a limited hours-before permission pattern. It handles repeated maximum tails and independent clauses joined by “and”. Each rule keeps its original source span. Subject postings narrow the search before checking predicate, scope, polarity and values. Incompatible explicit maxima contradict. Missing evidence gives unsupported. A review flag signals incomplete parsing, scope differences or conflicting evidence.

See [the design](docs/proposed_solution_2.md) and [test data](data/README.md). Run the tests to compare ordered verdicts against all 17 cases.

## Limits

This is a restricted grammar. “You have a fortnight to file” is outside its vocabulary. Conditions with nested exceptions and pronoun references need review. The grammar assumes “up to 48 hours before” means at least 48 hours in advance. I would next expand unit conversion and test ambiguous deadlines against independent policies.
