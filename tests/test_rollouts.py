"""Tests for staged rollout and rollback decisions."""

from __future__ import annotations

import unittest

from delivery_engineering.rollouts import (
    RolloutObservation,
    RolloutPolicy,
    RolloutStage,
    decide_rollout,
)


POLICY = RolloutPolicy(
    minimum_requests=1_000,
    max_error_rate=0.01,
    max_p95_latency_ms=500,
    min_quality_score=0.90,
)


class RolloutTests(unittest.TestCase):
    def test_shadow_then_canary_advance_on_same_fixed_policy(self) -> None:
        observation = RolloutObservation(1_000, 0.01, 500, 0.90)

        shadow = decide_rollout(
            RolloutStage.SHADOW, observation, POLICY, rollback_verified=True
        )
        canary = decide_rollout(
            RolloutStage.CANARY, observation, POLICY, rollback_verified=True
        )

        self.assertEqual(RolloutStage.CANARY, shadow.next_stage)
        self.assertEqual(RolloutStage.FULL, canary.next_stage)

    def test_between_volume_bounds_holds_instead_of_promoting(self) -> None:
        observation = RolloutObservation(500, 0.005, 300, 0.95)

        decision = decide_rollout(
            RolloutStage.CANARY, observation, POLICY, rollback_verified=True
        )

        self.assertEqual("hold", decision.action)
        self.assertEqual(("requests 500 below 1000",), decision.reasons)

    def test_regression_outranks_insufficient_volume_and_rolls_back(self) -> None:
        observation = RolloutObservation(10, 0.02, 700, 0.80)

        decision = decide_rollout(
            RolloutStage.CANARY, observation, POLICY, rollback_verified=True
        )

        self.assertEqual(RolloutStage.ROLLBACK, decision.next_stage)
        self.assertEqual("rollback", decision.action)
        self.assertEqual(3, len(decision.reasons))
        self.assertNotIn("requests 10 below 1000", decision.reasons)

    def test_unverified_rollback_blocks_and_names_recovery_gap(self) -> None:
        observation = RolloutObservation(1_000, 0.02, 300, 0.95)

        decision = decide_rollout(
            RolloutStage.CANARY, observation, POLICY, rollback_verified=False
        )

        self.assertEqual(RolloutStage.CANARY, decision.next_stage)
        self.assertEqual("blocked", decision.action)
        self.assertEqual("rollback path is not verified", decision.reasons[-1])

    def test_shadow_side_effect_is_a_real_failure(self) -> None:
        observation = RolloutObservation(1_000, 0.0, 100, 0.99, external_side_effects=1)

        decision = decide_rollout(
            RolloutStage.SHADOW, observation, POLICY, rollback_verified=True
        )

        self.assertEqual(
            ("shadow side effects 1 above 0",),
            decision.reasons,
        )

    def test_same_side_effect_count_is_irrelevant_after_shadow(self) -> None:
        observation = RolloutObservation(1_000, 0.0, 100, 0.99, external_side_effects=1)

        decision = decide_rollout(
            RolloutStage.CANARY, observation, POLICY, rollback_verified=True
        )

        self.assertEqual(RolloutStage.FULL, decision.next_stage)


if __name__ == "__main__":
    unittest.main()
