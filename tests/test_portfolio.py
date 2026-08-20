"""Tests for evidence portfolio decisions."""

from __future__ import annotations

import unittest

from delivery_engineering.portfolio import (
    EvidenceResult,
    PortfolioPolicy,
    evaluate_portfolio,
)


class PortfolioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = PortfolioPolicy(frozenset({"unit", "eval", "contract"}))

    def test_complete_independent_portfolio_is_ready(self) -> None:
        observations = tuple(
            EvidenceResult(kind, True, "observed pass")
            for kind in ("unit", "eval", "contract")
        )

        decision = evaluate_portfolio(self.policy, observations)

        self.assertTrue(decision.ready)
        self.assertEqual((), decision.violations)

    def test_missing_and_failed_evidence_have_exact_reasons(self) -> None:
        observations = (
            EvidenceResult("unit", True, "42 tests"),
            EvidenceResult("eval", False, "quality 0.78 below 0.80"),
        )

        decision = evaluate_portfolio(self.policy, observations)

        self.assertFalse(decision.ready)
        self.assertEqual(
            (
                "missing evidence: contract",
                "failed evidence: eval: quality 0.78 below 0.80",
            ),
            decision.violations,
        )

    def test_duplicate_required_evidence_is_ambiguous(self) -> None:
        observations = (
            EvidenceResult("unit", True, "run one"),
            EvidenceResult("unit", True, "run two"),
            EvidenceResult("eval", True, "pass"),
            EvidenceResult("contract", True, "pass"),
        )

        decision = evaluate_portfolio(self.policy, observations)

        self.assertEqual(("duplicate evidence: unit",), decision.violations)

    def test_extra_evidence_does_not_redefine_policy(self) -> None:
        observations = (
            EvidenceResult("unit", True, "pass"),
            EvidenceResult("eval", True, "pass"),
            EvidenceResult("contract", True, "pass"),
            EvidenceResult("manual", False, "informational failure"),
        )

        self.assertTrue(evaluate_portfolio(self.policy, observations).ready)


if __name__ == "__main__":
    unittest.main()
