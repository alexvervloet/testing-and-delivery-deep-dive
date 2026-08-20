"""Lesson 1: choose evidence by failure mode, not by one headline score.

Predict: will green unit and eval results release without an SDK contract result?
Run: ``python examples/01_test_portfolio.py``
Inspect: policy requirements live outside the observations they judge.
Takeaway: a green subset cannot redefine a complete release portfolio.
Next: ``examples/02_contract_fixtures.py`` checks an integration boundary.
"""

from delivery_engineering.portfolio import EvidenceResult, PortfolioPolicy, evaluate_portfolio


policy = PortfolioPolicy(frozenset({"unit", "eval", "contract"}))
observed_subset = (
    EvidenceResult("unit", True, "63 tests passed"),
    EvidenceResult("eval", True, "quality 0.92 >= 0.90"),
)

blocked = evaluate_portfolio(policy, observed_subset)
complete = evaluate_portfolio(
    policy,
    observed_subset + (EvidenceResult("contract", True, "fixture matches v1"),),
)

print("Observed subset:", blocked)
print("Complete portfolio:", complete)
print("Takeaway: passing observations do not get to choose which evidence is required.")
