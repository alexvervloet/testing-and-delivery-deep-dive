"""Adversarial and lineage tests for the release-evidence capstone."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import unittest

from delivery_engineering.evidence import digest_json
from delivery_engineering.rollouts import RolloutObservation
from delivery_engineering.security import ScannerObservation, SecurityFinding
from hands_on.release_candidate import (
    MINIMUM_CELL,
    NOW_S,
    default_scenario,
    run_release,
)


class CapstoneTests(unittest.TestCase):
    def test_benign_candidate_traverses_real_shadow_and_canary_path(self) -> None:
        bundle = run_release()

        self.assertTrue(bundle["release_ready"])
        self.assertEqual(["shadow", "canary", "full"], bundle["rollout_path"])
        self.assertEqual(12, len(bundle["evidence"]))

    def test_every_payload_digest_comes_from_reported_decision(self) -> None:
        bundle = run_release()
        evidence = {record["kind"]: record for record in bundle["evidence"]}

        for kind, decision in bundle["decisions"].items():
            self.assertEqual(
                digest_json(decision["payload"]),
                evidence[kind]["payload_digest"],
                kind,
            )

    def test_identical_runs_are_deterministic(self) -> None:
        self.assertEqual(run_release(), run_release())

    def test_green_ci_subset_cannot_erase_minimum_runtime_requirement(self) -> None:
        scenario = default_scenario()
        observations = tuple(
            job for job in scenario.ci_observations if job.cell != MINIMUM_CELL
        )

        bundle = run_release(replace(scenario, ci_observations=observations))

        self.assertFalse(bundle["release_ready"])
        self.assertIn(
            "missing CI cell: ubuntu/python-3.11/offline",
            bundle["decisions"]["ci"]["payload"]["violations"],
        )

    def test_missing_contract_field_changes_release_decision(self) -> None:
        scenario = default_scenario()
        fixture = deepcopy(scenario.contract_fixture)
        del fixture["response"]["id"]

        bundle = run_release(replace(scenario, contract_fixture=fixture))

        self.assertFalse(bundle["release_ready"])
        self.assertIn(
            "$.response.id is required",
            bundle["decisions"]["contract"]["payload"]["violations"],
        )

    def test_index_schema_perturbation_reaches_final_gate(self) -> None:
        scenario = default_scenario()
        candidate = replace(
            scenario.candidate,
            index=replace(scenario.candidate.index, schema_version="chunks-v2"),
        )

        bundle = run_release(replace(scenario, candidate=candidate))

        self.assertFalse(bundle["release_ready"])
        self.assertFalse(bundle["decisions"]["compatibility"]["passed"])

    def test_non_idempotent_retry_is_not_mistaken_for_recovery(self) -> None:
        scenario = replace(default_scenario(), writer_idempotent=False)

        bundle = run_release(scenario)

        self.assertFalse(bundle["release_ready"])
        self.assertEqual(2, bundle["decisions"]["fault"]["payload"]["side_effects"])

    def test_property_bug_and_fake_drift_are_real_failures(self) -> None:
        scenario = replace(
            default_scenario(),
            clamp_lower_bound=None,
            fake_answer="refunds are never available",
        )

        bundle = run_release(scenario)

        self.assertFalse(bundle["decisions"]["property"]["passed"])
        self.assertFalse(bundle["decisions"]["double"]["passed"])

    def test_advisory_finding_changes_security_decision(self) -> None:
        scenario = default_scenario()
        finding = SecurityFinding("TRAINING-2026-0001", "dependency", "high")
        observations = tuple(
            ScannerObservation(item.scanner, item.source_revision, item.completed, (finding,))
            if item.scanner == "dependencies"
            else item
            for item in scenario.security_observations
        )

        bundle = run_release(replace(scenario, security_observations=observations))

        self.assertFalse(bundle["release_ready"])
        self.assertIn(
            "finding TRAINING-2026-0001 is high (blocked at high)",
            bundle["decisions"]["security"]["payload"]["violations"],
        )

    def test_canary_regression_consumes_shadow_output_then_rolls_back(self) -> None:
        scenario = replace(
            default_scenario(),
            canary_observation=RolloutObservation(1_200, 0.03, 650.0, 0.86),
        )

        bundle = run_release(scenario)

        self.assertEqual(["shadow", "canary", "rollback"], bundle["rollout_path"])
        self.assertFalse(bundle["decisions"]["rollout"]["passed"])
        self.assertFalse(bundle["release_ready"])

    def test_stale_evidence_blocks_even_when_decisions_pass(self) -> None:
        scenario = replace(default_scenario(), produced_at_s=NOW_S - 3_601)

        bundle = run_release(scenario)

        self.assertTrue(all(item["passed"] for item in bundle["decisions"].values()))
        self.assertFalse(bundle["release_ready"])
        self.assertTrue(all("evidence stale:" in reason for reason in bundle["violations"]))

    def test_eval_output_perturbation_is_not_hidden_by_other_green_checks(self) -> None:
        scenario = replace(
            default_scenario(),
            eval_outputs=("wrong", "wrong", "exported data is delivered as json"),
        )

        bundle = run_release(scenario)

        self.assertAlmostEqual(1 / 3, bundle["decisions"]["eval"]["payload"]["quality"])
        self.assertFalse(bundle["release_ready"])


if __name__ == "__main__":
    unittest.main()
