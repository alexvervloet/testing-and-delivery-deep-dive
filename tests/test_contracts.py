"""Tests for recorded SDK fixture contracts."""

from __future__ import annotations

import unittest

from delivery_engineering.contracts import (
    FieldSpec,
    FixturePolicy,
    SDKContract,
    validate_fixture,
)


class ContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = SDKContract(
            name="responses.create",
            version="1",
            request_fields=(FieldSpec("model", "string"), FieldSpec("input", "array")),
            response_fields=(FieldSpec("id", "string"), FieldSpec("output", "array")),
        )
        self.policy = FixturePolicy(
            required_metadata=frozenset({"contract", "recorded_at", "source_revision"}),
            forbidden_markers=("sk-live-", "Bearer "),
        )
        self.fixture = {
            "request": {"model": "model-a", "input": [{"text": "hello"}]},
            "response": {"id": "resp_1", "output": [], "future_field": 1},
            "metadata": {
                "contract": "responses.create@1",
                "recorded_at": "2026-08-20T00:00:00Z",
                "source_revision": "abc123",
            },
        }

    def test_valid_fixture_allows_unknown_response_fields(self) -> None:
        decision = validate_fixture(self.contract, self.policy, self.fixture)

        self.assertTrue(decision.passed)
        self.assertEqual((), decision.violations)

    def test_recording_cannot_supply_a_missing_requirement(self) -> None:
        del self.fixture["request"]["model"]
        self.fixture["request"]["recorded_expected_model"] = "string"

        decision = validate_fixture(self.contract, self.policy, self.fixture)

        self.assertIn("$.request.model is required", decision.violations)
        self.assertIn(
            "$.request.recorded_expected_model is not in the contract",
            decision.violations,
        )

    def test_fixture_secret_is_rejected_at_its_path(self) -> None:
        self.fixture["response"]["debug"] = {"authorization": "Bearer secret"}

        decision = validate_fixture(self.contract, self.policy, self.fixture)

        self.assertEqual(
            ("$.response.debug.authorization contains forbidden marker 'Bearer '",),
            decision.violations,
        )

    def test_boolean_is_not_accepted_as_a_json_number(self) -> None:
        contract = SDKContract(
            "usage",
            "1",
            request_fields=(),
            response_fields=(FieldSpec("tokens", "number"),),
        )
        fixture = {
            "request": {},
            "response": {"tokens": True},
            "metadata": {
                "contract": "usage@1",
                "recorded_at": "now",
                "source_revision": "abc123",
            },
        }

        decision = validate_fixture(contract, self.policy, fixture)

        self.assertIn("$.response.tokens must be number", decision.violations)


if __name__ == "__main__":
    unittest.main()
