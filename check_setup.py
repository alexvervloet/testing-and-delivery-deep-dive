"""Confirm that the complete offline testing and delivery course can run.

Run after ``python -m pip install -r requirements.txt``:

    python check_setup.py

The check requires Python 3.11+, imports every concept module, validates the local
lock contract, confirms nonempty test discovery, and runs the capstone twice in
memory. It needs no API key, service, deployment target, or network access.
"""

from __future__ import annotations

import importlib
from pathlib import Path
import sys
import tomllib
import unittest


ROOT = Path(__file__).parent
MODULES = (
    "ci",
    "compatibility",
    "contracts",
    "doubles",
    "evidence",
    "faults",
    "load",
    "locking",
    "portfolio",
    "properties",
    "rollouts",
    "security",
)


def main() -> int:
    """Run offline readiness checks and return a shell-friendly status."""

    errors: list[str] = []
    print("Testing and Delivery setup")
    print(f"  Python: {sys.version.split()[0]}")
    if sys.version_info < (3, 11):
        errors.append("Python 3.11 or newer is required")

    try:
        import delivery_engineering

        for module in MODULES:
            importlib.import_module(f"delivery_engineering.{module}")
        print(f"  package: {delivery_engineering.__name__} and {len(MODULES)} modules OK")
    except ImportError as error:
        errors.append(
            f"package import failed ({error}); run: python -m pip install -r requirements.txt"
        )

    try:
        lock = tomllib.loads((ROOT / "pylock.toml").read_text())
        if lock.get("lock-version") != "1.0" or lock.get("packages") != []:
            errors.append("pylock.toml does not describe the dependency-free v1.0 runtime")
        else:
            print("  lock: pylock.toml v1.0, zero runtime packages OK")
    except (OSError, tomllib.TOMLDecodeError) as error:
        errors.append(f"pylock.toml failed to parse: {error}")

    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    test_count = suite.countTestCases()
    if test_count == 0:
        errors.append("test discovery found zero tests")
    else:
        print(f"  tests: {test_count} discovered OK")

    examples = sorted((ROOT / "examples").glob("[0-9][0-9]_*.py"))
    if len(examples) != len(MODULES):
        errors.append(f"expected {len(MODULES)} numbered examples, found {len(examples)}")
    else:
        print(f"  examples: {len(examples)} numbered lessons OK")

    try:
        from hands_on.release_candidate import run_release

        first = run_release()
        second = run_release()
        if first != second:
            errors.append("capstone output changed across identical runs")
        elif not first["release_ready"]:
            errors.append(f"benign capstone candidate failed: {first['violations']}")
        elif len(first["evidence"]) != len(MODULES):
            errors.append("capstone did not emit one record per concept module")
        else:
            print("  capstone: deterministic 12-record release evidence OK")
    except Exception as error:  # Setup diagnostics should name unexpected failures.
        errors.append(f"capstone self-check failed: {type(error).__name__}: {error}")

    if errors:
        print("\nFix these before continuing:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("\nAll lessons are ready. No external service is required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
