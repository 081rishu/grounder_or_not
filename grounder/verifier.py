from .compiler import candidates, compile_document, validate
from .parser import extract


def decide(tree, claim):
    rows, near = candidates(tree, claim)
    result = dict(id=claim["id"], text=claim["text"], verdict="unsupported",
                  reason="no_evidence", needs_review=False, evidence=[])
    if claim["parse"] == "partial":
        return dict(result, needs_review=True, reason="unparsed_claim", candidates=near)
    support, conflict, uncertain = [], [], []
    for rule in rows:
        if rule["parse"] == "partial":
            if claim["subject"] in rule["text"].casefold():
                uncertain.append(rule)
            continue
        if rule["subject"] != claim["subject"] or rule["predicate"] != claim["predicate"]:
            continue
        v, w = rule["value"], claim["value"]
        if rule["scope"] != claim["scope"] or any(v.get(k) != w.get(k) for k in ("unit", "anchor")):
            uncertain.append(rule)
        elif v.get("field") == w.get("field") == "lead_time" and v["op"] == "gte":
            if w["value"] >= v["value"]:
                support.append(rule)
            else:
                uncertain.append(rule)
        elif v == w:
            if rule["polarity"] == claim["polarity"] and rule["modality"] == claim["modality"]:
                support.append(rule)
            elif "necessary" not in (rule["modality"], claim["modality"]):
                conflict.append(rule)
        elif claim["predicate"] == "maximum":
            conflict.append(rule)
        else:
            uncertain.append(rule)
    partial = [r for r in uncertain if r["parse"] == "partial"]
    evidence = support + conflict + partial
    if partial or (support and conflict):
        result.update(reason="conflicting_rules", needs_review=True)
    elif support:
        result.update(verdict="supported", reason="matching_rule")
    elif conflict:
        result.update(verdict="contradicted", reason="polarity_conflict")
        if claim["predicate"] == "maximum":
            result.update(reason="maximum_conflict", detail=dict(
                expected=conflict[0]["value"]["value"], observed=claim["value"]["value"]))
    elif uncertain:
        result.update(reason="scope_mismatch", needs_review=True)
    if not evidence:
        result["candidates"] = near
    result["evidence"] = [dict(id=r["id"], quote=tree["reference"][slice(*r["span"])])
                          for r in rows if r in evidence]
    return result


def verify(tree, answer):
    validate(tree)
    claims = [decide(tree, c) for c in extract(answer, "C")]
    count = sum(c["verdict"] == "supported" for c in claims)
    summary = "empty" if not claims else "supported" if count == len(claims) else "mixed" if count else "unsupported"
    return dict(summary=summary, claims=claims)


def check(reference, answer):
    return verify(compile_document(reference), answer)
