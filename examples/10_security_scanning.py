"""Lesson 10: scanner output is evidence judged by a separate security policy.

Predict: will a completed dependency scan pass when its feed finds a high issue?
Run: ``python examples/10_security_scanning.py``
Inspect: installed versions, advisory feed, scanner coverage, and severity policy.
Takeaway: scanner completion and an acceptable finding set are different claims.
Next: ``examples/11_staged_rollout.py`` gathers production evidence safely.
"""

import json
from pathlib import Path

from delivery_engineering.security import (
    ScannerObservation,
    SecurityFinding,
    SecurityPolicy,
    evaluate_security,
)


feed_path = Path(__file__).parents[1] / "fixtures/security/advisories.json"
advisories = json.loads(feed_path.read_text())["advisories"]
installed = {"unsafe-parser": "1.0.1", "legacy-client": "2.4.0"}
findings = tuple(
    SecurityFinding(item["id"], "dependency", item["severity"], package=item["package"])
    for item in advisories
    if installed.get(item["package"]) in item["affected_versions"]
)
revision = "candidate-abc123"
observations = (
    ScannerObservation("dependencies", revision, True, findings),
    ScannerObservation("secrets", revision, True, ()),
    ScannerObservation("code", revision, True, ()),
)
policy = SecurityPolicy(
    frozenset({"dependencies", "secrets", "code"}),
    block_at_or_above="high",
    blocked_licenses=frozenset({"AGPL-3.0-only"}),
    required_source_revision=revision,
)

print("Matched findings:", findings)
print("Security gate:", evaluate_security(policy, observations))
print("Takeaway: the feed supplies observations; release policy supplies the bar.")
