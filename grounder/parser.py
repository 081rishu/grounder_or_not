"""Small English grammar shared by policy and claim extraction."""
import re
from functools import cache

import spacy

ALIASES = {"reimbursement": "refund", "at most": "up to"}
AMOUNT = r"(?P<num>\d+) (?P<unit>(?:business |calendar )?days?|weeks?|months?) from (?P<anchor>.+?)"
MAXIMUMS = [
    rf"the maximum (?P<prop>.+?) for (?P<group>.+?) is {AMOUNT}",
    rf"the maximum (?P<prop>.+?) is {AMOUNT} for (?P<group>.+)",
]


@cache
def pipeline():
    return spacy.load("en_core_web_sm", disable=["ner"])


def normalize(text):
    text = " ".join(text.casefold().strip(" .!?").split())
    for source, target in ALIASES.items():
        text = re.sub(rf"\b{source}\b", target, text)
    return text


def words(text):
    return set(re.findall(r"[a-z]+", normalize(text))) - pipeline().Defaults.stop_words


def group_scope(group):
    def leaf(name):
        return dict(op="eq", field="group", value=name)

    parts = group.split(" or ")
    if len(parts) == 1:
        return leaf(group)
    noun = parts[-1].split()[-1]
    names = [p if " " in p else f"{p} {noun}" for p in parts]
    return dict(op="or", children=[leaf(p) for p in sorted(set(names))])


def parse(text):
    s = normalize(text)

    def fact(subject, predicate, value, scope=None, polarity=True, modality="assertion"):
        if isinstance(value, str):
            value = dict(op="eq", field=predicate, value=value)
        return dict(subject=subject, predicate=predicate, value=value, scope=scope,
                    polarity=polarity, modality=modality, parse="complete")

    partial = dict(parse="partial")
    if re.search(r"\b(unless|except|it|they|them|this|and|but)\b", s) or s.count("not ") > 1:
        return partial
    for pattern in MAXIMUMS:
        m = re.fullmatch(pattern, s)
        if m and not re.search(r"\b(if|only|or|not|for)\b", m["anchor"]):
            value = dict(op="eq", field="maximum", value=int(m["num"]),
                         unit=m["unit"].rstrip("s"), anchor=m["anchor"])
            return fact(m["prop"], "maximum", value, group_scope(m["group"]))
    if s.startswith("the maximum"):
        return partial
    m = re.fullmatch(r"if (.+?), (.+?) can choose (.+) or (.+)", s)
    if m:
        return fact(m[2], "choose", dict(op="or", field="choice", value=sorted([m[3], m[4]])),
                    dict(op="eq", field="if", value=m[1]), modality="permission")
    m = re.fullmatch(r"(.+?) (?:may|can) (.+?) (up to )?(\d+) hours before (.+)", s)
    if m:
        value = dict(op="gte" if m[3] else "eq", field="advance notice",
                     value=int(m[4]), unit="hour", anchor=m[5])
        return fact(m[1], m[2].removesuffix(" to another person"), value, modality="permission")
    if re.search(r"\b(or|when|until)\b|\d", s):
        return partial
    m = re.fullmatch(r"(.+?) must (not )?(\w+) (.+)", s)
    if m and " if " not in s:
        return fact(m[1], m[3], m[4], modality="prohibition" if m[2] else "obligation")
    m = re.fullmatch(r"(.+?) (?:is|are) (not )?(.+?) only if (.+)", s)
    if m:
        return fact(m[1], "has property", m[3], dict(op="eq", field="only if", value=m[4]), not m[2])
    m = re.fullmatch(r"(.+?) (?:is|are) (\w+) by (.+)", s)
    if m:
        verb = next((t for t in pipeline()(s) if t.text == m[2] and t.tag_ == "VBN"), None)
        if verb:
            return fact(m[3], verb.lemma_, m[1])
    m = re.fullmatch(r"(.+?) (?:is|are) (not )?(.+)", s)
    if m and " if " not in s:
        return fact(m[1], "has property", m[3], polarity=not m[2])
    # Normalize simple active and by-agent passive clauses.
    doc = pipeline()(s)
    root = next((t for t in doc if t.dep_ == "ROOT"), None)
    if root and root.pos_ == "VERB" and all(c.dep_ in {"nsubj", "dobj"} for c in root.children):
        roles = {chunk.root.dep_: chunk.text for chunk in doc.noun_chunks if chunk.root.head == root}
        if set(roles) == {"nsubj", "dobj"} and s == f"{roles['nsubj']} {root.text} {roles['dobj']}":
            return fact(roles["nsubj"], root.lemma_, roles["dobj"])
    return partial


def clauses(text):
    parts = re.split(r",?\s+(?:and|but)\s+", text, flags=re.I)
    if len(parts) == 1:
        return parts
    # Recover the omitted complement in "X is included in Y, but Z is not included."
    complement = re.search(r" included (in .+)$", parts[0], re.I)
    if complement and len(parts) == 2 and re.search(r" is not included[.]?$", parts[1], re.I):
        parts[1] = parts[1].rstrip(".") + " " + complement[1]
    prefix = re.match(r"the maximum .+? is ", parts[0], re.I)
    for i in range(1, len(parts)):
        if prefix and re.match(r"\d+ ", parts[i]):
            parts[i] = prefix[0] + parts[i]
    if all(parse(p)["parse"] == "complete" for p in parts):
        return parts
    return [text]


def extract(text, mode):
    records = []
    for line in re.finditer(r"[^\n]+", text):
        for sentence in pipeline()(line[0]).sents:
            raw = sentence.text.strip()
            if not raw:
                continue
            start = line.start() + sentence.start_char + sentence.text.index(raw)
            for clause in clauses(raw):
                prefix = "R" if mode == "document" else "C"
                records.append(dict(id=f"{prefix}{len(records)+1}", text=clause,
                                    span=[start, start+len(raw)], **parse(clause)))
    return records
