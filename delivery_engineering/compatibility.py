"""Check prompt, model, index, and SDK compatibility before deployment.

Versions are not interchangeable labels. A prompt requires model features and
context capacity, retrieval expects a specific index shape, and application code
expects an SDK wire contract. The release policy defines accepted versions
separately from the candidate it judges.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PromptBuild:
    """Prompt artifact and the capabilities its tested path exercises."""

    version: str
    required_features: frozenset[str]
    maximum_input_tokens: int


@dataclass(frozen=True)
class ModelBuild:
    """Deployed model identity, features, and context-window capacity in tokens."""

    identifier: str
    features: frozenset[str]
    context_window_tokens: int


@dataclass(frozen=True)
class IndexBuild:
    """Retrieval index artifact with vector dimensions and schema version."""

    revision: str
    embedding_dimensions: int
    schema_version: str


@dataclass(frozen=True)
class ReleaseCandidate:
    """Four artifacts that must have been tested as one deployable candidate."""

    prompt: PromptBuild
    model: ModelBuild
    index: IndexBuild
    sdk_contract_version: str


@dataclass(frozen=True)
class CompatibilityPolicy:
    """Independently approved artifact requirements.

    ``allowed_models={"*"}`` explicitly permits any model identifier. No other
    wildcard or prefix matching occurs, avoiding accidental compatibility.
    """

    required_prompt_version: str
    allowed_models: frozenset[str]
    required_index_schema: str
    required_embedding_dimensions: int
    required_sdk_contract_version: str
    context_headroom_tokens: int


@dataclass(frozen=True)
class CompatibilityDecision:
    """Compatibility verdict with one reason per mismatched dimension."""

    compatible: bool
    violations: tuple[str, ...]


def evaluate_compatibility(
    policy: CompatibilityPolicy,
    candidate: ReleaseCandidate,
) -> CompatibilityDecision:
    """Compare a complete candidate with the approved compatibility policy.

    The decision checks artifact identity, model capabilities, context capacity
    in tokens, index schema and dimensions, and the SDK wire-contract version.
    Every mismatch remains visible rather than selecting one convenient headline.
    """

    if policy.context_headroom_tokens < 0:
        raise ValueError("context_headroom_tokens cannot be negative")
    violations: list[str] = []
    if candidate.prompt.version != policy.required_prompt_version:
        violations.append(
            f"prompt {candidate.prompt.version} != required {policy.required_prompt_version}"
        )
    if "*" not in policy.allowed_models and candidate.model.identifier not in policy.allowed_models:
        violations.append(f"model {candidate.model.identifier} is not approved")

    missing_features = candidate.prompt.required_features - candidate.model.features
    if missing_features:
        violations.append(f"model lacks features: {', '.join(sorted(missing_features))}")

    required_context = (
        candidate.prompt.maximum_input_tokens + policy.context_headroom_tokens
    )
    if candidate.model.context_window_tokens < required_context:
        violations.append(
            f"model context {candidate.model.context_window_tokens} tokens below "
            f"required {required_context} tokens"
        )
    if candidate.index.schema_version != policy.required_index_schema:
        violations.append(
            f"index schema {candidate.index.schema_version} != required "
            f"{policy.required_index_schema}"
        )
    if candidate.index.embedding_dimensions != policy.required_embedding_dimensions:
        violations.append(
            f"index dimensions {candidate.index.embedding_dimensions} != required "
            f"{policy.required_embedding_dimensions}"
        )
    if candidate.sdk_contract_version != policy.required_sdk_contract_version:
        violations.append(
            f"SDK contract {candidate.sdk_contract_version} != required "
            f"{policy.required_sdk_contract_version}"
        )
    return CompatibilityDecision(
        compatible=not violations,
        violations=tuple(violations),
    )
