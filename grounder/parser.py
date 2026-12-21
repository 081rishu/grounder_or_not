import re
from functools import lru_cache

import spacy

ALIASES = {"reimbursement": "refund", "at most": "up to"}


@lru_cache
def pipeline():
    return spacy.load("en_core_web_sm", disable=["ner"])


def normalize(text):
    text = " ".join(text.casefold().strip(" .!?\n").split())
    for key, value in ALIASES.items():
        text = re.sub(rf"\b{key}\b", value, text)
    return text


def clauses(sent):
    """Keep shared alternatives together. Reconstruct repeated maximum tails."""
    text = sent.text.strip()
    prefix = re.match(r"(the maximum .+? is )(?=\d)", text, re.I)
    if prefix:
        tails = re.split(r" and (?=\d+ .*? for )", text[prefix.end():], flags=re.I)
        if len(tails) > 1:
            for tail in tails:
                yield prefix[1] + tail
            return
    for token in sent:
        if token.lower_ not in ("and", "but"):
            continue
        left = sent[:token.i - sent.start]
        right = sent[token.i - sent.start + 1:]
        if all(any(t.dep_.startswith("nsubj") for t in side) or
               any(t.lower_ in ("is", "are", "must") for t in side)
               for side in (left, right)) and not re.search(r"\b(if|unless)\b", text, re.I):
            yield left.text.rstrip(" ,")
            shared = re.search(r" included (in .+)$", left.text.rstrip(" ,"), re.I)
            if shared and re.search(r" included[.!?]?$", right.text.strip(), re.I):
                yield right.text.strip().rstrip(".!?") + " " + shared[1]
            else:
                yield from clauses(right)
            return
    yield text


def group(name):
    if " or " in name:
        a, b = name.split(" or ", 1)
        if " " not in a and " " in b:
            a += " " + b.rsplit(" ", 1)[1]
        return dict(op="or", children=[group(x) for x in sorted(set([a, b]))])
    return dict(op="eq", field="group", value=name)


def parse(text):
    s = normalize(text)
    partial = dict(parse="partial")
    if re.search(r"\b(unless|except|it|they|this|he|she|not not|but|and)\b", s):
        return partial

    def rule(subject, predicate, value, scope=None, polarity=True, modality="assertion"):
        return dict(parse="complete", subject=subject, predicate=predicate,
                    value=dict(op="eq", field=predicate, value=value),
                    scope=scope, polarity=polarity, modality=modality)

    if s.startswith("the maximum "):
        quantity = r"(\d+) ((?:(?:business|calendar) )?(?:days?|months?|weeks?)) from ([\w-]+)"
        m = re.fullmatch(r"the maximum (.+?) for (.+?) is " + quantity, s)
        if m:
            prop, name, n, unit, anchor = m.groups()
        else:
            m = re.fullmatch(r"the maximum (.+?) is " + quantity + r" for (.+)", s)
            if not m:
                return partial
            prop, n, unit, anchor, name = m.groups()
        result = rule(prop, "maximum", int(n), group(name))
        result["value"].update(unit=unit.rstrip("s"), anchor=anchor)
        return result

    if " only if " in s:
        statement, condition = s.split(" only if ", 1)
        return rule(statement, "requires", condition)
    if s.startswith("if ") and ", " in s:
        condition, statement = s[3:].split(", ", 1)
        return rule(condition, "implies", statement)
    if re.search(r"\b(if|or)\b", s):
        return partial

    m = re.fullmatch(r"(.+?) (?:may|can) (.+?)(?: to another person)? (up to )?(\d+) hours? before (.+)", s)
    if m:
        actor, action, bound, n, event = m.groups()
        result = rule(actor, action, int(n), modality="permission")
        result["value"].update(op="gte" if bound else "eq", unit="hour", anchor=event)
        return result

    doc = pipeline()(s)
    root = doc[:].root
    subject = next((t for t in root.children if t.dep_.startswith("nsubj")), None)
    m = re.fullmatch(r"(.+?) must (not )?(\w+) (.+)", s)
    if m:
        return rule(m[1], m[3], m[4], modality="prohibition" if m[2] else "obligation")
    if subject is not None and subject.dep_ == "nsubjpass":
        agents = [c for c in root.children if c.dep_ == "agent"]
        if agents and agents[0].right_edge.i == len(doc)-1:
            return rule(doc[agents[0].i+1:].text, root.lemma_,
                        doc[subject.left_edge.i:subject.right_edge.i+1].text,
                        polarity=not any(t.dep_ == "neg" for t in doc))
    m = re.fullmatch(r"(.+?) (?:is|are) (not )?([^0-9]+)", s)
    if m:
        return rule(m[1], "has property", m[3], polarity=not m[2])
    obj = next((t for t in root.children if t.dep_ == "dobj"), None)
    if subject is not None and obj is not None and root.pos_ == "VERB":
        if any(t.dep_ in ("aux", "advcl", "advmod") for t in doc):
            return partial
        return rule(doc[subject.left_edge.i:subject.right_edge.i+1].text,
                    root.lemma_, doc[root.i+1:].text,
                    polarity=not any(t.dep_ == "neg" for t in doc))
    return partial


def extract(text, mode):
    records = []
    prefix = "R" if mode == "document" else "C"
    for sent in pipeline()(text).sents:
        if sent.text.strip():
            for clause in clauses(sent):
                records.append(dict(id=f"{prefix}{len(records)+1}", text=clause,
                                    span=[sent.start_char, sent.start_char + len(sent.text.rstrip())], **parse(clause)))
    return records
