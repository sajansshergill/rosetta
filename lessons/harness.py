"""Tiny test harness the lesson checks use. You don't need to edit this."""
from __future__ import annotations

import importlib.util
import sys
import traceback
from collections.abc import Callable
from pathlib import Path


class Checker:
    def __init__(self) -> None:
        self.results: list[tuple[str, bool, str]] = []

    def case(self, name: str, fn: Callable[[], None], hint: str = "") -> None:
        try:
            fn()
            self.results.append((name, True, ""))
        except NotImplementedError:
            self.results.append((name, False, "not done yet: fill in every TODO (Python) or ___ (SQL)"))
        except AssertionError as exc:
            msg = str(exc) or "assertion failed"
            self.results.append((name, False, f"{msg}" + (f"\n        hint: {hint}" if hint else "")))
        except Exception as exc:  # noqa: BLE001 - we want to show any error to the learner
            last = traceback.extract_tb(exc.__traceback__)[-1]
            where = f"{Path(last.filename).name}:{last.lineno}"
            self.results.append((name, False, f"{type(exc).__name__} at {where}: {exc}"
                                 + (f"\n        hint: {hint}" if hint else "")))

    @property
    def passed(self) -> bool:
        return all(ok for _, ok, _ in self.results)


def load_module(path: Path, name: str | None = None):
    """Import a .py file by path (fresh every time, so edits are picked up)."""
    name = name or f"lesson_{path.parent.parent.name}_{path.parent.name}_{path.stem}"
    sys.modules.pop(name, None)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def read_sql(path: Path) -> str:
    """Read an exercise .sql file. Blanks are written as ___ ; any left over means 'not done yet'."""
    sql = path.read_text()
    if "___" in sql:
        raise NotImplementedError
    return sql


def assert_rows(actual: list[tuple], expected: list[tuple], label: str = "rows") -> None:
    norm = lambda rows: [tuple(round(v, 2) if isinstance(v, float) else v for v in r) for r in rows]  # noqa: E731
    a, e = norm(actual), norm(expected)
    assert a == e, f"{label} don't match.\n        expected: {e[:6]}{' ...' if len(e) > 6 else ''}\n        got:      {a[:6]}{' ...' if len(a) > 6 else ''}"