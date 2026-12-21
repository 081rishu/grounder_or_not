"""A deliberately narrow grammar. Reject unmatched modifiers rather than deleting them."""
import re

ALIASES = {"reimbursement": "refund", "at most": "≤"}
TIME = r"(?P<n>[0-9]+) (?P<unit>(?:business |calendar )?days?|weeks?|months?) from (?P<event>.+)"
MAX = r"the maximum (?P<subject>.+?) "
GUARD = r"\b(it|its|they|them|this|that|unless|except|but|between|either|and|if|only|not|when|provided|may|must|is|are)\b"


def leaf(field, value, **kwargs):
    return dict(field=field, value=value, op="eq", **kwargs)


def parse(s):
    def rule(subject, predicate, value, scope=None, positive=True, modality="assertion"):
        fields = [subject, predicate, str(value["value"]), value.get("anchor", "")]
        if any(re.search(GUARD + r"|\bor\b", f) for f in fields):
            return None
        return dict(subject=subject.removeprefix("the "), predicate=predicate,
                    value=value, scope=scope, polarity=positive, modality=modality)

    if m := re.fullmatch(r"if ([a-z -]+), ([a-z -]+) can choose (.+?) or (.+)", s):
        choices = [leaf("choice", x) for x in sorted(m.groups()[2:])]
        return rule(m[2], "choose", dict(op="or", children=choices, value="choices"),
                    leaf("condition", m[1]), modality="permission")
    if m := re.fullmatch(r"(.+?) (may|can) (.+?) (up to )?(\d+) hours before (.+)", s):
        return rule(m[1], m[3].removesuffix(" to another person"), dict(field="hours before", value=int(m[5]),
                    op="gte" if m[4] else "eq", anchor=m[6]), modality="permission")
    if not re.fullmatch(r"[a-z0-9 -]+", s):
        return None
    if s.startswith("the maximum "):
        m = (re.fullmatch(MAX + r"for (?P<group>.+?) is " + TIME, s)
             or re.fullmatch(MAX + "is " + TIME + r" for (?P<group>.+)", s))
        if not m or re.search(GUARD, m["group"]) or " for " in m["event"]:
            return None
        scope = leaf("group", m["group"])
        if " or " in m["group"]:
            match = re.fullmatch(r"(\w+) or (\w+) (\w+)", m["group"])
            if not match:
                return None
            scope = dict(op="or", children=[leaf("group", x + " " + match[3])
                                            for x in sorted(set(match.groups()[:2]))])
            if len(scope["children"]) == 1:
                scope = scope["children"][0]
        return rule(m["subject"], "maximum", leaf("maximum", int(m["n"]),
                    unit=m["unit"].removesuffix("s"), anchor=m["event"]), scope)
    if m := re.fullmatch(r"(.+?) must (not )?([a-z-]+) (.+)", s):
        return rule(m[1], m[3], leaf("object", m[4]),
                    modality="prohibition" if m[2] else "obligation")
    if m := re.fullmatch(r"(.+?) is (.+?) only if (.+)", s):
        if not re.search(r"\b(or|and|unless|except|if|it|they)\b", m[3]):
            return rule(m[1], "requires", leaf("condition", m[3]), leaf("attribute", m[2]))
    if m := re.fullmatch(r"(.+?) is (not )?([a-z -]+)", s):
        return rule(m[1], "has property", leaf("attribute", m[3]), positive=not m[2])
    return None


def clauses(raw):
    base = raw.removesuffix(".")
    if m := re.fullmatch(r"(.+?) are included (in .+?), but (.+?) is not included", base, re.I):
        return [m[1] + " is included " + m[2], m[3] + " is not included " + m[2]]
    if re.search(r"\b(between|unless|except|if|provided)\b", base, re.I):
        return [raw]
    parts = re.split(" and ", base, flags=re.I)
    prefix = re.match(r"the maximum .+? is ", parts[0], re.I)
    if prefix:
        for i in range(1, len(parts)):
            if re.match(r"\d+ ", parts[i]):
                parts[i] = prefix[0] + parts[i]
    return parts if len(parts) > 1 and all(map(normalized_parse, parts)) else [raw]


def normalized_parse(raw):
    s = " ".join(raw.casefold().removesuffix(".").split())
    for alias in sorted(ALIASES, key=len, reverse=True):
        s = re.sub(r"\b" + re.escape(alias) + r"\b", ALIASES[alias], s)
    return parse(s)


def extract(text, mode):
    results = []
    prefix = {"document": "R", "answer": "C"}[mode]
    for m in re.finditer(r"\S[^\n]*?(?:[.!?](?=\s|$)|(?=\n|$))", text):
        raw = m[0].rstrip()
        for part in clauses(raw):
            fields = normalized_parse(part)
            results.append(dict(id=f"{prefix}{len(results)+1}", text=part,
                                span=[m.start(), m.start()+len(raw)],
                                parse="complete" if fields else "partial", **(fields or {})))
    return results
