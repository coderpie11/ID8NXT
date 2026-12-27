"""Command line interface and shared synthetic example loader."""

import argparse
import json
from pathlib import Path

from checker import check_answer

EXAMPLES = ("supported", "unsupported", "mixed")


def load_example(name):
    if name not in EXAMPLES:
        raise ValueError("Unknown example")
    path = Path(__file__).parent / "examples" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description="Check an answer against a policy.")
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--reference")
    parser.add_argument("--answer")
    args = parser.parse_args()
    if args.example:
        if args.reference is not None or args.answer is not None:
            parser.error("Choose an example or provide custom text.")
        inputs = load_example(args.example)
    elif args.reference is not None and args.answer is not None:
        inputs = dict(reference=args.reference, answer=args.answer)
    else:
        parser.error("Supply --example or both --reference and --answer.")
    print(json.dumps(check_answer(**inputs), indent=2))


if __name__ == "__main__":
    main()
