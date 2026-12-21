from .compiler import compile_document
from .parser import extract


def compare(rule, claim):
    if rule["predicate"] != claim["predicate"]:
        return None
    a, b = rule["value"], claim["value"]
    if rule["scope"] != claim["scope"] or any(a.get(k) != b.get(k) for k in ("anchor", "unit")):
        return "scope_mismatch"
    if a != b:
        if claim["predicate"] == "maximum":
            return "maximum_conflict"
        if a["op"] == "gte" and b["value"] >= a["value"]:
            return "matching_rule"
        return None
    if rule["polarity"] != claim["polarity"] or rule["modality"] != claim["modality"]:
        return "polarity_conflict"
    return "matching_rule"


def evaluate(tree, claim):
    result = dict(id=claim["id"], text=claim["text"], verdict="unsupported",
                  needs_review=False, evidence=[], reason="no_evidence")
    if claim["parse"] == "partial":
        return dict(result, needs_review=True, reason="unparsed_claim")
    hits = {}
    candidates = tree["index"].get(claim["subject"], [])
    for rule in tree["rules"]:
        if rule["parse"] == "partial":
            if claim["subject"] in rule["text"].lower():
                hits.setdefault("partial", []).append(rule)
        elif rule["id"] in candidates and rule["subject"] == claim["subject"]:
            reason = compare(rule, claim)
            if reason:
                hits.setdefault(reason, []).append(rule)
    conflicts = {"maximum_conflict", "polarity_conflict"} & hits.keys()
    if "partial" in hits or (conflicts and "matching_rule" in hits):
        result.update(reason="conflicting_rules", needs_review=True)
        evidence = [r for group in hits.values() for r in group]
    elif "matching_rule" in hits:
        result.update(reason="matching_rule", verdict="supported")
        evidence = hits["matching_rule"]
    elif conflicts:
        reason = next(iter(conflicts))
        evidence = hits[reason]
        result.update(reason=reason, verdict="contradicted")
        if reason == "maximum_conflict":
            result["detail"] = dict(expected=evidence[0]["value"]["value"], observed=claim["value"]["value"])
    elif "scope_mismatch" in hits:
        result.update(reason="scope_mismatch", needs_review=True)
        evidence = hits["scope_mismatch"]
    else:
        return result
    for rule in sorted(evidence, key=lambda r: r["span"]):
        result["evidence"].append(dict(id=rule["id"], quote=tree["reference"][slice(*rule["span"])]))
    return result


def verify(tree, answer):
    claims = [evaluate(tree, c) for c in extract(answer, "answer")]
    supported = sum(c["verdict"] == "supported" for c in claims)
    summary = "empty" if not claims else "unsupported"
    if supported:
        summary = "supported" if supported == len(claims) else "mixed"
    return dict(summary=summary, claims=claims)


def check(reference, answer):
    return verify(compile_document(reference), answer)
