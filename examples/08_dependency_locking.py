"""Lesson 8: a dependency lock records exact, verifiable installation inputs.

Predict: does a filename and version make an unhashed artifact reproducible?
Run: ``python examples/08_dependency_locking.py``
Inspect: the root standard lock and a tampered artifact record.
Takeaway: resolution, immutability, hashes, and environment coverage are distinct.
Next: ``examples/09_ci_matrix.py`` tests the support promise.
"""

from copy import deepcopy
from pathlib import Path
import tomllib

from delivery_engineering.locking import LockPolicy, audit_pylock


lock_path = Path(__file__).parents[1] / "pylock.toml"
root_lock = tomllib.loads(lock_path.read_text())
policy = LockPolicy(
    required_packages=frozenset(),
    required_environments=frozenset({"python_version >= '3.11'"}),
)

print("Dependency-free course lock:", audit_pylock(root_lock, policy))

package_lock = deepcopy(root_lock)
package_lock["packages"] = [
    {
        "name": "example-client",
        "version": "2.4.1",
        "wheels": [{"name": "example.whl", "url": "https://example/fixture.whl"}],
    }
]
package_policy = LockPolicy(
    required_packages=frozenset({"example-client"}),
    required_environments=policy.required_environments,
)
print("Unhashed artifact:", audit_pylock(package_lock, package_policy))
print("Takeaway: a resolved version without artifact integrity is incomplete evidence.")
