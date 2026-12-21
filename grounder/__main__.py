import argparse
import json
import os
from pathlib import Path

from . import compile_document, verify
from .compiler import load, save
from .nli import Reviewer


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "compile", "verify"):
        cmd = commands.add_parser(name)
        cmd.add_argument("source", type=Path)
        if name == "compile":
            cmd.add_argument("-o", required=True)
        else:
            cmd.add_argument("answer", type=Path)
            cmd.add_argument("--nli", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "verify":
            tree = load(args.source)
        else:
            tree = compile_document(args.source.read_text(encoding="utf8"))
        if args.command == "compile":
            save(tree, args.o)
            result = {"output": args.o}
        else:
            reviewer = Reviewer(os.getenv("GROUNDER_NLI_DIR", "models/nli")) if args.nli else None
            result = verify(tree, args.answer.read_text(encoding="utf8"), reviewer)
        print(json.dumps(result, indent=2))
    except (OSError, ImportError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
