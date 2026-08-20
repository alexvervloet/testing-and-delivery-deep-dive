"""Turn independent scanner observations into a security release decision.

A scanner's successful exit proves only that the scanner ran. Findings are
evaluated against a separately maintained severity and license policy, and every
required scanner must be present exactly once. An empty result is evidence about
that scanner and revision, not proof that the release has no vulnerabilities.
"""

from __future__ import annotations

from dataclasses import dataclass


SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


@dataclass(frozen=True)
class SecurityFinding:
    """One scanner finding; license is populated for dependency-license findings."""

    identifier: str
    category: str
    severity: str
    package: str | None = None
    license: str | None = None


@dataclass(frozen=True)
class ScannerObservation:
    """Observed scanner completion and findings for one source revision."""

    scanner: str
    source_revision: str
    completed: bool
    findings: tuple[SecurityFinding, ...]


@dataclass(frozen=True)
class SecurityPolicy:
    """Required scanners and independently blocked risk thresholds."""

    required_scanners: frozenset[str]
    block_at_or_above: str
    blocked_licenses: frozenset[str]
    required_source_revision: str


@dataclass(frozen=True)
class SecurityDecision:
    """Security gate result with stable reasons."""

    passed: bool
    violations: tuple[str, ...]


def evaluate_security(
    policy: SecurityPolicy,
    observations: tuple[ScannerObservation, ...],
) -> SecurityDecision:
    """Require scanner coverage and compare findings with fixed policy.

    Findings from extra scanners are still evaluated: additional evidence must
    not become a way to hide a known issue. Work is linear in scanner reports and
    findings. Unknown severities are rejected instead of silently downgraded.
    """

    if policy.block_at_or_above not in SEVERITY_ORDER:
        raise ValueError(f"unknown policy severity: {policy.block_at_or_above}")
    by_scanner: dict[str, list[ScannerObservation]] = {}
    for observation in observations:
        by_scanner.setdefault(observation.scanner, []).append(observation)

    violations: list[str] = []
    for scanner in sorted(policy.required_scanners):
        reports = by_scanner.get(scanner, [])
        if not reports:
            violations.append(f"missing scanner: {scanner}")
        elif len(reports) > 1:
            violations.append(f"duplicate scanner report: {scanner}")

    threshold = SEVERITY_ORDER[policy.block_at_or_above]
    for observation in sorted(observations, key=lambda item: item.scanner):
        if observation.source_revision != policy.required_source_revision:
            violations.append(
                f"scanner {observation.scanner} inspected {observation.source_revision}, "
                f"not {policy.required_source_revision}"
            )
        if not observation.completed:
            violations.append(f"scanner did not complete: {observation.scanner}")
        for finding in sorted(observation.findings, key=lambda item: item.identifier):
            severity = SEVERITY_ORDER.get(finding.severity)
            if severity is None:
                violations.append(
                    f"finding {finding.identifier} has unknown severity {finding.severity}"
                )
            elif severity >= threshold:
                violations.append(
                    f"finding {finding.identifier} is {finding.severity} "
                    f"(blocked at {policy.block_at_or_above})"
                )
            if finding.license in policy.blocked_licenses:
                package = finding.package or "unknown package"
                violations.append(
                    f"package {package} uses blocked license {finding.license}"
                )
    return SecurityDecision(passed=not violations, violations=tuple(violations))
