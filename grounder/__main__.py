import argparse
import json
from pathlib import Path

from . import check, compile_document, verify


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "verify", "compile"):
        cmd = commands.add_parser(name)
        cmd.add_argument("policy", type=Path)
        if name == "compile":
            cmd.add_argument("-o", type=Path, required=True)
        else:
            cmd.add_argument("answer", type=Path)
    args = parser.parse_args()
    try:
        policy = args.policy.read_text(encoding="utf8")
        if args.command == "compile":
            tree = compile_document(policy)
            args.o.write_text(json.dumps(tree), encoding="utf8")
            result = dict(rules=len(tree["rules"]), output=str(args.o))
        else:
            answer = args.answer.read_text(encoding="utf8")
            result = check(policy, answer) if args.command == "check" else verify(json.loads(policy), answer)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, ImportError, RuntimeError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
