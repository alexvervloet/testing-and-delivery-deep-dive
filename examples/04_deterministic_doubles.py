"""Lesson 4: deterministic doubles model behavior without owning assertions.

Predict: will an independently fixed answer detect a misconfigured fake?
Run: ``python examples/04_deterministic_doubles.py``
Inspect: the same requirement judges two fake configurations.
Takeaway: never derive the expected value from the fake input that produced it.
Next: ``examples/05_load_testing.py`` measures a system under traffic.
"""

from delivery_engineering.doubles import DeterministicModelFake, ScriptedOutcome


PRODUCT_REQUIREMENT = "Paris"
correct = DeterministicModelFake({"capital of France": "Paris"}, max_history=2)
drifted = DeterministicModelFake(
    {"capital of France": "Lyon"},
    scripted=(ScriptedOutcome(text="temporary scripted answer"),),
    max_history=2,
)

correct_actual = correct.generate("capital of France")
drifted.generate("warm-up")
drifted_actual = drifted.generate("capital of France")

print("Correct fake meets contract:", correct_actual == PRODUCT_REQUIREMENT)
print("Drifted fake meets contract:", drifted_actual == PRODUCT_REQUIREMENT)
print("Retained drifted calls:", drifted.history)
print("Takeaway: deterministic means reproducible behavior, not circular proof.")
