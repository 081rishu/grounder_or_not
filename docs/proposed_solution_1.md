# 1. Dependency parsing and explicit policy rules

## Problem statement

> A support team's AI assistant answers customers from a policy document. Sometimes it adds things the policy never says.
>
> Build a small checker: give it a reference document and an AI answer, and it says which parts of the answer the document supports and which it doesn't.

The assessment asks for a function or CLI, three original examples (supported, unsupported and mixed), and one or two automated tests. Aim for about an hour. Use Codex, make the project runnable with one command and explain one improvement in the README. Publish only your own code and examples in a public Git repository, with no secrets or employer data. No paid API is needed.

Contradictions, off-topic cases, omissions and a limitations note are optional. This design includes contradictions and review flags. Omission detection would require an explicit list of required facts or a customer question. It is outside this build.

## Design choice

**Recommended for the assignment.** Use a small English spaCy pipeline to identify grammatical relationships. Write the rules that turn those relationships into conditions and decide whether a claim follows. This is the closest fit to a reusable, editable policy tree.

## Compile the document once

1. Split the text into sentences. Store the original text, character offsets and document version. Keep page numbers when supplied.
2. Find each main predicate, its subject and object, and any attached modifiers. Map active and passive forms to the same roles when the agent is clear. This borrows the idea of extracting propositions from OpenIE and assigning roles from semantic role labeling.
3. Split coordinated propositions when their roles are clear. Preserve alternatives inside a condition. In “damaged or defective items qualify,” the two adjectives belong under one OR node.
4. Normalize lemmas, approved synonyms and units. Use dependency patterns and regular expressions for expressions such as “at most,” “only if” and “must not.” Preserve the original words for inspection.
5. Store one tree per rule in JSON. Index rule IDs by predicate and object. Keep the document hierarchy for citations so relevant rules can be retrieved across sections.

## Worked example

> R1. The maximum refund window for damaged items is 30 days from purchase.
> R2. The maximum refund window for unopened items is 15 days from purchase.

A generic representation of R1 could be

```text
RULE R1
  subject = refund window
  scope = EQ(item.condition, damaged)
  assertion = EQ(maximum, 30 days)
  anchor = purchase
  source = sentence 1
```

R2 has its own scope and maximum. Each rule binds its values together. A maximum of 30 days is an assertion about a limit. A particular request made on day 20 requires a different comparison.

## Verify each answer

Parse the answer with the same pipeline. For “The maximum reimbursement window is 30 days from purchase for damaged items and 30 days from purchase for unopened items,” carry the shared subject and predicate into the second claim. Accept “reimbursement” as a synonym of “refund” in this context.

| Claim | Evidence | Verdict |
|---|---|---|
| Damaged items have a 30-day maximum | R1 | Supported |
| Unopened items have a 30-day maximum | R2 | Contradicted, the maximum is 15 days |

Compare scope, roles, modality, polarity, units and time anchor before comparing values. Require evidence for every material part. Evaluate AND and OR within their rule. A failed permission condition alone leaves eligibility unknown. “Only damaged items qualify” establishes a necessary condition and cannot prove every damaged item qualifies.

Return the original claim span, verdict, evidence quote and reason. Use unsupported when no rule establishes a claim. Flag unresolved parses or conflicting evidence for review. If a shared condition cannot be attached confidently, keep the full clause and flag it.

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

## Candidate lookup and completion

Take the union of subject and predicate postings and rank exact matches first. Scan for the same property under other scopes to explain missing conditions. Evaluate all compatible rules even after a match. A shared keyword alone cannot authorize support.

For the hour-long version implement the two maximum forms and property assertions first, then the fixture tests and CLI. Add modality and implication handling once those pass. Check a passive construction and a coordinated maximum by inspecting the stored roles. Include installation, the one-command check, tests and one known failure in the README. No network access should be needed after setup.
