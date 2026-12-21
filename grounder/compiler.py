import hashlib
import json
from pathlib import Path

import spacy
from .parser import extract, pipeline, ALIASES


def compile_document(reference):
    if not reference.strip():
        raise ValueError("Empty reference")
    rules = extract(reference, "document")
    index = {}
    for rule in rules:
        for field in ("subject", "predicate"):
            if field in rule:
                index.setdefault(rule[field], []).append(rule["id"])
    return dict(schema=1, reference=reference, rules=rules, index=index,
                uncovered=[r["span"] for r in rules if r["parse"] == "partial"],
                digest=hashlib.sha256(reference.encode()).hexdigest(),
                config=dict(aliases=ALIASES, spacy=spacy.__version__, model=pipeline().meta["version"]))


def save(tree, path):
    Path(path).write_text(json.dumps(tree, indent=2), encoding="utf8")


def load(path):
    tree = json.loads(Path(path).read_text(encoding="utf8"))
    if not isinstance(tree, dict) or not isinstance(tree.get("reference"), str):
        raise ValueError("Missing reference")
    ref = tree["reference"]
    if tree.get("schema") != 1 or tree.get("digest") != hashlib.sha256(ref.encode()).hexdigest():
        raise ValueError("Invalid schema or reference digest")
    if tree.get("config") != dict(aliases=ALIASES, spacy=spacy.__version__, model=pipeline().meta["version"]):
        return compile_document(ref)
    ids = set()
    for r in tree["rules"]:
        start, end = r["span"]
        if r["id"] in ids or not 0 <= start < end <= len(ref):
            raise ValueError("Invalid rule")
        ids.add(r["id"])
    if any(set(posting) - ids for posting in tree["index"].values()):
        raise ValueError("Invalid posting")
    return tree
