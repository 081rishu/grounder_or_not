import re

from .compiler import compile_document
from .parser import extract, words


def compare(rule, claim):
    if rule["scope"] != claim["scope"]:
        return "scope_mismatch"
    a, b = rule["value"], claim["value"]
    if a != b:
        if a["field"] == b["field"] == "advance notice":
            if a["anchor"] == b["anchor"] and a["op"] == "gte" and b["op"] == "eq":
                return "matching_rule" if b["value"] >= a["value"] else "scope_mismatch"
        if claim["predicate"] == "maximum":
            if (a["unit"], a["anchor"]) != (b["unit"], b["anchor"]):
                return "scope_mismatch"
            return "maximum_conflict"
        return "no_evidence"
    if rule["polarity"] != claim["polarity"]:
        return "polarity_conflict"
    if rule["modality"] != claim["modality"]:
        return ("polarity_conflict" if {rule["modality"], claim["modality"]} ==
                {"obligation", "prohibition"} else "scope_mismatch")
    return "matching_rule"


def decide(tree, claim, reviewer):
    def quote(r):
        return tree["reference"][slice(*r["span"])]

    out = dict(id=claim["id"], text=claim["text"], verdict="unsupported",
               reason="no_evidence", evidence=[], needs_review=False)
    scores = {}
    for word in words(claim["text"]):
        for rid in tree["index"].get(word, []):
            scores[rid] = scores.get(rid, 0) + 1
    related = [r for r in tree["rules"] if r["id"] in scores]
    matches, conflicts, uncertain = [], [], []
    complete = claim["parse"] == "complete"
    if complete:
        for r in tree["rules"]:
            if any(r.get(k) != claim[k] for k in ("subject", "predicate")):
                continue
            reason = compare(r, claim)
            if reason == "matching_rule":
                matches.append(r)
            elif reason.endswith("_conflict"):
                conflicts.append(r)
            elif reason == "scope_mismatch":
                uncertain.append(r)
    exceptions = [r for r in related if r["parse"] == "partial"
                  and re.search(r"\b(unless|except)\b", r["text"], re.I)]
    evidence = matches + conflicts + exceptions
    if exceptions or (matches and conflicts):
        out.update(reason="conflicting_rules", needs_review=True)
    elif matches:
        out.update(verdict="supported", reason="matching_rule")
    elif conflicts:
        reason = compare(conflicts[0], claim)
        out.update(verdict="contradicted", reason=reason)
        if reason == "maximum_conflict":
            out["detail"] = dict(expected=conflicts[0]["value"]["value"], observed=claim["value"]["value"])
    else:
        if uncertain:
            evidence = uncertain
            out.update(reason="scope_mismatch", needs_review=True)
        elif not complete:
            out.update(reason="unparsed_claim", needs_review=True)
        ambiguous = not complete and re.search(r"\b(and|or|but|unless|except)\b", claim["text"], re.I)
        if reviewer and related and not ambiguous and not uncertain:
            out.update(advisory=[], needs_review=True)
            for r in sorted(related, key=lambda r: -scores[r["id"]])[:3]:
                out["advisory"].append(dict(id=r["id"], **reviewer(quote(r), claim["text"])))
    out["evidence"] = [dict(id=r["id"], quote=quote(r)) for r in tree["rules"] if r in evidence]
    return out


def verify(tree, answer, reviewer=None):
    claims = [decide(tree, c, reviewer) for c in extract(answer, "answer")]
    count = sum(c["verdict"] == "supported" for c in claims)
    summary = "empty" if not claims else "supported" if count == len(claims) else "mixed" if count else "unsupported"
    return dict(summary=summary, claims=claims)


def check(reference, answer, reviewer=None):
    return verify(compile_document(reference), answer, reviewer)
