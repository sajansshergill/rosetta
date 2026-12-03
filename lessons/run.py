"""Lesson runner.

  python -m lessons.run list                 # all lessons and your progress
  python -m lessons.run check 03             # check your work for lesson 03
  python -m lessons.run check 03 --solution  # see the reference solution pass
  python -m lessons.run all                  # check every lesson
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lessons._harness import Checker, load_module

LESSONS_DIR = Path(__file__).resolve().parent
GREEN, RED, DIM, BOLD, END = "\033[32m", "\033[31m", "\033[2m", "\033[1m", "\033[0m"


def lessons() -> list[Path]:
    return sorted(p for p in LESSONS_DIR.iterdir() if p.is_dir() and p.name[:2].isdigit())


def find(number: str) -> Path:
    for p in lessons():
        if p.name.startswith(number.zfill(2)):
            return p
    raise SystemExit(f"No lesson {number}. Try: python -m lessons.run list")


def title(lesson: Path) -> str:
    readme = lesson / "README.md"
    if not readme.exists():
        return lesson.name
    return readme.read_text().splitlines()[0].lstrip("# ").strip()


def check(lesson: Path, solution: bool = False, quiet: bool = False) -> bool:
    target = lesson / ("solution" if solution else "exercise")
    module = load_module(lesson / "check.py", f"check_{lesson.name}")
    c = Checker()
    module.run(target, c)
    if not quiet:
        label = "solution" if solution else "your exercise"
        print(f"\n{BOLD}{title(lesson)}{END}  {DIM}({label}){END}")
        for name, ok, msg in c.results:
            mark = f"{GREEN}PASS{END}" if ok else f"{RED}FAIL{END}"
            print(f"  {mark}  {name}")
            if msg:
                print(f"        {msg}")
        n_ok = sum(ok for _, ok, _ in c.results)
        print(f"\n  {n_ok}/{len(c.results)} passed" + (f"  {GREEN}✔ lesson complete{END}" if c.passed else ""))
    return c.passed


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["list", "check", "all"])
    p.add_argument("lesson", nargs="?")
    p.add_argument("--solution", action="store_true", help="run the check against the reference solution")
    args = p.parse_args(argv)

    if args.command == "list":
        for lesson in lessons():
            try:
                done = check(lesson, quiet=True)
            except Exception:  # noqa: BLE001
                done = False
            mark = f"{GREEN}✔{END}" if done else " "
            print(f"  [{mark}] {lesson.name[:2]}  {title(lesson)}")
        return 0
    if args.command == "check":
        if not args.lesson:
            raise SystemExit("Which lesson? e.g. python -m lessons.run check 03")
        return 0 if check(find(args.lesson), args.solution) else 1
    ok = [check(lesson, args.solution) for lesson in lessons()]
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())