# Grounder — dependency parsing and policy rules

Use Python 3.11 or 3.12 in a virtual environment. Install once with
`python -m pip install -r requirements.txt`. All checks then run locally.

```sh
echo 'Return shipping is free.' > answer.txt
python -m grounder check data/refunds.txt answer.txt
python -m grounder compile data/refunds.txt -o policy.json
python -m grounder verify policy.json answer.txt
python -m unittest discover -s tests -v
```

The sample contradicts the policy. Each claim includes a verdict, reason, review flag and literal evidence where available. The API exposes check(reference, answer), compile_document(reference) and verify(tree, answer). Recompile when the reference changes. Load only trusted local JSON artifacts.

spaCy finds sentence boundaries, subjects, objects, active/passive roles and coordinated claims. Explicit templates handle scoped maximums, properties, requirements and simple implications. The verifier checks scope before values. Missing evidence yields unsupported, while ambiguous parses and conflicting evidence also request review.

The tests exercise the labeled examples, passive voice, JSON round trips and conflicts. Coverage is limited to short English clauses. The transfer pattern interprets “up to 48 hours before” as a minimum lead time. Nested exceptions and paraphrases can still be missed. I would next expand held-out tests for shared modifiers and nested conditions before adding more rules.
