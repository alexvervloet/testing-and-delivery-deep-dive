"""Validate recorded SDK fixtures against an independent wire contract.

Fixtures are observations, not specifications. The contract below is supplied
separately so recording a malformed response cannot redefine what the test
expects. Unknown response fields are allowed by default to model forward-
compatible SDK readers; request fields remain strict by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


JSON_TYPES = {
    "array": list,
    "boolean": bool,
    "number": (int, float),
    "object": dict,
    "string": str,
}


@dataclass(frozen=True)
class FieldSpec:
    """Required name and JSON type for one object field."""

    name: str
    json_type: str
    required: bool = True


@dataclass(frozen=True)
class SDKContract:
    """Request and response requirements maintained outside recorded traffic."""

    name: str
    version: str
    request_fields: tuple[FieldSpec, ...]
    response_fields: tuple[FieldSpec, ...]
    allow_unknown_request_fields: bool = False
    allow_unknown_response_fields: bool = True


@dataclass(frozen=True)
class FixturePolicy:
    """Provenance and secret-handling requirements for recorded fixtures."""

    required_metadata: frozenset[str]
    forbidden_markers: tuple[str, ...]


@dataclass(frozen=True)
class ContractDecision:
    """Contract verdict with exact path-based violations."""

    passed: bool
    violations: tuple[str, ...]


def _matches_json_type(value: Any, json_type: str) -> bool:
    expected = JSON_TYPES.get(json_type)
    if expected is None:
        raise ValueError(f"unsupported JSON type: {json_type}")
    if json_type == "number" and isinstance(value, bool):
        return False
    return isinstance(value, expected)


def _validate_object(
    value: Any,
    specs: tuple[FieldSpec, ...],
    path: str,
    allow_unknown: bool,
) -> list[str]:
    if not isinstance(value, dict):
        return [f"{path} must be an object"]

    violations: list[str] = []
    known = {spec.name for spec in specs}
    for spec in specs:
        if spec.name not in value:
            if spec.required:
                violations.append(f"{path}.{spec.name} is required")
            continue
        if not _matches_json_type(value[spec.name], spec.json_type):
            violations.append(f"{path}.{spec.name} must be {spec.json_type}")
    if not allow_unknown:
        for name in sorted(set(value) - known):
            violations.append(f"{path}.{name} is not in the contract")
    return violations


def _walk_strings(value: Any, path: str = "$") -> tuple[tuple[str, str], ...]:
    strings: list[tuple[str, str]] = []
    if isinstance(value, str):
        strings.append((path, value))
    elif isinstance(value, dict):
        for key, item in value.items():
            strings.extend(_walk_strings(item, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            strings.extend(_walk_strings(item, f"{path}[{index}]"))
    return tuple(strings)


def validate_fixture(
    contract: SDKContract,
    fixture_policy: FixturePolicy,
    fixture: dict[str, Any],
) -> ContractDecision:
    """Validate fixture shape, provenance, and redaction.

    The fixture supplies observed request and response data. It never supplies
    required field names, accepted types, metadata requirements, or forbidden
    secret markers; those come from the two independent policy objects.
    """

    violations = _validate_object(
        fixture.get("request"),
        contract.request_fields,
        "$.request",
        contract.allow_unknown_request_fields,
    )
    violations.extend(
        _validate_object(
            fixture.get("response"),
            contract.response_fields,
            "$.response",
            contract.allow_unknown_response_fields,
        )
    )

    metadata = fixture.get("metadata")
    if not isinstance(metadata, dict):
        violations.append("$.metadata must be an object")
    else:
        for name in sorted(fixture_policy.required_metadata - set(metadata)):
            violations.append(f"$.metadata.{name} is required")
        if metadata.get("contract") != f"{contract.name}@{contract.version}":
            violations.append("$.metadata.contract identifies the wrong contract")

    for path, text in _walk_strings(fixture):
        for marker in fixture_policy.forbidden_markers:
            if marker and marker in text:
                violations.append(f"{path} contains forbidden marker {marker!r}")

    return ContractDecision(passed=not violations, violations=tuple(violations))
