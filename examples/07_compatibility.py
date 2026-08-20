"""Lesson 7: ship a tested prompt, model, index, and SDK as one candidate.

Predict: can a green prompt eval compensate for the wrong index schema?
Run: ``python examples/07_compatibility.py``
Inspect: a one-field index perturbation changes the real compatibility decision.
Takeaway: artifact compatibility is part of the release identity.
Next: ``examples/08_dependency_locking.py`` makes installation reproducible.
"""

from dataclasses import replace

from delivery_engineering.compatibility import (
    CompatibilityPolicy,
    IndexBuild,
    ModelBuild,
    PromptBuild,
    ReleaseCandidate,
    evaluate_compatibility,
)


policy = CompatibilityPolicy(
    required_prompt_version="support-v7",
    allowed_models=frozenset({"model-a"}),
    required_index_schema="chunks-v3",
    required_embedding_dimensions=1_536,
    required_sdk_contract_version="responses-v2",
    context_headroom_tokens=4_000,
)
candidate = ReleaseCandidate(
    PromptBuild("support-v7", frozenset({"tools", "json"}), 12_000),
    ModelBuild("model-a", frozenset({"tools", "json"}), 16_384),
    IndexBuild("idx-42", 1_536, "chunks-v3"),
    "responses-v2",
)
stale_index = replace(candidate, index=replace(candidate.index, schema_version="chunks-v2"))
tested_decision = evaluate_compatibility(policy, candidate)
stale_decision = evaluate_compatibility(policy, stale_index)

print("Tested tuple:", tested_decision)
print("Stale index tuple:", stale_decision)
print("Takeaway: do not hand deployment an artifact different from the tested tuple.")
