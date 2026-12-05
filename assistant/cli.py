"""Ask Rosetta from the terminal: python -m assistant.cli "What was revenue last week?" """
from __future__ import annotations

import argparse
import sys

from dotenv import load_dotenv

from assistant.agent import ask


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser()
    p.add_argument("question", nargs="+")
    args = p.parse_args(argv)
    print(ask(" ".join(args.question)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
