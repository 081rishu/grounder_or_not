# Grounder

Grounder checks an AI support answer against a supplied policy, one claim at a time. It returns a verdict, an explanation and the original policy text when it finds evidence. It runs locally with Python and spaCy. No API key is required.

For example, a policy might allow **30 days for damaged items** and **15 days for unopened items**. An answer that promises 30 days for both uses a number that appears in the policy. Grounder checks which group the number belongs to.

## Try it

Use Python 3.11 or 3.12. From the repository root, install the dependencies and the English spaCy model once.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

Run this one-command example against the [refund policy](data/refunds.txt).

```sh
python -c "from pathlib import Path; from grounder import check; import json; print(json.dumps(check(Path('data/refunds.txt').read_text(), 'Refund tracking is available. Return shipping is free. Gift wrapping is free.'), indent=2))"
```

The overall result is `mixed`. Here is how to read the three claims.

| AI answer | Verdict | Evidence |
|---|---|---|
| Refund tracking is available. | Supported | Line 5 says “Refund tracking is available.” |
| Return shipping is free. | Contradicted | Line 4 says “Return shipping is not free.” |
| Gift wrapping is free. | Unsupported | The policy says nothing about gift wrapping. |

A contradiction requires an explicit conflict. An unsupported claim might be true elsewhere, but the checker could not establish it from this document.

## Check your own text

Save your reference and answer as UTF-8 text files. The CLI prints JSON.

```sh
python -m grounder check policy.txt answer.txt
```

If the policy stays the same across many answers, compile it once and reuse the saved rules. Recompile after editing the policy. The JSON includes the full reference, so keep it private and load only trusted files.

```sh
python -m grounder compile policy.txt -o policy.json
python -m grounder verify policy.json answer.txt
```

The Python API accepts strings directly.

```python
from grounder import check, compile_document, verify

policy = "Return shipping is not free. Refund tracking is available."
print(check(policy, "Return shipping is free."))

rules = compile_document(policy)
for answer in ["Refund tracking is available.", "Gift wrapping is free."]:
    print(verify(rules, answer))
```

## How the checker works

```mermaid
flowchart TD
    policy[Reference policy] -->|Parse and compile| rules[Indexed rules and source spans]
    saved[(Saved policy JSON)] -->|Load| rules
    answer[AI answer] -->|Parse and split| claims[Individual claims]
    claims --> parsed{Claim understood?}
    parsed -->|Yes| compare[Compare scope, values and negation]
    rules --> compare
    parsed -->|No| review[Flag for review]
    compare -->|Matching rule| supported[Supported]
    compare -->|Explicit contradiction| contradicted[Contradicted]
    compare -->|No evidence| unsupported[Unsupported]
    compare -->|Unclear scope or conflicting rules| review
    review --> unsupported
    supported --> report[Claim verdicts, reasons and evidence]
    contradicted --> report
    unsupported --> report
    report --> summary[Overall answer summary]
```

1. **Extract claims.** [The parser](grounder/parser.py) uses spaCy for sentence boundaries and grammatical roles. It splits some joined clauses, normalizes a small set of aliases such as “reimbursement” and “refund,” and recognizes patterns for maximums, requirements and negation.
2. **Keep related facts together.** [The compiler](grounder/compiler.py) stores a rule for each policy clause, indexes subjects and predicates, and records character offsets into the original text. Conditions stay attached to the rule they qualify.
3. **Compare like with like.** [The verifier](grounder/verifier.py) looks up the subject, checks the predicate, then compares the group, time unit and starting event before comparing values. Explicit rules determine the verdict. A matching keyword alone is insufficient.
4. **Show the evidence.** Each claim includes a reason code, a review flag and any matching rule IDs and quotes. The quotes come directly from the reference.

For example, the claim “The maximum refund window for unopened items is 30 days from purchase.” matches the subject and group in the second refund rule. The maximum differs, so the checker returns this claim record.

```json
{
  "id": "C1",
  "text": "The maximum refund window for unopened items is 30 days from purchase.",
  "verdict": "contradicted",
  "needs_review": false,
  "reason": "maximum_conflict",
  "detail": {"expected": 15, "observed": 30},
  "evidence": [
    {
      "id": "R2",
      "quote": "The maximum refund window for unopened items is 15 days from purchase."
    }
  ]
}
```

**When to review a result.** An unsupported claim with `no_evidence` has no matching rule. If `needs_review` is true, inspect the source. The checker may have failed to parse the sentence, found different conditions or encountered conflicting rules.

The answer summary is `supported` when every claim is supported, `mixed` when only some are supported, and `unsupported` when none are supported. A fully contradicted answer also falls into that last category. An answer with no extracted claims returns `empty`.

## Tests and known limitations

Run the full suite with the same environment used above.

```sh
python -m unittest discover -s tests -v
```

Verbose output shows each answer, the policy lines identified in the test data, the evidence the checker actually cited and the expected and actual verdicts. A passing case means the verdicts and summary matched the labels. See [the test data](data/README.md) for the labeling conventions.

| Test set | Cases passing | Coverage |
|---|---:|---|
| [Original examples](data/cases.json) | 17/17 | Refunds, library loans and workshop bookings |
| [Additional answers](data/general_cases.json) | 6/9 | New wording and combinations for the same three policies |

**The full suite currently exits with three failures.** These examples show where the English patterns fall short.

- `receipt-paraphrase` misses the equivalence between “Customers must provide a receipt” and “A receipt is required.”
- `entry-without-booking` misses the conflict between a required booking and permission to enter without one.
- `cancellation-choice` misses that a choice between a refund and another session supports the refund option alone.

These results measure a small set of hand-written examples. Even a sentence copied from a policy can go unrecognized if its structure falls outside the grammar. Grounder also does not judge whether the answer omitted required facts.

**What I would change next.** I would represent requirements and available choices explicitly, then test them on new policies. For example, a confirmed booking is necessary for entry. That alone does not guarantee admission.
