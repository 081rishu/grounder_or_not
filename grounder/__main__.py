import argparse
import json
from pathlib import Path

from . import compile_document, load, save, verify


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("compile", "check", "verify"):
        command = sub.add_parser(name)
        command.add_argument("policy", type=Path)
        if name == "compile":
            command.add_argument("-o", required=True)
        else:
            command.add_argument("answer", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            tree = load(args.policy)
        else:
            tree = compile_document(args.policy.read_text(encoding="utf8"))
        if args.command == "compile":
            save(tree, args.o)
            print(json.dumps({"output": args.o}))
        else:
            print(json.dumps(verify(tree, args.answer.read_text(encoding="utf8")), indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
