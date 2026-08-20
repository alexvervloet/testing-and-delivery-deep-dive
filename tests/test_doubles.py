"""Tests for deterministic model doubles."""

from __future__ import annotations

import unittest

from delivery_engineering.doubles import (
    DeterministicModelFake,
    ScriptedModelError,
    ScriptedOutcome,
)


class DoubleTests(unittest.TestCase):
    def test_assertion_is_independent_of_fake_configuration(self) -> None:
        fake = DeterministicModelFake({"capital of France": "Paris"})

        actual = fake.generate("capital of France")

        expected_from_product_contract = "Paris"
        self.assertEqual(expected_from_product_contract, actual)
        self.assertEqual("capital of France", fake.history[0].prompt)

    def test_scripted_failure_is_consumed_once(self) -> None:
        fake = DeterministicModelFake(
            {"hello": "world"},
            scripted=(ScriptedOutcome(error="503"),),
        )

        with self.assertRaisesRegex(ScriptedModelError, "503"):
            fake.generate("hello")
        self.assertEqual("world", fake.generate("hello"))

    def test_history_is_bounded_but_total_count_is_explicit(self) -> None:
        fake = DeterministicModelFake({}, max_history=2)

        for prompt in ("one", "two", "three"):
            fake.generate(prompt)

        self.assertEqual(3, fake.call_count)
        self.assertEqual(("two", "three"), tuple(call.prompt for call in fake.history))

    def test_reset_does_not_replay_consumed_faults(self) -> None:
        fake = DeterministicModelFake(
            {}, scripted=(ScriptedOutcome(text="first"),), fallback="later"
        )
        self.assertEqual("first", fake.generate("x"))

        fake.reset()

        self.assertEqual(0, fake.call_count)
        self.assertEqual((), fake.history)
        self.assertEqual("later", fake.generate("x"))

    def test_outcome_requires_exactly_one_behavior(self) -> None:
        with self.assertRaises(ValueError):
            ScriptedOutcome()
        with self.assertRaises(ValueError):
            ScriptedOutcome(text="ok", error="bad")


if __name__ == "__main__":
    unittest.main()
