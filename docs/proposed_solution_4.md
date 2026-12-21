# 4. Rule trees with a local entailment model for unresolved claims

## Problem statement

> A support team's AI assistant answers customers from a policy document. Sometimes it adds things the policy never says.
>
> Build a small checker: give it a reference document and an AI answer, and it says which parts of the answer the document supports and which it doesn't.

The assessment asks for a function or CLI, three original examples (supported, unsupported and mixed), and one or two automated tests. Aim for about an hour. Use Codex, make the project runnable with one command and explain one improvement in the README. Publish only your own code and examples in a public Git repository, with no secrets or employer data. No paid API is needed.

Contradictions, off-topic cases, omissions and a limitations note are optional. This design includes contradictions and review flags. Omission detection would require an explicit list of required facts or a customer question. It is outside this build.

## Design choice

**Best when relevant evidence is easy to find but paraphrases remain difficult to verify.** Use a local natural language inference (NLI) model to review unresolved comparisons. Keep its output separate from the rule verdict so users can inspect disagreements.

## Compile the document once

Use a dependency parser and grammatical patterns to build one tree per assertion. Preserve subject, predicate, object, conditions, quantities and modality. Store source spans, including any exceptions that qualify the rule. Index the trees by canonical terms. Keep the original text because the model needs the wording and context.

## Verify an answer

1. Split coordinated claims while preserving shared conditions. Flag an ambiguous split for review.
2. Retrieve applicable evidence and check scope, polarity, units, numbers and explicit restrictions. A decisive rule result ends the check.
3. For an unresolved paraphrase with relevant evidence, give the model the source passage as the premise and the standalone claim as the hypothesis. Record entailment, contradiction or neutral as an advisory result.
4. Keep the rule verdict unresolved when important conditions are missing, evidence conflicts or the model is uncertain. A neutral prediction alone cannot establish that the entire document lacks evidence. Report unsupported if the document provides no relevant evidence after checking the available rules and passages.

## Worked example

> R1. The maximum refund window for damaged items is 30 days from purchase.
> R2. The maximum refund window for unopened items is 15 days from purchase.

```text
refund window
  R1  damaged items    maximum = 30 days from purchase
  R2  unopened items   maximum = 15 days from purchase
```

For “The maximum reimbursement window is 30 days from purchase for damaged items and 30 days from purchase for unopened items,” normalize the known alias and expand the shared predicate.

| Claim | Evidence | Rule verdict | Model needed |
|---|---|---|---|
| Damaged items have a 30-day maximum | R1 | Supported | No |
| Unopened items have a 30-day maximum | R2 | Contradicted, the maximum is 15 days | No |

For “The deadline to get your money back for unopened items is 15 days after purchase,” the rules might recognize the scope and number but miss the predicate. Pass R2 and the claim to the model. Show its suggestion beside the original evidence and explain which phrase the rules could not resolve.

## Implementation contract

These are proposed interfaces for a bounded English checker. The commands describe what to build. The smallest working slice handles explicit maximums, simple property statements and compound claims. Extend coverage only after the three core fixtures pass.

Use Python 3.11. Implement these functions in a package called `grounder` and re-export the public functions from `__init__.py`.

| File | Responsibility |
|---|---|
| parser.py | `extract(text, mode) -> list[Assertion]` in document or answer mode, preserving source order |
| compiler.py | `compile_document(reference: str) -> dict`, plus JSON save/load and lookup indexes |
| verifier.py | `verify(tree: dict, answer: str) -> dict` and `check(reference: str, answer: str) -> dict` which composes compile and verify |
| __main__.py | argparse commands, UTF-8 file I/O and JSON output |
| tests/test_checker.py | unittest fixtures and assertions below |

After dependency setup, run from the repository root.

```sh
python3 -m grounder check examples/policy.txt examples/mixed.txt
python3 -m grounder compile examples/policy.txt -o policy.json
python3 -m grounder verify policy.json examples/mixed.txt
python3 -m unittest discover -s tests -v
```

Print one JSON object to stdout. Exit 0 for completed checks regardless of verdict. Exit 2 with an actionable stderr message for invalid inputs, unreadable files, incompatible artifacts or missing required models. Reject blank documents. A blank answer returns an empty claims list and summary `empty`. Never silently discard an unparsed answer clause.

### Persistence and tree schema

