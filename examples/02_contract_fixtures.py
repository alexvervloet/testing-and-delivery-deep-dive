"""Lesson 2: recorded SDK traffic is a fixture, not the contract.

Predict: can adding an unrelated field compensate for a missing response ID?
Run: ``python examples/02_contract_fixtures.py``
Inspect: request strictness, response forward compatibility, metadata, redaction.
Takeaway: the independent contract catches a malformed recording.
Next: ``examples/03_property_testing.py`` generates unknown cases.
"""

from copy import deepcopy
import json
from pathlib import Path

from delivery_engineering.contracts import (
    FieldSpec,
    FixturePolicy,
    SDKContract,
    validate_fixture,
)


fixture_path = Path(__file__).parents[1] / "fixtures/sdk/responses_create.json"
fixture = json.loads(fixture_path.read_text())
contract = SDKContract(
    "responses.create",
    "1",
    request_fields=(FieldSpec("model", "string"), FieldSpec("input", "array")),
    response_fields=(FieldSpec("id", "string"), FieldSpec("output", "array")),
)
policy = FixturePolicy(
    frozenset({"contract", "recorded_at", "source_revision", "redaction"}),
    ("sk-live-", "Bearer "),
)

valid = validate_fixture(contract, policy, fixture)
malformed = deepcopy(fixture)
del malformed["response"]["id"]
malformed["response"]["expected_id_type"] = "string"
invalid = validate_fixture(contract, policy, malformed)

print("Recorded fixture:", valid)
print("Malformed recording:", invalid)
print("Takeaway: a recording cannot write the requirement that validates itself.")
