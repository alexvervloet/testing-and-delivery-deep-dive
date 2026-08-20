"""Tests for independent scanner and finding policy."""

from __future__ import annotations

import unittest

from delivery_engineering.security import (
    ScannerObservation,
    SecurityFinding,
    SecurityPolicy,
    evaluate_security,
)


class SecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = SecurityPolicy(
            required_scanners=frozenset({"dependencies", "secrets", "code"}),
            block_at_or_above="high",
            blocked_licenses=frozenset({"AGPL-3.0-only"}),
            required_source_revision="abc123",
        )

    def clean(self, scanner: str) -> ScannerObservation:
        return ScannerObservation(scanner, "abc123", True, ())

    def test_complete_clean_reports_pass_with_limited_claim(self) -> None:
        observations = tuple(self.clean(name) for name in ("dependencies", "secrets", "code"))

        self.assertTrue(evaluate_security(self.policy, observations).passed)

    def test_missing_scanner_does_not_pass_from_clean_subset(self) -> None:
        observations = (self.clean("dependencies"), self.clean("secrets"))

        decision = evaluate_security(self.policy, observations)

        self.assertEqual(("missing scanner: code",), decision.violations)

    def test_unknown_severity_fails_closed_rather_than_downgrading(self) -> None:
        finding = SecurityFinding("VENDOR-9", "dependency", "severe", package="lib-b")
        observations = (
            ScannerObservation("dependencies", "abc123", True, (finding,)),
            self.clean("secrets"),
            self.clean("code"),
        )

        decision = evaluate_security(self.policy, observations)

        self.assertFalse(decision.passed)
        self.assertEqual(
            ("finding VENDOR-9 has unknown severity severe",), decision.violations
        )

    def test_policy_blocks_finding_without_input_expected_label(self) -> None:
        finding = SecurityFinding("CVE-EXAMPLE", "dependency", "critical", package="lib-a")
        observations = (
            ScannerObservation("dependencies", "abc123", True, (finding,)),
            self.clean("secrets"),
            self.clean("code"),
        )

        decision = evaluate_security(self.policy, observations)

        self.assertEqual(
            ("finding CVE-EXAMPLE is critical (blocked at high)",),
            decision.violations,
        )

    def test_blocked_license_is_independent_of_severity(self) -> None:
        finding = SecurityFinding(
            "license-lib-b", "license", "info", package="lib-b", license="AGPL-3.0-only"
        )
        observations = (
            ScannerObservation("dependencies", "abc123", True, (finding,)),
            self.clean("secrets"),
            self.clean("code"),
        )

        decision = evaluate_security(self.policy, observations)

        self.assertEqual(
            ("package lib-b uses blocked license AGPL-3.0-only",),
            decision.violations,
        )

    def test_scanning_wrong_revision_is_not_release_evidence(self) -> None:
        observations = (
            ScannerObservation("dependencies", "old", True, ()),
            self.clean("secrets"),
            self.clean("code"),
        )

        decision = evaluate_security(self.policy, observations)

        self.assertIn("scanner dependencies inspected old, not abc123", decision.violations)


if __name__ == "__main__":
    unittest.main()
