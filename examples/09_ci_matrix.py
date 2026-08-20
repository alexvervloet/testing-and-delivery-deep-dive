"""Lesson 9: CI must cover the support promise, including its minimum runtime.

Predict: do green Python 3.14 jobs verify a declared Python 3.11 minimum?
Run: ``python examples/09_ci_matrix.py``
Inspect: supported matrix cells are independent from jobs that happened to run.
Takeaway: matrix completeness is evidence; green observed subsets are not.
Next: ``examples/10_security_scanning.py`` evaluates supply-chain findings.
"""

from delivery_engineering.ci import (
    CIMatrixPolicy,
    JobObservation,
    MatrixCell,
    evaluate_ci_matrix,
)


minimum = MatrixCell("ubuntu", "3.11", "offline")
current = MatrixCell("ubuntu", "3.14", "offline")
policy = CIMatrixPolicy(frozenset({minimum, current}))

current_only = (JobObservation(current, True, "run-101"),)
complete = current_only + (JobObservation(minimum, True, "run-101"),)

print("Green subset:", evaluate_ci_matrix(policy, current_only))
print("Supported matrix:", evaluate_ci_matrix(policy, complete))
print("Takeaway: a metadata claim needs execution evidence at its lower bound.")
