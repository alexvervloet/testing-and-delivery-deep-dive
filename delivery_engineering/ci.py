"""Compare an observed CI matrix with independently supported environments.

Declaring ``requires-python`` is a promise, not evidence. A CI gate must execute
the minimum supported runtime and every other required operating-system and mode
combination. Required cells and observed jobs are separate inputs so a workflow
cannot pass merely by reporting that all jobs it happened to run succeeded.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class MatrixCell:
    """One required or observed OS, Python, and execution-mode combination."""

    operating_system: str
    python_version: str
    mode: str


@dataclass(frozen=True)
class JobObservation:
    """Observed result of one exact matrix cell."""

    cell: MatrixCell
    succeeded: bool
    run_id: str


@dataclass(frozen=True)
class CIMatrixPolicy:
    """Support promise expressed as exact required cells."""

    required_cells: frozenset[MatrixCell]


@dataclass(frozen=True)
class CIDecision:
    """Coverage verdict with missing, failed, or ambiguous cells."""

    passed: bool
    violations: tuple[str, ...]


def _label(cell: MatrixCell) -> str:
    return f"{cell.operating_system}/python-{cell.python_version}/{cell.mode}"


def evaluate_ci_matrix(
    policy: CIMatrixPolicy,
    observations: tuple[JobObservation, ...],
) -> CIDecision:
    """Require exactly one successful observation for each supported cell.

    Extra jobs are permitted. Multiple observations for the same required cell
    are rejected because selecting a convenient rerun would hide flakiness; a
    production aggregator should instead identify the authoritative workflow run.
    Complexity is O(required cells + observations).
    """

    by_cell: dict[MatrixCell, list[JobObservation]] = {}
    for observation in observations:
        by_cell.setdefault(observation.cell, []).append(observation)

    violations: list[str] = []
    for cell in sorted(policy.required_cells):
        jobs = by_cell.get(cell, [])
        label = _label(cell)
        if not jobs:
            violations.append(f"missing CI cell: {label}")
        elif len(jobs) > 1:
            violations.append(f"duplicate CI cell: {label}")
        elif not jobs[0].succeeded:
            violations.append(f"failed CI cell: {label} (run {jobs[0].run_id})")
    return CIDecision(passed=not violations, violations=tuple(violations))
