# Policy test data

Each UTF-8 text file is an independent, fictional reference. Pass its full contents and one answer from [cases.json](cases.json) to the checker. Start with refunds, then try library loans to check that the same logic works outside retail. Workshop bookings exercise harder cases including exceptions to simple keyword matching, alternatives and time limits.

Each case names its reference relative to this folder. Compare the summary and ordered claim verdicts. Evidence lines are one-based, with null for no related passage. For unsupported claims a cited line identifies the relevant passage that falls short of proving the claim. A summary of unsupported means no claim was supported, including when every claim was contradicted.

These are human judgments. A limited parser may flag a case for review. In particular, a confirmed booking is necessary for entry but does not guarantee it. A possible voucher is not a promise. A transfer 72 hours before the workshop falls before the 48-hour cutoff.

Once the checker exposes the proposed Python API, run this from the repository root.

```python
import json
from pathlib import Path
from grounder import check

data = Path("data")
for case in json.loads((data / "cases.json").read_text(encoding="utf-8")):
    reference = (data / case["reference"]).read_text(encoding="utf-8")
    result = check(reference, case["answer"])
    assert result["summary"] == case["summary"], case["id"]
    assert [c["verdict"] for c in result["claims"]] == [
        c["verdict"] for c in case["claims"]
    ], case["id"]
```

## Generalization cases

[general_cases.json](general_cases.json) adds nine answers to the existing policies. Keep these separate from the original 17 development cases. They cover paraphrases, changed limits, missing prices, coordinated claims and conditional permissions. For example, offering home delivery does not establish that delivery is free.

The shared test checks ordered verdicts and the overall summary. Evidence lines are for manual review. On main, the fixture checks run and the behavioral test skips because the checker lives on the solution branches.

To run from main against a local branch without switching branches, use the branch's Python environment and model settings. Replace solution-2 with the branch to evaluate.

```sh
tests_dir="$PWD/tests"
snapshot=$(mktemp -d)
git archive solution-2 grounder | tar -x -C "$snapshot"
(cd "$snapshot" && python3 -m unittest discover -s "$tests_dir" -p test_general.py -v)
```
