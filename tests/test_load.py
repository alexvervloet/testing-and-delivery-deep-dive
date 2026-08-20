"""Tests for load evidence, units, and boundary semantics."""

from __future__ import annotations

import unittest

from delivery_engineering.load import (
    LoadPolicy,
    RequestEvent,
    evaluate_load,
    nearest_rank_percentile,
    summarize_load,
)


class LoadTests(unittest.TestCase):
    def test_nearest_rank_zero_partial_and_full_shapes(self) -> None:
        with self.assertRaises(ValueError):
            nearest_rank_percentile((), 0.95)
        self.assertEqual(7.0, nearest_rank_percentile((7.0,), 0.95))
        self.assertEqual(18.0, nearest_rank_percentile(tuple(range(20)), 0.95))
        self.assertEqual(20.0, nearest_rank_percentile(tuple(range(1, 21)), 1.0))

    def test_summary_uses_span_not_absolute_finish_time(self) -> None:
        events = (
            RequestEvent(100.0, 100.1, True),
            RequestEvent(100.2, 100.4, False),
        )

        summary = summarize_load(events)

        self.assertAlmostEqual(0.4, summary.span_s)
        self.assertAlmostEqual(5.0, summary.throughput_rps)
        self.assertAlmostEqual(200.0, summary.p95_latency_ms)
        self.assertEqual(0.5, summary.error_rate)

    def test_time_origin_shift_is_metamorphically_invariant(self) -> None:
        original = (
            RequestEvent(0.0, 0.1, True),
            RequestEvent(0.1, 0.25, True),
        )
        shifted = tuple(
            RequestEvent(event.started_s + 10_000, event.finished_s + 10_000, event.succeeded)
            for event in original
        )

        first = summarize_load(original)
        second = summarize_load(shifted)

        self.assertAlmostEqual(first.span_s, second.span_s)
        self.assertAlmostEqual(first.throughput_rps, second.throughput_rps)
        self.assertAlmostEqual(first.p95_latency_ms, second.p95_latency_ms)

    def test_policy_equality_passes_and_one_unit_over_fails(self) -> None:
        policy = LoadPolicy(10.0, 200.0, 0.01)
        at_bound = summarize_load(
            tuple(RequestEvent(index / 10, (index + 1) / 10, True) for index in range(10))
        )

        self.assertTrue(evaluate_load(policy, at_bound).passed)
        slower = type(at_bound)(
            requests=at_bound.requests,
            span_s=at_bound.span_s,
            throughput_rps=at_bound.throughput_rps,
            p95_latency_ms=201.0,
            error_rate=at_bound.error_rate,
        )
        self.assertIn("p95 latency 201.00 ms above 200.00 ms", evaluate_load(policy, slower).violations)

    def test_invalid_event_order_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            summarize_load((RequestEvent(2.0, 1.0, True),))


if __name__ == "__main__":
    unittest.main()
