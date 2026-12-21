"""Extract bounded, source-linked propositions."""
import re
from functools import lru_cache


@lru_cache(maxsize=1)
def pipeline():
    import spacy
    return spacy.load("en_core_web_sm")


ALIASES = {"reimbursement": "refund", "at most": "<="}
QUANTITY = r"(\d+) ((?:calendar |business )?days?|weeks?|months?) from ([a-z ]+?)"


def split(text):
    # Recover a shared prepositional complement after contrastive ellipsis.
    contrast = re.fullmatch(
        r"(.+? (?:is|are) (?:not )?(\w+)) (in .+?),? but (.+? (?:is|are) (?:not )?\2)[.!?]?",
        text, re.I)
    if contrast:
        left, _, complement, right = contrast.groups()
        return [left + " " + complement, right + " " + complement]
    prefix = re.match(r"the maximum .+? is ", text, re.I)
    if prefix:
        tails = re.split(r" and (?=\d+ )", text[prefix.end():], flags=re.I)
        if len(tails) > 1:
            return [prefix.group() + tail for tail in tails]
    return re.split(r"\s+(?:and|but)\s+(?=[\w -]+? (?:is|are|must) )", text, flags=re.I)


def group(name):
    if " or " in name:
        noun = name.split()[-1]
        parts = [p if p.endswith(" " + noun) else p + " " + noun for p in name.split(" or ")]
        return {"op": "or", "children": [group(p) for p in sorted(set(parts))]}
    return {"op": "eq", "field": "group", "value": name}


def parse(text):
    s = text.casefold().strip(" \t\n.,!?")
    for word, replacement in ALIASES.items():
        s = re.sub(r"\b" + word + r"\b", replacement, s)
    if re.search(r"\b(and|unless|except|they|it|but|never|however)\b", s):
        return {}
    base = dict(polarity=True, modality="assertion", scope=None)
    conditional = re.fullmatch(r"if ([^,]+), (.+?) (may|can) (\w+) (.+)", s)
    if conditional:
        condition, subject, _, predicate, choices = conditional.groups()
        base.update(subject=subject, predicate=predicate, modality="permission",
                    scope=dict(op="eq", field="condition", value=condition),
                    value=dict(op="or", children=sorted(set(choices.split(" or ")))))
        return base

    # A deadline N hours BEFORE an event requires at least N hours of lead time.
    timing = re.fullmatch(
        r"(.+?) (?:may|can) (.+?) (up to )?(\d+) (hours?|days?) before (.+)", s)
    if timing and not re.search(r"\b(only|not|if|or)\b", s):
        subject, action, cutoff, n, unit, event = timing.groups()
        action = action.removesuffix(" to another person")
        base.update(subject=subject, predicate=action, modality="permission",
                    value=dict(op="gte" if cutoff else "eq", field="lead_time",
                               value=int(n), unit=unit.rstrip("s"), anchor=event))
        return base

    front = re.fullmatch(r"the maximum (.+?) for (.+?) is " + QUANTITY, s)
    back = re.fullmatch(r"the maximum (.+?) is " + QUANTITY + r" for (.+)", s)
    if front or back:
        if front:
            subject, scope, n, unit, event = front.groups()
        else:
            subject, n, unit, event, scope = back.groups()
        base.update(subject=subject, predicate="maximum", scope=group(scope),
                    value=dict(op="eq", field="maximum", value=int(n),
                               unit=unit.rstrip("s"), anchor=event))
        return base
    if re.search(r"\d|\b(maximum|or|without)\b", s) or s.count("not ") > 1:
        return {}
    s, _, condition = s.partition(" only if ")
    if re.search(r"\b(if|when|only)\b", s):
        return {}
    if condition:
        base.update(scope=group(condition), modality="necessary")
    obligation = re.fullmatch(r"(.+?) must (not )?(\w+) (.+)", s)
    prop = re.fullmatch(r"(.+?) (?:is|are) (not )?(.+)", s)
    if obligation and not condition:
        subject, negative, predicate, value = obligation.groups()
        base.update(modality="prohibition" if negative else "obligation")
    elif prop and " by " not in s:
        subject, negative, value = prop.groups()
        predicate = "has property"
        base.update(polarity=not negative)
    else:
        doc = pipeline()(s)
        verb = next((t for t in doc if t.dep_ == "ROOT" and t.pos_ == "VERB"), None)
        if verb is None or any(t.dep_ in ("aux", "neg", "conj", "advcl") for t in doc):
            return {}
        roles = {child.dep_: child for child in verb.children}
        if set(roles) <= {"agent", "nsubjpass", "auxpass"} and "agent" in roles and "nsubjpass" in roles:
            roles = {"nsubj": next(roles["agent"].children, None), "dobj": roles["nsubjpass"]}
        if not roles.get("nsubj") or not roles.get("dobj"):
            return {}
        if set(roles) - {"nsubj", "dobj"}:
            return {}
        subject, value = (" ".join(t.text for t in roles[k].subtree) for k in ("nsubj", "dobj"))
        predicate = verb.lemma_
    return dict(base, subject=subject, predicate=predicate,
                value=dict(op="eq", field=predicate, value=value))


def extract(text, mode):
    rows = []
    for sentence in pipeline()(text).sents:
        if not sentence.text.strip():
            continue
        for clause in split(sentence.text.strip()):
            item = parse(clause)
            rows.append(dict(item, id=mode + str(len(rows)+1), text=clause,
                             span=[sentence.start_char, sentence.end_char],
                             parse="complete" if item else "partial"))
    return rows
