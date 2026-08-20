"""Make shadow, canary, promotion, and rollback decisions from telemetry.

The rollout policy is fixed before telemetry arrives. Shadow traffic must not
produce external side effects. Safety regressions outrank insufficient sample
volume, while passing observations with too little volume hold at the current
stage. Equality at a threshold passes; only values beyond a bound fail.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite


class RolloutStage(str, Enum):
    """Ordered deployment stages plus the recovery state."""

    SHADOW = "shadow"
    CANARY = "canary"
    FULL = "full"
    ROLLBACK = "rollback"


@dataclass(frozen=True)
class RolloutObservation:
    """Windowed rollout measurements and externally observed side effects."""

    requests: int
    error_rate: float
    p95_latency_ms: float
    quality_score: float
    external_side_effects: int = 0


@dataclass(frozen=True)
class RolloutPolicy:
    """Independent SLO, quality, volume, and shadow-isolation requirements."""

    minimum_requests: int
    max_error_rate: float
    max_p95_latency_ms: float
    min_quality_score: float
    max_shadow_side_effects: int = 0


@dataclass(frozen=True)
class RolloutDecision:
    """Next stage, action, and all reasons contributing to the decision."""

    next_stage: RolloutStage
    action: str
    reasons: tuple[str, ...]


def decide_rollout(
    stage: RolloutStage,
    observation: RolloutObservation,
    policy: RolloutPolicy,
    *,
    rollback_verified: bool,
) -> RolloutDecision:
    """Advance, hold, block, or roll back one stage from observed telemetry.

    When several metrics fail, all are reported in fixed error, latency, quality,
    then side-effect order. A verified rollback wins over any promotion path.
    Rollback is required from any active stage when a safety threshold fails.
    """

    numeric = (observation.error_rate, observation.p95_latency_ms, observation.quality_score)
    if observation.requests < 0 or observation.external_side_effects < 0:
        raise ValueError("counts cannot be negative")
    if not all(isfinite(value) for value in numeric):
        raise ValueError("rollout measurements must be finite")
    if not 0 <= observation.error_rate <= 1 or not 0 <= observation.quality_score <= 1:
        raise ValueError("rates and scores must be between zero and one")

    failures: list[str] = []
    if observation.error_rate > policy.max_error_rate:
        failures.append(
            f"error rate {observation.error_rate:.4f} above {policy.max_error_rate:.4f}"
        )
    if observation.p95_latency_ms > policy.max_p95_latency_ms:
        failures.append(
            f"p95 latency {observation.p95_latency_ms:.2f} ms above "
            f"{policy.max_p95_latency_ms:.2f} ms"
        )
    if observation.quality_score < policy.min_quality_score:
        failures.append(
            f"quality {observation.quality_score:.4f} below {policy.min_quality_score:.4f}"
        )
    if stage == RolloutStage.SHADOW and (
        observation.external_side_effects > policy.max_shadow_side_effects
    ):
        failures.append(
            f"shadow side effects {observation.external_side_effects} above "
            f"{policy.max_shadow_side_effects}"
        )

    if failures:
        if rollback_verified:
            return RolloutDecision(RolloutStage.ROLLBACK, "rollback", tuple(failures))
        return RolloutDecision(
            stage,
            "blocked",
            tuple(failures + ["rollback path is not verified"]),
        )
    if observation.requests < policy.minimum_requests:
        return RolloutDecision(
            stage,
            "hold",
            (f"requests {observation.requests} below {policy.minimum_requests}",),
        )
    if stage == RolloutStage.SHADOW:
        return RolloutDecision(RolloutStage.CANARY, "advance", ())
    if stage == RolloutStage.CANARY:
        return RolloutDecision(RolloutStage.FULL, "advance", ())
    return RolloutDecision(stage, "hold", (f"stage {stage.value} has no promotion target",))
