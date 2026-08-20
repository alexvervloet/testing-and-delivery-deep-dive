"""Run a small deterministic property test and shrink integer failures.

This module exposes the mechanics rather than replacing Hypothesis. Generated
values are stimuli. The invariant is supplied independently, and a failing value
is reduced toward zero so the report contains a simpler counterexample.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from random import Random


IntegerGenerator = Callable[[Random], int]
IntegerProperty = Callable[[int], bool]


@dataclass(frozen=True)
class PropertyResult:
    """Outcome of a seeded property run."""

    passed: bool
    cases_run: int
    seed: int
    first_failure: int | None = None
    minimal_failure: int | None = None
    shrink_complete: bool = True


def integers(low: int, high: int) -> IntegerGenerator:
    """Return a generator for inclusive integer bounds."""

    if low > high:
        raise ValueError("low must not exceed high")

    def generate(random: Random) -> int:
        return random.randint(low, high)

    return generate


def shrink_toward_zero(
    value: int,
    invariant: IntegerProperty,
    *,
    max_candidates: int = 10_000,
) -> tuple[int, bool]:
    """Find the smallest-magnitude failing integer by bounded enumeration.

    Zero is checked first, followed by values of increasing magnitude with the
    original sign. This teaching algorithm costs O(abs(value)) invariant calls
    and stops after ``max_candidates``; production libraries use more efficient
    and type-aware shrinking strategies.
    """

    if invariant(value):
        raise ValueError("cannot shrink a value that satisfies the invariant")
    if max_candidates < 1:
        raise ValueError("max_candidates must be positive")

    sign = -1 if value < 0 else 1
    limit = min(abs(value), max_candidates)
    for magnitude in range(limit):
        candidate = sign * magnitude
        if not invariant(candidate):
            return candidate, True
    return value, abs(value) <= max_candidates


def run_integer_property(
    generator: IntegerGenerator,
    invariant: IntegerProperty,
    *,
    seed: int,
    cases: int,
    max_shrink_candidates: int = 10_000,
) -> PropertyResult:
    """Run up to ``cases`` stimuli and shrink the first observed failure.

    The seeded generator supplies candidate values while ``invariant`` supplies
    the independent correctness rule. Execution stops at the first failure so
    its case index and shrink trace remain reproducible.
    """

    if cases < 1:
        raise ValueError("cases must be positive")
    random = Random(seed)
    for index in range(1, cases + 1):
        value = generator(random)
        if not invariant(value):
            minimal, complete = shrink_toward_zero(
                value,
                invariant,
                max_candidates=max_shrink_candidates,
            )
            return PropertyResult(
                passed=False,
                cases_run=index,
                seed=seed,
                first_failure=value,
                minimal_failure=minimal,
                shrink_complete=complete,
            )
    return PropertyResult(passed=True, cases_run=cases, seed=seed)
