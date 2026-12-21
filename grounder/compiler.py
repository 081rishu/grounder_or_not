import hashlib
import json
from pathlib import Path

from .parser import ALIASES, extract, pipeline, words


def compile_document(reference):
    if not reference.strip():
        raise ValueError("Empty reference")
    rules = extract(reference, "document")
    index = {}
    for rule in rules:
        keys = words(rule["text"])
        if rule["parse"] == "complete":
            keys.update([rule["subject"], rule["predicate"]])
        for key in sorted(keys):
            index.setdefault(key, []).append(rule["id"])
    return dict(schema=1, reference=reference, digest=hashlib.sha256(reference.encode()).hexdigest(),
                aliases=ALIASES.copy(), model=pipeline().meta["version"], rules=rules, index=index,
                uncovered=[r["span"] for r in rules if r["parse"] == "partial"])


def save(tree, path):
    Path(path).write_text(json.dumps(tree, indent=2), encoding="utf8")


def load(path):
    tree = json.loads(Path(path).read_text(encoding="utf8"))
    ref = tree["reference"]
    if tree["schema"] != 1 or tree["digest"] != hashlib.sha256(ref.encode()).hexdigest():
        raise ValueError("Stale or incompatible policy")
    if tree["aliases"] != ALIASES or tree["model"] != pipeline().meta["version"]:
        return compile_document(ref)
    ids = set()
    for i, rule in enumerate(tree["rules"], 1):
        a, b = rule["span"]
        if not 0 <= a < b <= len(ref) or rule["id"] != f"R{i}":
            raise ValueError("Invalid rule")
        ids.add(rule["id"])
    if any(set(posting) - ids for posting in tree["index"].values()):
        raise ValueError("Unknown rule ID")
    return tree