Store the original reference and its SHA-256 over UTF-8 bytes, schema version 1, extraction configuration (including alias map and model versions), rules, uncovered spans and index. The following is one complete rule for the first example sentence. Offsets are zero-based Unicode character positions with an exclusive end.

```json
{
  "id": "R1",
  "span": [0, 69],
  "subject": "refund window",
  "predicate": "maximum",
  "polarity": true,
  "modality": "assertion",
  "scope": {"op": "eq", "field": "group", "value": "damaged items"},
  "value": {"op": "eq", "field": "maximum", "value": 30, "unit": "day", "anchor": "purchase"},
  "parse": "complete"
}
```

Use the same record for a claim with a C-prefixed ID and offsets into the answer. Number records in source order from 1. Shared spans are allowed for reconstructed clauses. Keep the original source slice and the expanded text separately. A scope is null for unrestricted assertions, a leaf as above, or an object with `op` equal to `and`, `or` or `not` and a `children` array. Require one child for NOT and at least two for AND/OR. Flatten identical nested operators, sort and deduplicate children for comparison. A property leaf uses a string value and omits unit and anchor.

Represent unrecognized clauses with `parse = partial`, span, raw text and any known fields. Keep partial document clauses as uncovered spans for review. Never use a partial parse as proof. Build postings from normalized subjects, predicates and content words to ordered rule IDs. Keep each condition attached to its own rule.

On load validate schema, spans, IDs, references, content digest and configuration. Rebuild from source if configuration changed. For this small project regenerate the tree on document changes. To support incremental edits later, reparse the changed section and dependent clauses, refresh offsets and rebuild indexes before atomically replacing the JSON file.

### Shared extraction rules

Preserve source offsets before normalizing. Trim whitespace, case-fold and match whole phrases longest first. Begin with an editable vocabulary mapping “reimbursement” to “refund” and “at most” to the upper-bound operator. Normalize singular and plural time units. Keep business days, calendar days and unspecified days distinct. Preserve negation, qualifiers and time anchors. Do not infer missing currencies, actors or dates.

Implement these forms in both modes. Bracketed names are slots. Require full clause coverage, including trailing modifiers.

| Form | Representation |
|---|---|
| The maximum [property] for [group] is [integer] [unit] from [event] | As in R1 |
| The maximum [property] is [integer] [unit] from [event] for [group] | Same fields, alternate order |
| [subject] is [not] [attribute] | Predicate “has property”, attribute as value, polarity from negation |
| [subject] must [not] [verb] [object] | Predicate is the base verb, object as value, modality obligation or prohibition |
| [subject] is [attribute] only if [condition] | Necessary condition, stored as an implication from the property to the condition |

For the last form, compare only equivalent implications in the first version. Never reverse “only if.” Support flat alternatives such as “damaged or defective items” by expanding the shared noun inside an OR scope. Hold mixed AND/OR, unresolved pronouns, double negatives and exceptions such as “unless” for review unless their complete scope is resolved. A plain property pattern must reject a leftover condition or quantity.

### Verification algorithm

1. Extract all answer clauses. Split independent assertions even if they share a sentence. Keep alternatives inside a scope. For an incomplete claim, return unsupported with review enabled and reason `unparsed_claim`.
2. Retrieve candidates using the strategy below. For a small document check every rule with the same canonical subject and predicate before deciding. Search uncovered spans for related terms. Flag a possible omitted exception for review if a related passage is partial.
3. Compare canonical scope trees, anchor and unit first. Require exact scope equivalence for this version. Missing or broader restrictions yield insufficient evidence. An OR that differs from the reference is unresolved. Do not combine leaves from unrelated rules.
4. Equal typed values with matching polarity and modality support the claim. Opposite polarity on the same property, obligation versus prohibition of the same action, or different explicit positive maximums in identical contexts conflict. Different ordinary attributes can coexist. Different upper bounds without an asserted maximum require separate reasoning and default to review. A missed match alone never proves contradiction.
5. Collect all applicable results. Simultaneous support and conflict, or a potentially relevant unparsed exception, returns unsupported with review and all relevant spans. Otherwise return supported for a proof, contradicted for an explicit conflict, or unsupported for missing evidence. Distinguish uncertain comparisons with `needs_review`. Include decisive evidence in source order, or an empty array when none exists.
6. Set summary to supported if every claim is supported, mixed if only some are supported, otherwise unsupported. Individual contradictions remain visible. No answer-level score is required.

