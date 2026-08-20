"""Provide a deterministic, behavior-driven model fake with bounded state.

The fake models responses and failures; it does not accept test expectations.
Tests assert independently on returned values and recorded calls. Scripted
outcomes are consumed once, the prompt lookup is reusable, and call history is a
bounded deque so a long-running suite cannot grow it without limit.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass


class ScriptedModelError(RuntimeError):
    """Failure intentionally emitted by a scripted fake outcome."""


@dataclass(frozen=True)
class ScriptedOutcome:
    """One response or error consumed by the next fake call."""

    text: str | None = None
    error: str | None = None

    def __post_init__(self) -> None:
        if (self.text is None) == (self.error is None):
            raise ValueError("provide exactly one of text or error")


@dataclass(frozen=True)
class ModelCall:
    """Observed call retained for independent assertions."""

    prompt: str


class DeterministicModelFake:
    """A deterministic fake whose mutable history has an explicit upper bound."""

    def __init__(
        self,
        responses: dict[str, str],
        *,
        scripted: tuple[ScriptedOutcome, ...] = (),
        fallback: str = "I do not know.",
        max_history: int = 100,
    ) -> None:
        if max_history < 1:
            raise ValueError("max_history must be positive")
        self._responses = dict(responses)
        self._scripted = deque(scripted)
        self._history: deque[ModelCall] = deque(maxlen=max_history)
        self._call_count = 0
        self._fallback = fallback

    @property
    def history(self) -> tuple[ModelCall, ...]:
        """Return the retained suffix of calls, oldest first."""

        return tuple(self._history)

    @property
    def call_count(self) -> int:
        """Return total calls since construction or reset."""

        return self._call_count

    def generate(self, prompt: str) -> str:
        """Record a prompt and apply one scripted outcome or lookup behavior.

        Scripted responses and errors are consumed once. After the script is
        exhausted, exact prompt lookup or the fixed fallback supplies behavior;
        no assertion or expected test value is accepted by this method.
        """

        self._call_count += 1
        self._history.append(ModelCall(prompt=prompt))
        if self._scripted:
            outcome = self._scripted.popleft()
            if outcome.error is not None:
                raise ScriptedModelError(outcome.error)
            if outcome.text is None:  # Unreachable; asserts vanish under -O.
                raise ScriptedModelError("scripted outcome carried neither text nor error")
            return outcome.text
        return self._responses.get(prompt, self._fallback)

    def reset(self) -> None:
        """Clear observed history and the counter; scripted outcomes stay consumed."""

        self._history.clear()
        self._call_count = 0
