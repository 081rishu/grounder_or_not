# Grounder

Grounder checks an AI answer against a reference policy. It labels each claim supported, contradicted or unsupported and returns a reason, a review flag and any matching evidence.

## Quick start

Use Python 3.11 or 3.12 in a virtual environment. Install spaCy and its English model once with `python -m pip install -r requirements.txt`. Checks run locally.

Run a mixed example from the repository root.

```sh
python -c "from grounder import check; from pathlib import Path; print(check(Path('data/refunds.txt').read_text(), 'Refund tracking is available. Return shipping is free.'))"
```

The policy supports refund tracking and explicitly contradicts free return shipping. The overall result is `mixed`.

For your own answer, save it as a UTF-8 file and run the CLI. The first command checks it directly. The other two show how to reuse a compiled policy across answers.

```sh
python -m grounder check data/refunds.txt answer.txt
python -m grounder compile data/refunds.txt -o policy.json
python -m grounder verify policy.json answer.txt
```

Recompile when the reference changes. Load only trusted local JSON files.

## How it works

[The parser](grounder/parser.py) uses spaCy and English sentence patterns to extract claims. [The compiler](grounder/compiler.py) indexes policy rules and keeps their source spans. [The verifier](grounder/verifier.py) checks scope before comparing values. This keeps the 30-day refund window for damaged items separate from the 15-day window for unopened items.

An unsupported verdict can mean missing evidence or a sentence the parser could not interpret. Check `reason` and `needs_review` to tell them apart.

## Tests and limitations

Run the full suite with `python -m unittest discover -s tests -v`.

With `-v`, each case shows the answer, its individual claims, the labeled policy lines, and what the checker actually cited. **PASS** means the verdicts and summary matched the test labels. An invented claim correctly marked unsupported passes. Omit `-v` to show details only for failures.

The checker passes all 17 [original examples](data/cases.json) and 6 of 9 [additional examples](data/general_cases.json). The suite reports three failures. It misses a paraphrased receipt requirement, a claim permitting entry without a required booking, and one valid choice from a cancellation policy.

I would next improve how the parser represents requirements and alternatives, then test those rules on new policies.
