"""Lesson 11: shadow and canary stages buy evidence before full exposure.

Predict: does a passing 500-request canary promote when policy requires 1,000?
Run: ``python examples/11_staged_rollout.py``
Inspect: hold, advance, and rollback all consume the same fixed thresholds.
Takeaway: volume is evidence strength; regression is a recovery trigger.
Next: ``examples/12_release_evidence.py`` binds every result to the candidate.
"""

from delivery_engineering.rollouts import (
    RolloutObservation,
    RolloutPolicy,
    RolloutStage,
    decide_rollout,
)


policy = RolloutPolicy(1_000, 0.01, 500, 0.90)
between = RolloutObservation(500, 0.005, 300, 0.95)
enough = RolloutObservation(1_000, 0.005, 300, 0.95)
regressed = RolloutObservation(1_200, 0.03, 650, 0.86)

print(
    "Between zero and required volume:",
    decide_rollout(RolloutStage.CANARY, between, policy, rollback_verified=True),
)
print(
    "Enough passing evidence:",
    decide_rollout(RolloutStage.CANARY, enough, policy, rollback_verified=True),
)
print(
    "Regression:",
    decide_rollout(RolloutStage.CANARY, regressed, policy, rollback_verified=True),
)
print("Takeaway: a staged rollout is a stateful experiment with a tested exit path.")
