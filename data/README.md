# Policy test data

Each UTF-8 text file is an independent, fictional reference. Pass its full contents and one answer from [cases.json](cases.json) to the checker. Start with refunds, then try library loans to check that the same logic works outside retail. Workshop bookings exercise harder cases including exceptions to simple keyword matching, alternatives and time limits.

Each case names its reference relative to this folder. Compare the summary and ordered claim verdicts. Evidence lines are one-based, with null for no related passage. For unsupported claims a cited line identifies the relevant passage that falls short of proving the claim. A summary of unsupported means no claim was supported, including when every claim was contradicted.

These are human judgments. A limited parser may flag a case for review. In particular, a confirmed booking is necessary for entry but does not guarantee it. A possible voucher is not a promise. A transfer 72 hours before the workshop falls before the 48-hour cutoff.

[general_cases.json](general_cases.json) adds nine answers to the original 17. These cover paraphrases, changed limits, missing prices, coordinated claims and conditional permissions. For example, offering home delivery does not establish that delivery is free.

The tests compare claim verdicts in order and check each answer summary. Evidence line numbers are for manual review. See the [project README](../README.md#tests-and-limitations) for the full test command and known failures.
