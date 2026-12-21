import argparse
import json
from pathlib import Path

from . import compile_document, save, load, verify

parser = argparse.ArgumentParser()
commands = parser.add_subparsers(dest="command", required=True)
for name in ("compile", "check", "verify"):
    command = commands.add_parser(name)
    command.add_argument("reference", type=Path)
    if name == "compile":
        command.add_argument("-o", required=True)
    else:
        command.add_argument("answer", type=Path)
args = parser.parse_args()
try:
    if args.command == "verify":
        tree = load(args.reference)
    else:
        tree = compile_document(args.reference.read_text(encoding="utf8"))
    if args.command == "compile":
        save(tree, args.o)
        print(json.dumps({"output": args.o}))
    else:
        print(json.dumps(verify(tree, args.answer.read_text(encoding="utf8")), indent=2))
except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
    parser.error(str(error))
