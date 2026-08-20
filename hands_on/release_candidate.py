"""Build a deterministic release-evidence bundle from real course decisions.

Run from the repository root after setup:

    python hands_on/release_candidate.py

The capstone keeps candidate stimuli, independent release requirements, observed
decisions, and evidence lineage separate. Its default scenario is benign and
writes ``release-evidence.json``. Tests perturb real inputs to prove that missing
CI coverage, contract drift, non-idempotent recovery, incompatibility, security
findings, and rollout regressions all change the final decision.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass
from enum import Enum
import json
from pathlib import Path
import tomllib
from typing import Any

from delivery_engineering.ci import CIMatrixPolicy, JobObservation, MatrixCell, evaluate_ci_matrix
from delivery_engineering.compatibility import (
    CompatibilityPolicy,
    IndexBuild,
    ModelBuild,
    PromptBuild,
    ReleaseCandidate,
    evaluate_compatibility,
)
from delivery_engineering.contracts import (
    FieldSpec,
    FixturePolicy,
    SDKContract,
    validate_fixture,
)
from delivery_engineering.doubles import DeterministicModelFake
from delivery_engineering.evidence import (
    EvidencePolicy,
    build_bundle,
    digest_json,
    evaluate_evidence,
    make_evidence,
)
from delivery_engineering.faults import (
    FaultPoint,
    RetryPolicy,
    ScriptedWriter,
    run_write_with_retries,
)
from delivery_engineering.load import LoadPolicy, RequestEvent, evaluate_load, summarize_load
from delivery_engineering.locking import LockPolicy, audit_pylock
from delivery_engineering.portfolio import EvidenceResult, PortfolioPolicy, evaluate_portfolio
from delivery_engineering.properties import integers, run_integer_property
from delivery_engineering.rollouts import (
    RolloutObservation,
    RolloutPolicy,
    RolloutStage,
    decide_rollout,
)
from delivery_engineering.security import ScannerObservation, SecurityPolicy, evaluate_security


ROOT = Path(__file__).parents[1]
NOW_S = 1_800_000_000
SOURCE_REVISION = "candidate-abc123"

UNIT_CASES = (
    (" Model-A ", "model-a"),
    ("SUPPORT_V7", "support-v7"),
)
EVAL_REFERENCES = (
    "refunds are available within 30 days",
    "reset your password from account settings",
    "exported data is delivered as json",
)
EXPECTED_FAKE_ANSWER = "refunds are available within 30 days"

CONTRACT = SDKContract(
    "responses.create",
    "1",
    request_fields=(FieldSpec("model", "string"), FieldSpec("input", "array")),
    response_fields=(FieldSpec("id", "string"), FieldSpec("output", "array")),
)
FIXTURE_POLICY = FixturePolicy(
    frozenset({"contract", "recorded_at", "source_revision", "redaction"}),
    ("sk-live-", "Bearer "),
)
LOAD_POLICY = LoadPolicy(15.0, 120.0, 0.05)
RETRY_POLICY = RetryPolicy(3, 25, 2)
COMPATIBILITY_POLICY = CompatibilityPolicy(
    "support-v7",
    frozenset({"model-a"}),
    "chunks-v3",
    1_536,
    "responses-v2",
    4_000,
)
LOCK_POLICY = LockPolicy(
    required_packages=frozenset(),
    required_environments=frozenset({"python_version >= '3.11'"}),
)
MINIMUM_CELL = MatrixCell("ubuntu", "3.11", "offline")
CURRENT_CELL = MatrixCell("ubuntu", "3.14", "offline")
CI_POLICY = CIMatrixPolicy(frozenset({MINIMUM_CELL, CURRENT_CELL}))
SECURITY_POLICY = SecurityPolicy(
    frozenset({"dependencies", "secrets", "code"}),
    "high",
    frozenset({"AGPL-3.0-only"}),
    SOURCE_REVISION,
)
ROLLOUT_POLICY = RolloutPolicy(1_000, 0.01, 500.0, 0.90)
REQUIRED_EVIDENCE = frozenset(
    {
        "unit",
        "eval",
        "contract",
        "property",
        "double",
        "load",
        "fault",
        "compatibility",
        "lock",
        "ci",
        "security",
        "rollout",
    }
)


@dataclass(frozen=True)
class ReleaseScenario:
    """Raw candidate artifacts and deterministic observations, never expectations."""

    source_revision: str
    candidate: ReleaseCandidate
    eval_outputs: tuple[str, ...]
    contract_fixture: dict[str, Any]
    clamp_lower_bound: int | None
    fake_answer: str
    load_events: tuple[RequestEvent, ...]
    retry_faults: tuple[FaultPoint, ...]
    writer_idempotent: bool
    lock_document: dict[str, Any]
    ci_observations: tuple[JobObservation, ...]
    security_observations: tuple[ScannerObservation, ...]
    shadow_observation: RolloutObservation
    canary_observation: RolloutObservation
    rollback_verified: bool
    produced_at_s: int


def _normalize_identifier(value: str) -> str:
    """Normalize product identifiers; this is the code under the unit check."""

    return value.strip().lower().replace("_", "-")


def _json_ready(value: Any) -> Any:
    if is_dataclass(value):
        return _json_ready(asdict(value))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_ready(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return [_json_ready(item) for item in sorted(value, key=repr)]
    return value


def _candidate_subject(scenario: ReleaseScenario) -> dict[str, Any]:
    """Derive the single release identity consumed by every evidence record."""

    return {
        "source_revision": scenario.source_revision,
        "artifacts": _json_ready(scenario.candidate),
        "lock_digest": digest_json(scenario.lock_document),
    }


def default_scenario() -> ReleaseScenario:
    """Load the benign, fully offline candidate and synthetic observations."""

    fixture = json.loads((ROOT / "fixtures/sdk/responses_create.json").read_text())
    lock = tomllib.loads((ROOT / "pylock.toml").read_text())
    candidate = ReleaseCandidate(
        PromptBuild("support-v7", frozenset({"tools", "json"}), 12_000),
        ModelBuild("model-a", frozenset({"tools", "json"}), 16_384),
        IndexBuild("idx-42", 1_536, "chunks-v3"),
        "responses-v2",
    )
    load_events = tuple(
        RequestEvent(index * 0.05, index * 0.05 + 0.10, succeeded=index != 19)
        for index in range(20)
    )
    security = tuple(
        ScannerObservation(scanner, SOURCE_REVISION, True, ())
        for scanner in ("dependencies", "secrets", "code")
    )
    passing_rollout = RolloutObservation(1_000, 0.005, 300.0, 0.95)
    return ReleaseScenario(
        source_revision=SOURCE_REVISION,
        candidate=candidate,
        eval_outputs=EVAL_REFERENCES,
        contract_fixture=fixture,
        clamp_lower_bound=-100,
        fake_answer=EXPECTED_FAKE_ANSWER,
        load_events=load_events,
        retry_faults=(FaultPoint.AFTER_COMMIT,),
        writer_idempotent=True,
        lock_document=lock,
        ci_observations=(
            JobObservation(MINIMUM_CELL, True, "run-200"),
            JobObservation(CURRENT_CELL, True, "run-200"),
        ),
        security_observations=security,
        shadow_observation=passing_rollout,
        canary_observation=passing_rollout,
        rollback_verified=True,
        produced_at_s=NOW_S - 60,
    )


def _run_decisions(scenario: ReleaseScenario) -> tuple[dict[str, tuple[bool, Any]], list[str]]:
    """Execute every decision module and preserve upstream values for the bundle."""

    unit_actual = tuple((raw, _normalize_identifier(raw)) for raw, _expected in UNIT_CASES)
    unit_passed = all(
        actual == expected
        for (_raw, actual), (_required_raw, expected) in zip(unit_actual, UNIT_CASES, strict=True)
    )
    unit_payload = {"cases": unit_actual, "requirements": UNIT_CASES}

    eval_matches = tuple(
        actual.strip().lower() == expected
        for actual, expected in zip(scenario.eval_outputs, EVAL_REFERENCES, strict=False)
    )
    eval_quality = sum(eval_matches) / len(EVAL_REFERENCES)
    eval_passed = len(scenario.eval_outputs) == len(EVAL_REFERENCES) and eval_quality >= 0.90
    eval_payload = {"quality": eval_quality, "matches": eval_matches, "required": 0.90}

    contract = validate_fixture(CONTRACT, FIXTURE_POLICY, scenario.contract_fixture)

    def clamp(value: int) -> int:
        upper = min(value, 100)
        if scenario.clamp_lower_bound is None:
            return upper
        return max(scenario.clamp_lower_bound, upper)

    property_result = run_integer_property(
        integers(-250, 250),
        lambda value: -100 <= clamp(value) <= 100,
        seed=11,
        cases=100,
    )

    fake = DeterministicModelFake({"refund policy": scenario.fake_answer})
    fake_actual = fake.generate("refund policy")
    double_passed = fake_actual == EXPECTED_FAKE_ANSWER
    double_payload = {"actual": fake_actual, "required": EXPECTED_FAKE_ANSWER}

    load_summary = summarize_load(scenario.load_events)
    load = evaluate_load(LOAD_POLICY, load_summary)

    writer = ScriptedWriter(
        scenario.retry_faults,
        idempotent=scenario.writer_idempotent,
    )
    fault = run_write_with_retries(
        writer,
        idempotency_key="payment-42",
        payload="charge 10 USD",
        policy=RETRY_POLICY,
    )
    fault_passed = fault.succeeded and fault.side_effects == 1

    compatibility = evaluate_compatibility(COMPATIBILITY_POLICY, scenario.candidate)
    lock = audit_pylock(scenario.lock_document, LOCK_POLICY)
    ci = evaluate_ci_matrix(CI_POLICY, scenario.ci_observations)
    security = evaluate_security(SECURITY_POLICY, scenario.security_observations)

    shadow = decide_rollout(
        RolloutStage.SHADOW,
        scenario.shadow_observation,
        ROLLOUT_POLICY,
        rollback_verified=scenario.rollback_verified,
    )
    rollout_path = [RolloutStage.SHADOW.value, shadow.next_stage.value]
    final_rollout = shadow
    if shadow.next_stage == RolloutStage.CANARY:
        final_rollout = decide_rollout(
            shadow.next_stage,
            scenario.canary_observation,
            ROLLOUT_POLICY,
            rollback_verified=scenario.rollback_verified,
        )
        rollout_path.append(final_rollout.next_stage.value)
    rollout_passed = final_rollout.next_stage == RolloutStage.FULL
    rollout_payload = {
        "shadow": _json_ready(shadow),
        "final": _json_ready(final_rollout),
        "path": rollout_path,
    }

    decisions: dict[str, tuple[bool, Any]] = {
        "unit": (unit_passed, unit_payload),
        "eval": (eval_passed, eval_payload),
        "contract": (contract.passed, contract),
        "property": (property_result.passed, property_result),
        "double": (double_passed, double_payload),
        "load": (load.passed, {"summary": load_summary, "decision": load}),
        "fault": (fault_passed, fault),
        "compatibility": (compatibility.compatible, compatibility),
        "lock": (lock.reproducible, lock),
        "ci": (ci.passed, ci),
        "security": (security.passed, security),
        "rollout": (rollout_passed, rollout_payload),
    }
    return decisions, rollout_path


def run_release(scenario: ReleaseScenario | None = None) -> dict[str, Any]:
    """Run the evidence pipeline and return one deterministic release bundle."""

    scenario = scenario or default_scenario()
    decisions, rollout_path = _run_decisions(scenario)
    subject = _candidate_subject(scenario)

    portfolio_results = tuple(
        EvidenceResult(
            kind,
            passed,
            "pass" if passed else json.dumps(_json_ready(payload), sort_keys=True),
        )
        for kind, (passed, payload) in sorted(decisions.items())
    )
    portfolio = evaluate_portfolio(
        PortfolioPolicy(REQUIRED_EVIDENCE),
        portfolio_results,
    )

    records = tuple(
        make_evidence(
            kind=kind,
            subject=subject,
            source_revision=scenario.source_revision,
            produced_at_s=scenario.produced_at_s,
            passed=passed,
            payload=_json_ready(payload),
        )
        for kind, (passed, payload) in sorted(decisions.items())
    )
    evidence_policy = EvidencePolicy(
        REQUIRED_EVIDENCE,
        digest_json(subject),
        SOURCE_REVISION,
        max_age_s=3_600,
    )
    release = evaluate_evidence(evidence_policy, records, now_s=NOW_S)
    bundle = build_bundle(release, records)
    bundle["release_ready"] = portfolio.ready and release.releasable
    bundle["candidate"] = subject
    bundle["portfolio"] = _json_ready(portfolio)
    bundle["decisions"] = {
        kind: {"passed": passed, "payload": _json_ready(payload)}
        for kind, (passed, payload) in sorted(decisions.items())
    }
    bundle["rollout_path"] = rollout_path
    return bundle


def main() -> int:
    """Write the deterministic bundle and summarize its release decision."""

    bundle = run_release()
    output_path = ROOT / "release-evidence.json"
    output_path.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {output_path.name}")
    print("Release ready:", bundle["release_ready"])
    print("Rollout path:", " -> ".join(bundle["rollout_path"]))
    if bundle["violations"]:
        print("Violations:")
        for violation in bundle["violations"]:
            print(f"  - {violation}")
    return 0 if bundle["release_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
