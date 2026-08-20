"""Classify test evidence and decide whether a portfolio is complete.

An AI release needs several kinds of evidence because each catches a different
failure. Unit tests check local code, evals check task quality, contract tests
check integration shapes, and load or fault tests check operational behavior.
The policy is intentionally a separate input from the observed results.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvidenceResult:
    """One observed check result from a named evidence class."""

    kind: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class PortfolioPolicy:
    """Evidence classes that an owner independently requires for release."""

    required_kinds: frozenset[str]


@dataclass(frozen=True)
class PortfolioDecision:
    """Completeness decision and stable, machine-readable reasons."""

    ready: bool
    violations: tuple[str, ...]


def evaluate_portfolio(
    policy: PortfolioPolicy,
    results: tuple[EvidenceResult, ...],
) -> PortfolioDecision:
    """Compare observed results with independently declared requirements.

    Every required evidence kind must occur exactly once. A missing result, a
    failed result, or duplicate results make the portfolio not ready. Extra
    evidence is allowed because teams often collect more than the minimum.
    """

    by_kind: dict[str, list[EvidenceResult]] = {}
    for result in results:
        by_kind.setdefault(result.kind, []).append(result)

    violations: list[str] = []
    for kind in sorted(policy.required_kinds):
        observations = by_kind.get(kind, [])
        if not observations:
            violations.append(f"missing evidence: {kind}")
        elif len(observations) > 1:
            violations.append(f"duplicate evidence: {kind}")
        elif not observations[0].passed:
            violations.append(f"failed evidence: {kind}: {observations[0].detail}")

    return PortfolioDecision(ready=not violations, violations=tuple(violations))
