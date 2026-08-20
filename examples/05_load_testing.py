"""Lesson 5: a load test turns request events into unit-safe evidence.

Predict: does shifting every timestamp by an hour change throughput or latency?
Run: ``python examples/05_load_testing.py``
Inspect: span, requests/second, milliseconds, error ratio, and fixed thresholds.
Takeaway: the clock origin cancels out of every duration, within float tolerance.
Next: ``examples/06_fault_testing.py`` tests recovery rather than steady state.
"""

from delivery_engineering.load import LoadPolicy, RequestEvent, evaluate_load, summarize_load


# The metamorphic relation is invariance, not bit equality. Adding 3,600 to each
# timestamp costs low-order bits, so the comparison has to name a tolerance.
TOLERANCE = 1e-9

events = tuple(
    RequestEvent(index * 0.05, index * 0.05 + 0.10, succeeded=index != 19)
    for index in range(20)
)
shifted = tuple(
    RequestEvent(event.started_s + 3_600, event.finished_s + 3_600, event.succeeded)
    for event in events
)
policy = LoadPolicy(
    min_throughput_rps=15.0,
    max_p95_latency_ms=120.0,
    max_error_rate=0.05,
)

summary = summarize_load(events)
shifted_summary = summarize_load(shifted)
decision = evaluate_load(policy, summary)
drifts = {
    "span_s": abs(summary.span_s - shifted_summary.span_s),
    "throughput_rps": abs(summary.throughput_rps - shifted_summary.throughput_rps),
    "p95_latency_ms": abs(summary.p95_latency_ms - shifted_summary.p95_latency_ms),
}

print("Original:", summary)
print("Shifted one hour:", shifted_summary)
print(f"Duration-derived drift after the shift (tolerance {TOLERANCE:.0e}):")
for name, drift in drifts.items():
    print(f"  {name}: {drift:.3e} within tolerance: {drift <= TOLERANCE}")
print(
    "Error rate is a ratio of counts, so it is exactly equal:",
    summary.error_rate == shifted_summary.error_rate,
)
print("Release load gate:", decision)
print("Takeaway: name and test units before trusting a performance headline.")
