"""Exercise retries, idempotency, and bounded recovery state under faults.

The scripted writer can fail before or after committing a side effect. A failure
after commit models the dangerous case where the client did not receive the
response and retries. An after-commit fault applies on the deduplicated path too,
so a run can lose several responses in a row and still commit one effect.
Idempotency records are bounded by ``max_keys``; eviction means an extremely late
retry can produce another side effect, which is why a production retention window
must exceed the supported retry horizon.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from enum import Enum


class FaultPoint(str, Enum):
    """Where a scripted call fails relative to its durable side effect."""

    NONE = "none"
    BEFORE_COMMIT = "before_commit"
    AFTER_COMMIT = "after_commit"


class RetryableWriteError(RuntimeError):
    """A transient error whose commit status may be unknown to the caller."""


@dataclass(frozen=True)
class RetryPolicy:
    """Bounded retry schedule; delays are evidence only and are not slept."""

    max_attempts: int
    initial_delay_ms: int
    multiplier: int = 2

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        if self.initial_delay_ms < 0:
            raise ValueError("initial_delay_ms cannot be negative")
        if self.multiplier < 1:
            raise ValueError("multiplier must be at least one")


@dataclass(frozen=True)
class RetryEvidence:
    """Observed recovery result and side-effect count for this invocation."""

    succeeded: bool
    attempts: int
    delays_ms: tuple[int, ...]
    side_effects: int
    receipt: str | None
    error: str | None


class ScriptedWriter:
    """A deterministic write adapter with explicit idempotency-state bounds."""

    def __init__(
        self,
        faults: tuple[FaultPoint, ...],
        *,
        idempotent: bool,
        max_keys: int = 1_000,
    ) -> None:
        if max_keys < 1:
            raise ValueError("max_keys must be positive")
        self._faults = faults
        self._idempotent = idempotent
        self._max_keys = max_keys
        self._calls = 0
        self._receipts: OrderedDict[str, str] = OrderedDict()
        self._effects: list[tuple[str, str]] = []

    @property
    def effect_count(self) -> int:
        """Return total durable writes performed by this adapter."""

        return len(self._effects)

    @property
    def retained_keys(self) -> tuple[str, ...]:
        """Return bounded idempotency keys from least to most recently used."""

        return tuple(self._receipts)

    def write(self, idempotency_key: str, payload: str) -> str:
        """Perform one scripted write and return a stable receipt when deduplicated."""

        fault = self._faults[self._calls] if self._calls < len(self._faults) else FaultPoint.NONE
        self._calls += 1
        if fault == FaultPoint.BEFORE_COMMIT:
            raise RetryableWriteError("transient failure before commit")

        if self._idempotent and idempotency_key in self._receipts:
            self._receipts.move_to_end(idempotency_key)
            receipt = self._receipts[idempotency_key]
            if fault == FaultPoint.AFTER_COMMIT:
                # A deduplicated reply can be lost just like the first one. No new
                # effect is committed, so the effect count stays flat across the
                # loss; that flatness is the property idempotency actually buys.
                raise RetryableWriteError("deduplicated response lost after commit")
            return receipt

        receipt = f"write-{len(self._effects) + 1}"
        self._effects.append((idempotency_key, payload))
        if self._idempotent:
            self._receipts[idempotency_key] = receipt
            self._receipts.move_to_end(idempotency_key)
            while len(self._receipts) > self._max_keys:
                self._receipts.popitem(last=False)

        if fault == FaultPoint.AFTER_COMMIT:
            raise RetryableWriteError("response lost after commit")
        return receipt


def run_write_with_retries(
    writer: ScriptedWriter,
    *,
    idempotency_key: str,
    payload: str,
    policy: RetryPolicy,
) -> RetryEvidence:
    """Run a bounded retry state machine and observe its actual side effects.

    The function records planned delays instead of sleeping. It measures durable
    effects before and after this invocation, so eventual response success cannot
    conceal a duplicate commit caused by an ambiguous after-commit failure.
    """

    starting_effects = writer.effect_count
    delays: list[int] = []
    last_error: str | None = None
    for attempt in range(1, policy.max_attempts + 1):
        try:
            receipt = writer.write(idempotency_key, payload)
            return RetryEvidence(
                succeeded=True,
                attempts=attempt,
                delays_ms=tuple(delays),
                side_effects=writer.effect_count - starting_effects,
                receipt=receipt,
                error=None,
            )
        except RetryableWriteError as error:
            last_error = str(error)
            if attempt < policy.max_attempts:
                delays.append(policy.initial_delay_ms * policy.multiplier ** (attempt - 1))

    return RetryEvidence(
        succeeded=False,
        attempts=policy.max_attempts,
        delays_ms=tuple(delays),
        side_effects=writer.effect_count - starting_effects,
        receipt=None,
        error=last_error,
    )
