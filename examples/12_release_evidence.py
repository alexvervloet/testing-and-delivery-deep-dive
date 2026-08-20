"""Lesson 12: bind fresh evidence to the exact candidate being released.

Predict: can unit evidence for prompt v6 release a prompt v7 candidate?
Run: ``python examples/12_release_evidence.py``
Inspect: subject digest, source revision, freshness, coverage, deterministic order.
Takeaway: a passing check without lineage is not release evidence.
Next: ``hands_on/release_candidate.py`` runs the complete evidence pipeline.
"""

from delivery_engineering.evidence import (
    EvidencePolicy,
    build_bundle,
    digest_json,
    evaluate_evidence,
    make_evidence,
)


candidate = {"app": "support", "prompt": "v7", "model": "model-a", "index": "idx-42"}
old_candidate = {**candidate, "prompt": "v6"}
now_s = 1_800_000_000
policy = EvidencePolicy(
    frozenset({"unit", "eval"}),
    digest_json(candidate),
    "candidate-abc123",
    max_age_s=3_600,
)


def record(kind: str, subject):
    return make_evidence(
        kind=kind,
        subject=subject,
        source_revision="candidate-abc123",
        produced_at_s=now_s - 60,
        passed=True,
        payload={"observed": kind, "count": 63},
    )


wrong = (record("unit", old_candidate), record("eval", candidate))
right = (record("unit", candidate), record("eval", candidate))
wrong_decision = evaluate_evidence(policy, wrong, now_s=now_s)
right_decision = evaluate_evidence(policy, right, now_s=now_s)

print("Mixed candidate lineage:", wrong_decision)
print("Exact candidate lineage:", right_decision)
print("Bundle kinds:", [item["kind"] for item in build_bundle(right_decision, right)["evidence"]])
print("Takeaway: the subject digest makes passing evidence non-transferable.")
