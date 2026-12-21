# Grounder 3 — semantic retrieval and explicit rules

Use Python 3.12. Install the dependencies once and download the MiniLM encoder into the ignored environment. Checks run locally.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export GROUNDER_MODEL="$PWD/.venv/mini"
hf download sentence-transformers/all-MiniLM-L6-v2 --revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 --local-dir "$GROUNDER_MODEL" --include '*.json' '*.txt' 'model.safetensors'
echo 'Return shipping is free.' > /tmp/grounder-answer.txt
python -m grounder check data/refunds.txt /tmp/grounder-answer.txt
python -m grounder compile data/refunds.txt -o policy.json
python -m grounder verify policy.json /tmp/grounder-answer.txt
python -m unittest discover -s tests -v
```

Alternatively call `grounder.check(reference_text, answer_text)`. Keep GROUNDER_MODEL set in each shell. The JSON artifact records a digest of the actual model files and includes the full policy. Regenerate it after changing the model or document.

spaCy segments English text and identifies simple subject, verb and object roles. Patterns extract maximums, properties and obligations. Each rule retains its group and evidence span. The top three embedding neighbors supplement exact lookup. Only compatible structured fields can establish support or contradiction. Unknown constructions go to review. The example above contradicts the fourth refund rule.

The tests use the real models plus a controlled vector ranking. Nested exceptions and mixed time units still need more grammar rules. I would next extend temporal comparisons and evaluate retrieval on a larger paraphrase set.

In a single retrieval smoke test with four distractors (parking, coffee, music and travel), “Can I get my money back?” ranked “Customers can request a refund” first. The exact subject and predicate lookup returned no candidates for the unresolved question. This measures retrieval only.
