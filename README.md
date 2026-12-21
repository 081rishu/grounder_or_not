# Grounder or Not · solution 4

Check AI claims against an English policy. spaCy provides sentence boundaries, noun chunks and dependency analysis. Explicit rules handle scoped maximums, properties, obligations and selected conditional statements. A local entailment classifier can suggest interpretations when the rules lack evidence. Its advice never changes the verdict.

## Run

Use Python 3.11 or 3.12 in a virtual environment. Install once with `python3 -m pip install -r requirements.txt`. Run all fixture and checker tests with one command.

```sh
python3 -m unittest discover -s tests -v
```

Pass UTF-8 files to the CLI. For repeated checks save a policy and verify against the saved JSON.

```sh
echo 'Return shipping is free.' > /tmp/answer.txt
python3 -m grounder check data/refunds.txt /tmp/answer.txt
python3 -m grounder compile data/refunds.txt -o policy.json
python3 -m grounder verify policy.json /tmp/answer.txt
```

The example returns a contradicted claim citing the original shipping sentence. The overall summary counts only supported claims. Unsupported claims with needs_review set may reflect limited parsing or ambiguity. Inspect the rule IDs and quotes before acting on a verdict.

## Optional local review

Install and download the pinned model once. Keep the weights outside Git.

```sh
python3 -m pip install torch==2.8.0 transformers==4.57.3 sentencepiece
export GROUNDER_NLI_DIR="$HOME/.cache/grounder-nli"
hf download cross-encoder/nli-deberta-v3-small --revision fa2804872c3b4bd748f38c0185cc85775361e735 --local-dir "$GROUNDER_NLI_DIR" --include '*.json' 'model.safetensors' 'spm.model'
echo 'The deadline for unopened items is a fortnight.' > /tmp/answer.txt
python3 -m grounder check data/refunds.txt /tmp/answer.txt --nli
```

Use only the specified revision. The advisor reports that revision and expects its explicit label mapping. It scores up to three overlapping passages and skips overlong pairs. Scores are uncalibrated. Review suggestions are cached within the process.

## Limits

The grammar handles selected constructions in [the examples](data/README.md). It assumes “up to N hours before” denotes a latest cutoff and “to another person” is implicit in a transfer. Mixed nested conditions and arbitrary paraphrases can fail. I would next test more unseen policies with ambiguous modifier scope and add explicit parsing of exceptions.
