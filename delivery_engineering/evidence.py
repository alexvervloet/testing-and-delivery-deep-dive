"""Bind release evidence to a subject, source revision, payload, and time.

Passing checks are useful only if they describe the candidate being released and
are recent enough for the policy. Content digests preserve that lineage. This is
a teaching-sized evidence bundle, not a cryptographic signature or a SLSA
provenance implementation; a production builder should emit signed attestations
from a hardened build platform.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from typing import Any


def digest_json(value: Any) -> str:
    """Return a SHA-256 digest of canonical JSON-compatible data."""

    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


@dataclass(frozen=True)
class EvidenceRecord:
    """One normalized result bound to its subject and producing revision."""

    kind: str
    subject_digest: str
    source_revision: str
    produced_at_s: int
    passed: bool
    payload_digest: str


@dataclass(frozen=True)
class EvidencePolicy:
    """Independent coverage, lineage, and freshness requirements."""

    required_kinds: frozenset[str]
    expected_subject_digest: str
    required_source_revision: str
    max_age_s: int


@dataclass(frozen=True)
class ReleaseDecision:
    """Final evidence decision and stable violations."""

    releasable: bool
    violations: tuple[str, ...]


def make_evidence(
    *,
    kind: str,
    subject: Any,
    source_revision: str,
    produced_at_s: int,
    passed: bool,
    payload: Any,
) -> EvidenceRecord:
    """Create a record from actual subject and payload values exactly once."""

    return EvidenceRecord(
        kind=kind,
        subject_digest=digest_json(subject),
        source_revision=source_revision,
        produced_at_s=produced_at_s,
        passed=passed,
        payload_digest=digest_json(payload),
    )


def evaluate_evidence(
    policy: EvidencePolicy,
    records: tuple[EvidenceRecord, ...],
    *,
    now_s: int,
) -> ReleaseDecision:
    """Require one fresh, passing, correctly bound record of every evidence kind.

    Age is ``now_s - produced_at_s`` in seconds. Evidence exactly at the maximum
    age passes; future evidence fails. Extra evidence is retained but does not
    redefine required coverage. Complexity is O(records + required kinds).
    """

    if policy.max_age_s < 0:
        raise ValueError("max_age_s cannot be negative")
    by_kind: dict[str, list[EvidenceRecord]] = {}
    for record in records:
        by_kind.setdefault(record.kind, []).append(record)

    violations: list[str] = []
    for kind in sorted(policy.required_kinds):
        matching = by_kind.get(kind, [])
        if not matching:
            violations.append(f"missing evidence: {kind}")
            continue
        if len(matching) > 1:
            violations.append(f"duplicate evidence: {kind}")
            continue
        record = matching[0]
        if not record.passed:
            violations.append(f"evidence failed: {kind}")
        if record.subject_digest != policy.expected_subject_digest:
            violations.append(f"evidence subject mismatch: {kind}")
        if record.source_revision != policy.required_source_revision:
            violations.append(f"evidence source mismatch: {kind}")
        age_s = now_s - record.produced_at_s
        if age_s < 0:
            violations.append(f"evidence is from the future: {kind}")
        elif age_s > policy.max_age_s:
            violations.append(
                f"evidence stale: {kind} age {age_s}s above {policy.max_age_s}s"
            )
    return ReleaseDecision(releasable=not violations, violations=tuple(violations))


def build_bundle(
    decision: ReleaseDecision,
    records: tuple[EvidenceRecord, ...],
) -> dict[str, Any]:
    """Return a deterministic JSON-compatible bundle sorted by evidence kind."""

    return {
        "release_ready": decision.releasable,
        "violations": list(decision.violations),
        "evidence": [
            asdict(record)
            for record in sorted(
                records,
                key=lambda item: (item.kind, item.source_revision, item.produced_at_s),
            )
        ],
    }
