"""Turn request events into load evidence with explicit units.

Event timestamps are elapsed seconds from one monotonic clock. Per-request
latency is reported in milliseconds, throughput in requests per second, and
error rate as a ratio from 0 to 1. The gate policy is independent of the events.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, isfinite


@dataclass(frozen=True)
class RequestEvent:
    """One completed request observed during a load test."""

    started_s: float
    finished_s: float
    succeeded: bool


@dataclass(frozen=True)
class LoadSummary:
    """Derived load measurements with names that encode their units."""

    requests: int
    span_s: float
    throughput_rps: float
    p95_latency_ms: float
    error_rate: float


@dataclass(frozen=True)
class LoadPolicy:
    """Independent service thresholds; equality is accepted at every bound."""

    min_throughput_rps: float
    max_p95_latency_ms: float
    max_error_rate: float


@dataclass(frozen=True)
class LoadDecision:
    """Load-test verdict with observed values in every failure reason."""

    passed: bool
    violations: tuple[str, ...]


def nearest_rank_percentile(values: tuple[float, ...], percentile: float) -> float:
    """Return the nearest-rank percentile for a nonempty numeric sample.

    After sorting ``n`` observations, rank is ``ceil(percentile * n)`` using
    one-based indexing. Percentile must be in (0, 1]. This definition makes the
    boundary behavior explicit rather than delegating it to a library default.
    """

    if not values:
        raise ValueError("percentile requires at least one observation")
    if not 0 < percentile <= 1:
        raise ValueError("percentile must be in (0, 1]")
    if not all(isfinite(value) for value in values):
        raise ValueError("percentile values must be finite")
    ordered = sorted(values)
    return ordered[ceil(percentile * len(ordered)) - 1]


def summarize_load(events: tuple[RequestEvent, ...]) -> LoadSummary:
    """Derive throughput, nearest-rank p95 latency, and error ratio from events."""

    if not events:
        raise ValueError("load summary requires at least one request")
    for event in events:
        if not isfinite(event.started_s) or not isfinite(event.finished_s):
            raise ValueError("event timestamps must be finite seconds")
        if event.finished_s < event.started_s:
            raise ValueError("request cannot finish before it starts")

    span_s = max(event.finished_s for event in events) - min(
        event.started_s for event in events
    )
    if span_s <= 0:
        raise ValueError("load-test span must be positive")
    latencies_ms = tuple(
        (event.finished_s - event.started_s) * 1_000 for event in events
    )
    failures = sum(not event.succeeded for event in events)
    return LoadSummary(
        requests=len(events),
        span_s=span_s,
        throughput_rps=len(events) / span_s,
        p95_latency_ms=nearest_rank_percentile(latencies_ms, 0.95),
        error_rate=failures / len(events),
    )


def evaluate_load(policy: LoadPolicy, summary: LoadSummary) -> LoadDecision:
    """Compare observed load measurements with fixed release thresholds.

    Throughput is a minimum, while p95 latency and error ratio are maxima.
    Equality passes at all three boundaries. Reasons retain both observed and
    required values with their units so callers do not reinterpret the result.
    """

    violations: list[str] = []
    if summary.throughput_rps < policy.min_throughput_rps:
        violations.append(
            f"throughput {summary.throughput_rps:.2f} rps below "
            f"{policy.min_throughput_rps:.2f} rps"
        )
    if summary.p95_latency_ms > policy.max_p95_latency_ms:
        violations.append(
            f"p95 latency {summary.p95_latency_ms:.2f} ms above "
            f"{policy.max_p95_latency_ms:.2f} ms"
        )
    if summary.error_rate > policy.max_error_rate:
        violations.append(
            f"error rate {summary.error_rate:.4f} above {policy.max_error_rate:.4f}"
        )
    return LoadDecision(passed=not violations, violations=tuple(violations))
