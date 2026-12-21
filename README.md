# Grounder or Not

A Python project for checking which claims in an AI answer a reference policy supports. The planned checker will compile a policy into reusable rules and return a verdict and evidence for each claim.

## Current status

The repository contains design proposals, three fictional policies and 17 labeled answers covering 23 claims. The checker and CLI are still to be implemented.

## Run the fixture tests

From the repository root with Python 3.11 or newer, run

```sh
python3 -m unittest discover -s tests -v
```

The tests check the example data for valid evidence references and consistent summaries. They use the standard library, so no installation or virtual environment is needed.

## Project layout

- [grounder/](grounder/) is the Python package for the checker.
- [data/](data/README.md) contains the policies, sample answers and expected verdicts.
- [tests/](tests/) contains the automated fixture checks.
- [docs/](docs/) compares four designs. Start with [dependency parsing and explicit rules](docs/proposed_solution_1.md).

## First implementation milestone

Check the two refund windows in [refunds.txt](data/refunds.txt). A 30-day window applies to damaged items. The maximum for unopened items is 15 days. The checker should catch an answer that assigns 30 days to both groups, even though every number and item type appears in the policy.

The initial grammar will miss some paraphrases. Use the labeled examples to identify where synonym handling or sentence splitting needs improvement.
