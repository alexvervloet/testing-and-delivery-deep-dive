"""Tests for cross-artifact compatibility decisions."""

from __future__ import annotations

import unittest

from delivery_engineering.compatibility import (
    CompatibilityPolicy,
    IndexBuild,
    ModelBuild,
    PromptBuild,
    ReleaseCandidate,
    evaluate_compatibility,
)


def candidate(*, context_tokens: int = 16_384, schema: str = "chunks-v3") -> ReleaseCandidate:
    return ReleaseCandidate(
        prompt=PromptBuild("support-v7", frozenset({"tools", "json"}), 12_000),
        model=ModelBuild("model-a", frozenset({"tools", "json", "vision"}), context_tokens),
        index=IndexBuild("idx-42", 1_536, schema),
        sdk_contract_version="responses-v2",
    )


class CompatibilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = CompatibilityPolicy(
            required_prompt_version="support-v7",
            allowed_models=frozenset({"model-a"}),
            required_index_schema="chunks-v3",
            required_embedding_dimensions=1_536,
            required_sdk_contract_version="responses-v2",
            context_headroom_tokens=4_000,
        )

    def test_exact_candidate_is_compatible(self) -> None:
        self.assertTrue(evaluate_compatibility(self.policy, candidate()).compatible)

    def test_context_at_bound_passes_and_below_bound_fails(self) -> None:
        at_bound = evaluate_compatibility(self.policy, candidate(context_tokens=16_000))
        below = evaluate_compatibility(self.policy, candidate(context_tokens=15_999))

        self.assertTrue(at_bound.compatible)
        self.assertEqual(
            ("model context 15999 tokens below required 16000 tokens",),
            below.violations,
        )

    def test_index_perturbation_changes_real_decision(self) -> None:
        decision = evaluate_compatibility(self.policy, candidate(schema="chunks-v2"))

        self.assertFalse(decision.compatible)
        self.assertEqual(
            ("index schema chunks-v2 != required chunks-v3",),
            decision.violations,
        )

    def test_missing_model_feature_is_named(self) -> None:
        incompatible = candidate()
        incompatible = ReleaseCandidate(
            prompt=incompatible.prompt,
            model=ModelBuild("model-a", frozenset({"tools"}), 16_384),
            index=incompatible.index,
            sdk_contract_version=incompatible.sdk_contract_version,
        )

        decision = evaluate_compatibility(self.policy, incompatible)

        self.assertEqual(("model lacks features: json",), decision.violations)

    def test_only_explicit_star_is_a_wildcard(self) -> None:
        wildcard = type(self.policy)(
            required_prompt_version=self.policy.required_prompt_version,
            allowed_models=frozenset({"*"}),
            required_index_schema=self.policy.required_index_schema,
            required_embedding_dimensions=self.policy.required_embedding_dimensions,
            required_sdk_contract_version=self.policy.required_sdk_contract_version,
            context_headroom_tokens=self.policy.context_headroom_tokens,
        )
        prefixed = type(wildcard)(
            **{**wildcard.__dict__, "allowed_models": frozenset({"model-*"})}
        )

        self.assertTrue(evaluate_compatibility(wildcard, candidate()).compatible)
        self.assertIn("model model-a is not approved", evaluate_compatibility(prefixed, candidate()).violations)


if __name__ == "__main__":
    unittest.main()
