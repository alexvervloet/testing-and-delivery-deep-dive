"""Tests for deterministic generation and shrinking."""

from __future__ import annotations

import unittest

from delivery_engineering.properties import (
    integers,
    run_integer_property,
    shrink_toward_zero,
)


class PropertyTests(unittest.TestCase):
    def test_passing_run_executes_requested_case_count(self) -> None:
        result = run_integer_property(
            integers(-10, 10), lambda value: value + 0 == value, seed=7, cases=50
        )

        self.assertTrue(result.passed)
        self.assertEqual(50, result.cases_run)
        self.assertIsNone(result.minimal_failure)

    def test_positive_failure_shrinks_to_boundary(self) -> None:
        result = run_integer_property(
            lambda _random: 17,
            lambda value: value < 10,
            seed=1,
            cases=5,
        )

        self.assertFalse(result.passed)
        self.assertEqual(17, result.first_failure)
        self.assertEqual(10, result.minimal_failure)

    def test_negative_failure_shrinks_to_boundary(self) -> None:
        minimal, complete = shrink_toward_zero(-21, lambda value: value > -10)

        self.assertEqual(-10, minimal)
        self.assertTrue(complete)

    def test_zero_failure_is_already_minimal(self) -> None:
        minimal, complete = shrink_toward_zero(0, lambda value: value != 0)

        self.assertEqual(0, minimal)
        self.assertTrue(complete)

    def test_shrink_budget_is_reported_instead_of_claiming_minimality(self) -> None:
        minimal, complete = shrink_toward_zero(
            20_000,
            lambda value: value < 10_000,
            max_candidates=10,
        )

        self.assertEqual(20_000, minimal)
        self.assertFalse(complete)

    def test_seed_reproduces_the_same_failure(self) -> None:
        first = run_integer_property(
            integers(0, 100), lambda value: value < 75, seed=42, cases=30
        )
        second = run_integer_property(
            integers(0, 100), lambda value: value < 75, seed=42, cases=30
        )

        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
