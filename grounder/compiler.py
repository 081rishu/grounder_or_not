import hashlib
import json
from pathlib import Path

from .parser import ALIASES, extract


def compile_document(reference):
    if not reference.strip():
        raise ValueError("Empty reference")
    rules, uncovered, index = [], [], {}
    for r in extract(reference, "document"):
        if r["parse"] == "partial":
            uncovered.append(r)
            continue
        rules.append(r)
        for key in (r["subject"], r["predicate"], *r["text"].casefold().split()):
            ids = index.setdefault(key, [])
            if not ids or ids[-1] != r["id"]:
                ids.append(r["id"])
    tree = dict(schema=1, aliases=ALIASES.copy(), reference=reference,
                digest=hashlib.sha256(reference.encode()).hexdigest(),
                rules=rules, uncovered=uncovered, index=index)
    tree["checksum"] = checksum(tree)
    return tree


def checksum(tree):
    return hashlib.sha256(json.dumps(tree, sort_keys=True).encode()).hexdigest()


def validate(tree):
    if not isinstance(tree, dict) or tree.get("schema") != 1 or tree.get("aliases") != ALIASES:
        raise ValueError("Incompatible policy")
    if tree.get("checksum") != checksum({k:v for k,v in tree.items() if k != "checksum"}):
        raise ValueError("Stale or corrupt policy")
    if tree != compile_document(tree["reference"]):
        raise ValueError("Invalid policy structure")


def save(tree, path):
    Path(path).write_text(json.dumps(tree, indent=2), encoding="utf8")


def load(path):
    tree = json.loads(Path(path).read_text(encoding="utf8"))
    validate(tree)
    return tree
