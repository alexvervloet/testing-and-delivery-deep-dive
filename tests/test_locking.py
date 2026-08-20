"""Tests for Python lock-file reproducibility checks."""

from __future__ import annotations

import unittest

from delivery_engineering.locking import LockPolicy, audit_pylock, normalize_name


class LockingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.environment = "python_version >= '3.11'"
        self.policy = LockPolicy(
            required_packages=frozenset({"Example_Client"}),
            required_environments=frozenset({self.environment}),
        )
        self.lock = {
            "lock-version": "1.0",
            "requires-python": ">=3.11",
            "environments": [self.environment],
            "packages": [
                {
                    "name": "example-client",
                    "version": "2.4.1",
                    "wheels": [
                        {
                            "name": "example_client-2.4.1-py3-none-any.whl",
                            "url": "https://packages.example/example.whl",
                            "hashes": {"sha256": "abc123"},
                        }
                    ],
                }
            ],
        }

    def test_complete_lock_is_reproducible(self) -> None:
        decision = audit_pylock(self.lock, self.policy)

        self.assertTrue(decision.reproducible)
        self.assertEqual((), decision.violations)

    def test_declared_requirement_not_observed_package_drives_expectation(self) -> None:
        self.lock["packages"] = []

        decision = audit_pylock(self.lock, self.policy)

        self.assertEqual(("required package example-client is not locked",), decision.violations)

    def test_unhashed_artifact_and_mutable_vcs_are_rejected(self) -> None:
        package = self.lock["packages"][0]
        package["wheels"][0]["hashes"] = {}
        package["vcs"] = {"url": "https://example/repo.git", "commit-id": "main"}

        decision = audit_pylock(self.lock, self.policy)

        self.assertEqual(2, len(decision.violations))
        self.assertIn("lacks a strong hash", decision.violations[0])
        self.assertIn("VCS commit-id is not immutable", decision.violations[1])

    def test_environment_coverage_is_independent(self) -> None:
        self.lock["environments"] = ["python_version >= '3.13'"]

        decision = audit_pylock(self.lock, self.policy)

        self.assertIn(f"missing environment: {self.environment}", decision.violations)

    def test_duplicate_normalized_names_are_ambiguous(self) -> None:
        self.lock["packages"].append(dict(self.lock["packages"][0], name="example.client"))

        decision = audit_pylock(self.lock, self.policy)

        self.assertIn("package example-client has duplicate lock entries", decision.violations)

    def test_name_normalization_matches_python_rules(self) -> None:
        self.assertEqual("example-client", normalize_name("Example.Client"))


if __name__ == "__main__":
    unittest.main()
