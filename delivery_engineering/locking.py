"""Audit core reproducibility properties of a ``pylock.toml`` document.

The current PyPA lock-file standard is defined by PEP 751. This teaching audit
checks lock version, environment coverage, package completeness, immutable VCS
commits, and artifact hashes. It does not implement Python dependency resolution
or evaluate environment-marker expressions; production installers must do both.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any


def normalize_name(name: str) -> str:
    """Apply Python's case-insensitive ``[-_.]+`` project-name normalization."""

    return re.sub(r"[-_.]+", "-", name).lower()


@dataclass(frozen=True)
class LockPolicy:
    """Independent dependency and target-environment requirements."""

    required_packages: frozenset[str]
    required_environments: frozenset[str]
    require_hashes: bool = True
    require_immutable_vcs: bool = True


@dataclass(frozen=True)
class LockDecision:
    """Reproducibility verdict and exact lock-file violations."""

    reproducible: bool
    violations: tuple[str, ...]


def _artifact_violations(package_name: str, package: dict[str, Any]) -> list[str]:
    violations: list[str] = []
    artifacts: list[dict[str, Any]] = []
    for key in ("wheels",):
        value = package.get(key, [])
        if isinstance(value, list):
            artifacts.extend(item for item in value if isinstance(item, dict))
    for key in ("sdist", "archive"):
        value = package.get(key)
        if isinstance(value, dict):
            artifacts.append(value)

    for artifact in artifacts:
        hashes = artifact.get("hashes")
        if not isinstance(hashes, dict) or not any(
            hashes.get(algorithm) for algorithm in ("sha256", "sha512")
        ):
            filename = artifact.get("name") or artifact.get("url") or "artifact"
            violations.append(f"package {package_name} {filename} lacks a strong hash")
    return violations


def audit_pylock(lock: dict[str, Any], policy: LockPolicy) -> LockDecision:
    """Compare a parsed lock document with independent reproducibility policy.

    Required environment markers are compared as canonical strings. That is an
    intentional teaching simplification, not semantic marker evaluation. Work is
    O(packages + artifacts + requirements), with no dependency graph traversal.
    """

    violations: list[str] = []
    if lock.get("lock-version") != "1.0":
        violations.append("lock-version must be 1.0")

    environments = lock.get("environments", [])
    environment_set = set(environments) if isinstance(environments, list) else set()
    for marker in sorted(policy.required_environments - environment_set):
        violations.append(f"missing environment: {marker}")

    packages = lock.get("packages")
    if not isinstance(packages, list):
        return LockDecision(False, tuple(violations + ["packages must be an array"]))

    by_name: dict[str, list[dict[str, Any]]] = {}
    seen_entries: set[str] = set()
    for package in packages:
        if not isinstance(package, dict) or not isinstance(package.get("name"), str):
            violations.append("every package must have a string name")
            continue
        raw_name = package["name"]
        name = normalize_name(raw_name)
        if raw_name != name:
            violations.append(f"package name {raw_name} is not normalized as {name}")
        by_name.setdefault(name, []).append(package)
        signature = json.dumps(package, sort_keys=True, default=str)
        if signature in seen_entries:
            violations.append(f"package {name} has an exact duplicate lock entry")
        seen_entries.add(signature)
        version = package.get("version")
        if version is not None and (
            not isinstance(version, str) or not version or any(c in version for c in "*<>=!~")
        ):
            violations.append(f"package {name} does not have an exact version")

        if policy.require_hashes:
            violations.extend(_artifact_violations(name, package))

        vcs = package.get("vcs")
        if policy.require_immutable_vcs and isinstance(vcs, dict):
            commit_id = vcs.get("commit-id")
            if not isinstance(commit_id, str) or not re.fullmatch(
                r"[0-9a-fA-F]{40,64}", commit_id
            ):
                violations.append(f"package {name} VCS commit-id is not immutable")

    required = {normalize_name(name) for name in policy.required_packages}
    for name in sorted(required - set(by_name)):
        violations.append(f"required package {name} is not locked")
    return LockDecision(reproducible=not violations, violations=tuple(violations))