### Output and executable acceptance criteria

Use the following fixture files. Join policy sentences with one space.

| File in examples/ | Contents |
|---|---|
| policy.txt | The maximum refund window for damaged items is 30 days from purchase. The maximum refund window for unopened items is 15 days from purchase. |
| supported.txt | The maximum reimbursement window for damaged items is 30 days from purchase. |
| unsupported.txt | Shipping is free. |
| mixed.txt | The maximum reimbursement window is 30 days from purchase for damaged items and 30 days from purchase for unopened items. |

Expected result for supported.txt

```json
{
  "summary": "supported",
  "claims": [{
    "id": "C1",
    "text": "The maximum reimbursement window for damaged items is 30 days from purchase.",
    "verdict": "supported",
    "reason": "matching_rule",
    "needs_review": false,
    "evidence": [{"id": "R1", "quote": "The maximum refund window for damaged items is 30 days from purchase."}]
  }]
}
```

Use stable reason codes such as `no_evidence`, `maximum_conflict`, `scope_mismatch`, `polarity_conflict` and `conflicting_rules`. Include the observed and expected amounts in a detail field for numerical conflicts.

- Test the three fixtures with subtests. Assert the supported result above, unsupported with no evidence for free shipping, and mixed with ordered verdicts supported (R1) and contradicted (R2, expected 15, observed 30). Check that the quote is a literal source slice.
- Round-trip the tree through JSON and compare results with direct checking. Change only the second maximum to 30, recompile and expect both claims supported. Reject stale caches.
- Regression cases include “Shipping is not free” against “Shipping is free”, contradictory maximums for the same group, an unresolved pronoun, an empty answer and an unseen domain such as “The maximum leave allowance for employees is 20 days from hiring.”

## Parser implementation

Create a virtual environment, install spaCy with `python3 -m pip install spacy` and install the English pipeline with `python3 -m spacy download en_core_web_sm`. Record tested versions and the model wheel in the dependency lock file. Load once per process. Use sentence boundaries, lemmas, dependencies and token offsets. Named entities can suggest quantity spans, but verify the number and unit against the source.

For each sentence walk the root and coordinated predicates. Inspect subjects, objects, complements and attached prepositions. Handle copular clauses by reading the complement of “is” or the governing adjective. Use noun chunks with their modifiers to fill the slots above. Resolve negation only on its governing predicate. For passive clauses map the by-agent to the actor when present. Leave an unknown actor unresolved. Match the explicit maximum patterns against the original text as a fallback when dependency attachments differ.

On “and” split when both sides have their own subjects and predicates. Also recognize a repeated tail of the form “[integer] [unit] from [event] for [group]” after a maximum clause. Copy only the maximum and property prefix. Assign each tail its own group. Reject unresolved coordination instead of treating the entire conjunction as one attribute. Store both the source sentence span and the reconstructed claim text.

## Entailment review implementation

Install transformers and torch alongside spaCy. Start with cross-encoder/nli-deberta-v3-small, save the tokenizer and classifier locally and pin the resolved revision. Provide an optional --nli flag to check and verify. Without it, use only the core dependencies. If explicitly enabled and unavailable, report a setup error.

Retrieve by subject and predicate postings, then rank remaining passages by count of shared normalized content words. For unsupported claims with unresolved wording, select up to three overlapping passages in source order for ties. Include the full sentence and attached conditions. Skip inference for decisive results, no overlap, conflicting rules or unresolved clause boundaries.

Load AutoTokenizer and AutoModelForSequenceClassification from the local directory. Call eval() and use torch.inference_mode(). Tokenize each pair as (premise, hypothesis) without truncation. Skip oversized pairs with a review reason. Apply softmax over the class dimension and map indices through config.id2label. Require an explicit verified mapping for generic labels. Never guess the label order.

Append an advisory list to the claim containing passage ID, predicted label, model revision and class probabilities per pair. Set needs_review to true. Preserve the deterministic verdict and summary even when the model predicts entailment. Do not treat softmax values as calibrated confidence. Cache by complete passage, expanded claim and model revision.

Inject a stub classifier in tests. Assert zero calls for the three core fixtures, a call with the source first for an unresolved synonym sharing “unopened items,” and an unchanged verdict after an entailment suggestion. Test a missing model and an oversized pair. Document the optional setup and one misleading model suggestion if observed. Keep real-model tests separate from the quick suite.
