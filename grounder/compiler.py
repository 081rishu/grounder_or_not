import hashlib
import math
import os
from pathlib import Path
from functools import lru_cache

from .parser import ALIASES, extract, pipeline


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


@lru_cache(maxsize=1)
def encoder():
    path = Path(os.getenv("GROUNDER_MODEL", "models/mini"))
    if not path.is_dir():
        raise ValueError("Set GROUNDER_MODEL to a local MiniLM directory")
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(str(path.resolve()), local_files_only=True, device="cpu")


@lru_cache(maxsize=1)
def revision():
    folder = Path(os.getenv("GROUNDER_MODEL", "models/mini"))
    encoder()
    hashes = [digest(str(p.relative_to(folder))) + hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(folder.rglob("*")) if p.is_file() and ".cache" not in p.parts]
    return digest("".join(hashes))


def config():
    return dict(schema=1, aliases=ALIASES.copy(), parser=pipeline().meta["version"],
                encoder=revision(), dimension=encoder().get_sentence_embedding_dimension())


@lru_cache(maxsize=512)
def embed(text, version):
    return encoder().encode(text, normalize_embeddings=True).tolist()


def keys(row):
    if "subject" in row:
        yield row["subject"]
        yield row["predicate"]


def compile_document(reference):
    if not reference.strip():
        raise ValueError("Empty policy")
    settings = config()
    rules = extract(reference, "R")
    index, vectors = {}, {}
    for row in rules:
        for key in keys(row):
            index.setdefault(key, []).append(row["id"])
        vectors[row["id"]] = embed(reference[slice(*row["span"])], settings["encoder"])
    return dict(reference=reference, digest=digest(reference), config=settings,
                rules=rules, index=index, vectors=vectors)


def validate(tree):
    try:
        ref = tree["reference"]
        if tree["config"] != config() or tree["digest"] != digest(ref):
            raise ValueError("Recompile stale policy")
        ids = set(tree["vectors"])
        if not ids or len(ids) != len(tree["rules"]):
            raise ValueError("Invalid vector count")
        for i, row in enumerate(tree["rules"], 1):
            a, b = row["span"]
            vector = tree["vectors"][row["id"]]
            if (row["id"] != f"R{i}" or not 0 <= a < b <= len(ref)
                    or len(vector) != tree["config"]["dimension"]
                    or not math.isclose(math.hypot(*vector), 1, abs_tol=1e-4)):
                raise ValueError("Invalid rule or embedding")
        if any(set(values) - ids for values in tree["index"].values()):
            raise ValueError("Invalid index")
    except (TypeError, KeyError, AttributeError) as error:
        raise ValueError("Invalid policy") from error


def candidates(tree, claim):
    query = embed(claim["text"], tree["config"]["encoder"])
    scores = {k: sum(x*y for x, y in zip(query, v)) for k, v in tree["vectors"].items()}
    near = sorted(scores, key=scores.get, reverse=True)[:3]
    ids = set(near)
    for key in keys(claim):
        ids.update(tree["index"].get(key, []))
    return [r for r in tree["rules"] if r["id"] in ids], near
