"""Lesson 6: test the ambiguous failure that happens after a commit.

Predict: how many durable writes follow one lost response, then three in a row?
Run: ``python examples/06_fault_testing.py``
Inspect: identical fault stimuli with and without idempotency, at two lengths.
Takeaway: retry success is insufficient evidence unless side effects are counted.
Next: ``examples/07_compatibility.py`` binds tested artifacts together.
"""

from delivery_engineering.faults import (
    FaultPoint,
    RetryPolicy,
    ScriptedWriter,
    run_write_with_retries,
)


policy = RetryPolicy(max_attempts=4, initial_delay_ms=25)


def scenario(idempotent: bool, lost_responses: int):
    """Lose the response ``lost_responses`` times, always after the commit."""

    writer = ScriptedWriter(
        (FaultPoint.AFTER_COMMIT,) * lost_responses,
        idempotent=idempotent,
    )
    return run_write_with_retries(
        writer,
        idempotency_key="payment-42",
        payload="charge 10 USD",
        policy=policy,
    )


safe = scenario(idempotent=True, lost_responses=1)
duplicated = scenario(idempotent=False, lost_responses=1)

print("Idempotent recovery:", safe)
print("Non-idempotent recovery:", duplicated)
print("Both returned success, but only one preserved one side effect.")
print("Side effects as the same fault repeats:")
for lost in (1, 2, 3):
    print(
        f"  {lost} lost response(s): "
        f"idempotent={scenario(True, lost).side_effects} "
        f"non-idempotent={scenario(False, lost).side_effects}"
    )
print("Takeaway: idempotency holds the effect count flat while retries accumulate.")
