from .compiler import compile_document
from .parser import extract


def compare(c, r):
    if c["scope"] != r["scope"]:
        return "scope_mismatch"
    if c["value"] == r["value"]:
        if c["polarity"] != r["polarity"] or c["modality"] != r["modality"]:
            return "polarity_conflict"
        return "matching_rule"
    if r["value"]["op"] == "gte" and c["value"].get("anchor") == r["value"]["anchor"]:
        if c["value"]["value"] >= r["value"]["value"]:
            return "matching_rule"
    if c["predicate"] == "maximum":
        if all(c["value"][k] == r["value"][k] for k in ("unit", "anchor")):
            return "maximum_conflict"
        return "scope_mismatch"
    return "no_evidence"


def evaluate(tree, c, rules):
    def result(verdict, reason, evidence=(), review=False):
        quotes = []
        for r in evidence:
            start, end = r["span"]
            quotes.append(dict(id=r["id"], quote=tree["reference"][start:end]))
        out = dict(id=c["id"], text=c["text"], verdict=verdict, reason=reason,
                   needs_review=review, evidence=quotes)
        if reason == "maximum_conflict":
            out["detail"] = dict(expected=evidence[0]["value"]["value"],
                                 observed=c["value"]["value"])
        return out

    if c["parse"] == "partial":
        return result("unsupported", "unparsed_claim", review=True)
    candidates = [rules[i] for i in tree["index"].get(c["subject"], [])
                  if rules[i]["subject"] == c["subject"] and rules[i]["predicate"] == c["predicate"]]
    groups = {}
    for r in candidates:
        groups.setdefault(compare(c, r), []).append(r)
    gaps = [r for r in tree["uncovered"] if c["subject"] in r["text"].casefold() and ("unless" in r["text"].casefold() or c["predicate"] in r["text"].casefold())]
    if gaps:
        return result("unsupported", "partial_reference", candidates + gaps, True)
    conflicts = [k for k in groups if k.endswith("_conflict")]
    if conflicts and "matching_rule" in groups:
        return result("unsupported", "conflicting_rules", candidates, True)
    if conflicts:
        key = conflicts[0]
        return result("contradicted", key, groups[key])
    if "matching_rule" in groups:
        return result("supported", "matching_rule", groups["matching_rule"])
    if "scope_mismatch" in groups:
        return result("unsupported", "scope_mismatch", candidates, True)
    return result("unsupported", "no_evidence")


def verify(tree, answer):
    rules = {r["id"]: r for r in tree["rules"]}
    claims = [evaluate(tree, c, rules) for c in extract(answer, "answer")]
    count = sum(c["verdict"] == "supported" for c in claims)
    summary = "empty" if not claims else "unsupported"
    if count:
        summary = "supported" if count == len(claims) else "mixed"
    return dict(summary=summary, claims=claims)


def check(reference, answer):
    return verify(compile_document(reference), answer)
