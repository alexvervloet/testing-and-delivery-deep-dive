"""Tests for retry, side-effect, and state-retention behavior."""

from __future__ import annotations

import unittest

from delivery_engineering.faults import (
    FaultPoint,
    RetryPolicy,
    ScriptedWriter,
    run_write_with_retries,
)


POLICY = RetryPolicy(max_attempts=3, initial_delay_ms=10, multiplier=2)


class FaultTests(unittest.TestCase):
    def test_success_without_fault_has_no_retry_delay(self) -> None:
        evidence = run_write_with_retries(
            ScriptedWriter((), idempotent=True),
            idempotency_key="req-1",
            payload="charge",
            policy=POLICY,
        )

        self.assertTrue(evidence.succeeded)
        self.assertEqual(1, evidence.attempts)
        self.assertEqual((), evidence.delays_ms)
        self.assertEqual(1, evidence.side_effects)

    def test_failure_before_commit_recovers_on_second_attempt(self) -> None:
        evidence = run_write_with_retries(
            ScriptedWriter((FaultPoint.BEFORE_COMMIT,), idempotent=True),
            idempotency_key="req-2",
            payload="charge",
            policy=POLICY,
        )

        self.assertTrue(evidence.succeeded)
        self.assertEqual(2, evidence.attempts)
        self.assertEqual((10,), evidence.delays_ms)
        self.assertEqual(1, evidence.side_effects)

    def test_idempotency_prevents_duplicate_after_lost_response(self) -> None:
        evidence = run_write_with_retries(
            ScriptedWriter((FaultPoint.AFTER_COMMIT,), idempotent=True),
            idempotency_key="req-3",
            payload="charge",
            policy=POLICY,
        )

        self.assertTrue(evidence.succeeded)
        self.assertEqual(2, evidence.attempts)
        self.assertEqual(1, evidence.side_effects)
        self.assertEqual("write-1", evidence.receipt)

    def test_non_idempotent_retry_duplicates_the_side_effect(self) -> None:
        evidence = run_write_with_retries(
            ScriptedWriter((FaultPoint.AFTER_COMMIT,), idempotent=False),
            idempotency_key="req-4",
            payload="charge",
            policy=POLICY,
        )

        self.assertTrue(evidence.succeeded)
        self.assertEqual(2, evidence.side_effects)

    def test_full_retry_exhaustion_is_reported(self) -> None:
        writer = ScriptedWriter(
            (FaultPoint.BEFORE_COMMIT,) * 3,
            idempotent=True,
        )

        evidence = run_write_with_retries(
            writer, idempotency_key="req-5", payload="charge", policy=POLICY
        )

        self.assertFalse(evidence.succeeded)
        self.assertEqual(3, evidence.attempts)
        self.assertEqual((10, 20), evidence.delays_ms)
        self.assertEqual(0, evidence.side_effects)

    def test_repeated_lost_responses_still_commit_one_effect(self) -> None:
        writer = ScriptedWriter((FaultPoint.AFTER_COMMIT,) * 3, idempotent=True)

        evidence = run_write_with_retries(
            writer,
            idempotency_key="req-6",
            payload="charge",
            policy=RetryPolicy(max_attempts=4, initial_delay_ms=10, multiplier=2),
        )

        self.assertTrue(evidence.succeeded)
        self.assertEqual(4, evidence.attempts)
        self.assertEqual(1, evidence.side_effects)
        self.assertEqual("write-1", evidence.receipt)

    def test_repeated_lost_responses_duplicate_without_idempotency(self) -> None:
        writer = ScriptedWriter((FaultPoint.AFTER_COMMIT,) * 3, idempotent=False)

        evidence = run_write_with_retries(
            writer,
            idempotency_key="req-7",
            payload="charge",
            policy=RetryPolicy(max_attempts=4, initial_delay_ms=10, multiplier=2),
        )

        self.assertTrue(evidence.succeeded)
        self.assertEqual(4, evidence.side_effects)

    def test_effects_are_counted_per_invocation_not_per_writer(self) -> None:
        writer = ScriptedWriter((), idempotent=True)

        first = run_write_with_retries(
            writer, idempotency_key="req-8", payload="charge", policy=POLICY
        )
        second = run_write_with_retries(
            writer, idempotency_key="req-9", payload="charge", policy=POLICY
        )

        self.assertEqual(1, first.side_effects)
        self.assertEqual(1, second.side_effects)
        self.assertEqual(2, writer.effect_count)

    def test_idempotency_state_evicts_oldest_key_at_bound(self) -> None:
        writer = ScriptedWriter((), idempotent=True, max_keys=2)
        for key in ("a", "b", "c"):
            writer.write(key, key)

        self.assertEqual(("b", "c"), writer.retained_keys)
        writer.write("a", "late retry")
        self.assertEqual(4, writer.effect_count)


if __name__ == "__main__":
    unittest.main()
