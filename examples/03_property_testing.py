"""Lesson 3: properties explore behavior beyond hand-picked examples.

Predict: what smallest negative input exposes the one-sided clamp bug?
Run: ``python examples/03_property_testing.py``
Inspect: the seed reproduces generation and shrinking finds the boundary.
Takeaway: generators supply cases; an independent invariant defines correctness.
Next: ``examples/04_deterministic_doubles.py`` controls external behavior.
"""

from delivery_engineering.properties import integers, run_integer_property


def buggy_clamp(value: int) -> int:
    """Clamp only the upper bound, accidentally leaving the lower side open."""

    return min(value, 100)


def output_stays_in_contract(value: int) -> bool:
    """Product requirement maintained independently from generated values."""

    return -100 <= buggy_clamp(value) <= 100


result = run_integer_property(
    integers(-250, 250),
    output_stays_in_contract,
    seed=11,
    cases=100,
)
replay = run_integer_property(
    integers(-250, 250), output_stays_in_contract, seed=result.seed, cases=100
)

print(result)
print("Reproduced minimal witness:", result.minimal_failure)
print("Same seed, same trace:", replay == result)
print("Takeaway: a shrunk counterexample explains more than a random failure does.")
