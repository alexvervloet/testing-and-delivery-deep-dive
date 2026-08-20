"""Tests for CI matrix coverage decisions."""

from __future__ import annotations

import unittest

from delivery_engineering.ci import (
    CIMatrixPolicy,
    JobObservation,
    MatrixCell,
    evaluate_ci_matrix,
)


class CIMatrixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.minimum = MatrixCell("ubuntu", "3.11", "offline")
        self.current = MatrixCell("ubuntu", "3.14", "offline")
        self.policy = CIMatrixPolicy(frozenset({self.minimum, self.current}))

    def test_required_cells_pass_when_both_are_observed_green(self) -> None:
        jobs = (
            JobObservation(self.minimum, True, "run-1"),
            JobObservation(self.current, True, "run-1"),
        )

        self.assertTrue(evaluate_ci_matrix(self.policy, jobs).passed)

    def test_green_observed_subset_does_not_redefine_required_matrix(self) -> None:
        jobs = (JobObservation(self.current, True, "run-2"),)

        decision = evaluate_ci_matrix(self.policy, jobs)

        self.assertEqual(
            ("missing CI cell: ubuntu/python-3.11/offline",),
            decision.violations,
        )

    def test_failed_required_cell_names_run(self) -> None:
        jobs = (
            JobObservation(self.minimum, False, "run-3"),
            JobObservation(self.current, True, "run-3"),
        )

        decision = evaluate_ci_matrix(self.policy, jobs)

        self.assertEqual(
            ("failed CI cell: ubuntu/python-3.11/offline (run run-3)",),
            decision.violations,
        )

    def test_duplicate_cell_is_not_cherry_pickable(self) -> None:
        jobs = (
            JobObservation(self.minimum, False, "run-4-attempt-1"),
            JobObservation(self.minimum, True, "run-4-attempt-2"),
            JobObservation(self.current, True, "run-4"),
        )

        decision = evaluate_ci_matrix(self.policy, jobs)

        self.assertEqual(
            ("duplicate CI cell: ubuntu/python-3.11/offline",),
            decision.violations,
        )

    def test_extra_experimental_cell_is_allowed(self) -> None:
        jobs = (
            JobObservation(self.minimum, True, "run-5"),
            JobObservation(self.current, True, "run-5"),
            JobObservation(MatrixCell("macos", "3.14", "live"), False, "run-5"),
        )

        self.assertTrue(evaluate_ci_matrix(self.policy, jobs).passed)


if __name__ == "__main__":
    unittest.main()
