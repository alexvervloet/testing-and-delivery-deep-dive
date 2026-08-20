"""Lesson 6: test the ambiguous failure that happens after a commit.

Predict: how many durable writes follow a lost response and one retry?
Run: ``python examples/06_fault_testing.py``
Inspect: identical fault stimuli with and without idempotency.
Takeaway: retry success is insufficient evidence unless side effects are counted.
Next: ``examples/07_compatibility.py`` binds tested artifacts together.
"""

from delivery_engineering.faults import (
    FaultPoint,
    RetryPolicy,
    ScriptedWriter,
    run_write_with_retries,
)


policy = RetryPolicy(max_attempts=3, initial_delay_ms=25)


def scenario(idempotent: bool):
    writer = ScriptedWriter((FaultPoint.AFTER_COMMIT,), idempotent=idempotent)
    return run_write_with_retries(
        writer,
        idempotency_key="payment-42",
        payload="charge 10 USD",
        policy=policy,
    )


safe = scenario(idempotent=True)
duplicated = scenario(idempotent=False)

print("Idempotent recovery:", safe)
print("Non-idempotent recovery:", duplicated)
print("Takeaway: both calls returned success, but only one preserved one side effect.")
