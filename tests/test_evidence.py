"""Tests for release evidence lineage and freshness."""

from __future__ import annotations

import unittest

from delivery_engineering.evidence import (
    EvidencePolicy,
    build_bundle,
    digest_json,
    evaluate_evidence,
    make_evidence,
)


SUBJECT = {"app": "support", "prompt": "v7", "model": "model-a"}
NOW = 1_800_000_000


class EvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = EvidencePolicy(
            required_kinds=frozenset({"unit", "eval"}),
            expected_subject_digest=digest_json(SUBJECT),
            required_source_revision="abc123",
            max_age_s=3_600,
        )

    def record(self, kind: str, *, age_s: int = 0, passed: bool = True, subject=SUBJECT):
        return make_evidence(
            kind=kind,
            subject=subject,
            source_revision="abc123",
            produced_at_s=NOW - age_s,
            passed=passed,
            payload={"observed": kind, "passed": passed},
        )

    def test_complete_fresh_evidence_releases(self) -> None:
        records = (self.record("unit"), self.record("eval"))

        self.assertTrue(evaluate_evidence(self.policy, records, now_s=NOW).releasable)

    def test_freshness_inside_at_and_outside_boundary(self) -> None:
        base = self.record("unit")
        for age_s in (3_599, 3_600):
            records = (self.record("unit", age_s=age_s), self.record("eval"))
            self.assertTrue(evaluate_evidence(self.policy, records, now_s=NOW).releasable)

        records = (self.record("unit", age_s=3_601), self.record("eval"))
        decision = evaluate_evidence(self.policy, records, now_s=NOW)
        self.assertEqual(
            ("evidence stale: unit age 3601s above 3600s",),
            decision.violations,
        )
        self.assertNotEqual(base.produced_at_s, records[0].produced_at_s)

    def test_evidence_for_other_candidate_cannot_be_reused(self) -> None:
        records = (
            self.record("unit", subject={**SUBJECT, "prompt": "v6"}),
            self.record("eval"),
        )

        decision = evaluate_evidence(self.policy, records, now_s=NOW)

        self.assertEqual(("evidence subject mismatch: unit",), decision.violations)

    def test_failed_and_missing_records_both_block(self) -> None:
        records = (self.record("unit", passed=False),)

        decision = evaluate_evidence(self.policy, records, now_s=NOW)

        self.assertEqual(
            ("missing evidence: eval", "evidence failed: unit"),
            decision.violations,
        )

    def test_future_record_is_rejected(self) -> None:
        records = (self.record("unit", age_s=-1), self.record("eval"))

        decision = evaluate_evidence(self.policy, records, now_s=NOW)

        self.assertEqual(("evidence is from the future: unit",), decision.violations)

    def test_bundle_order_and_digest_are_deterministic(self) -> None:
        records = (self.record("unit"), self.record("eval"))
        decision = evaluate_evidence(self.policy, records, now_s=NOW)

        first = build_bundle(decision, records)
        second = build_bundle(decision, tuple(reversed(records)))

        self.assertEqual(first, second)
        self.assertEqual(["eval", "unit"], [item["kind"] for item in first["evidence"]])


if __name__ == "__main__":
    unittest.main()
