"""Release-surface tests that prevent lessons from collapsing into labels."""

from __future__ import annotations

import ast
import inspect
from pathlib import Path
import re
import unittest

import delivery_engineering


ROOT = Path(__file__).parents[1]
LESSONS = {
    "portfolio": ("01_test_portfolio.py", "evaluate_portfolio"),
    "contracts": ("02_contract_fixtures.py", "validate_fixture"),
    "properties": ("03_property_testing.py", "run_integer_property"),
    "doubles": ("04_deterministic_doubles.py", "generate"),
    "load": ("05_load_testing.py", "evaluate_load"),
    "faults": ("06_fault_testing.py", "run_write_with_retries"),
    "compatibility": ("07_compatibility.py", "evaluate_compatibility"),
    "locking": ("08_dependency_locking.py", "audit_pylock"),
    "ci": ("09_ci_matrix.py", "evaluate_ci_matrix"),
    "security": ("10_security_scanning.py", "evaluate_security"),
    "rollouts": ("11_staged_rollout.py", "decide_rollout"),
    "evidence": ("12_release_evidence.py", "evaluate_evidence"),
}


class ManifestTests(unittest.TestCase):
    def test_required_release_surface_exists(self) -> None:
        required = (
            "README.md",
            "TEXTBOOK.md",
            "EXERCISES.md",
            "LICENSE",
            "pyproject.toml",
            "pylock.toml",
            "requirements.txt",
            "check_setup.py",
            ".github/workflows/ci.yml",
            "hands_on/release_candidate.py",
            "fixtures/sdk/responses_create.json",
            "fixtures/security/advisories.json",
        )

        missing = [path for path in required if not (ROOT / path).is_file()]

        self.assertEqual([], missing)

    def test_every_module_and_decision_has_a_real_docstring(self) -> None:
        for module_name, (_example, decision_name) in LESSONS.items():
            module = __import__(f"delivery_engineering.{module_name}", fromlist=[module_name])
            module_doc = inspect.getdoc(module) or ""
            self.assertGreaterEqual(len(module_doc), 150, module_name)

            if module_name == "doubles":
                decision = module.DeterministicModelFake.generate
            else:
                decision = getattr(module, decision_name)
            decision_doc = inspect.getdoc(decision) or ""
            self.assertGreaterEqual(len(decision_doc), 80, f"{module_name}.{decision_name}")

    def test_every_example_is_narrated_and_executable_code_not_a_label(self) -> None:
        markers = ("Predict:", "Run:", "Inspect:", "Takeaway:", "Next:")
        for module_name, (filename, _decision) in LESSONS.items():
            path = ROOT / "examples" / filename
            source = path.read_text()
            tree = ast.parse(source, filename=str(path))
            docstring = ast.get_docstring(tree) or ""
            for marker in markers:
                self.assertIn(marker, docstring, f"{filename}: {marker}")
            executable_statements = [
                node
                for node in tree.body
                if not isinstance(node, (ast.Import, ast.ImportFrom, ast.Expr))
            ]
            self.assertGreaterEqual(len(executable_statements), 4, module_name)
            self.assertIn("print(", source, filename)

    def test_each_lesson_is_present_in_all_three_learning_surfaces(self) -> None:
        readme = (ROOT / "README.md").read_text()
        textbook = (ROOT / "TEXTBOOK.md").read_text()
        exercises = (ROOT / "EXERCISES.md").read_text()
        for _module_name, (filename, _decision) in LESSONS.items():
            number = filename[:2].lstrip("0")
            self.assertIn(f"examples/{filename}", readme)
            self.assertRegex(textbook, rf"(?m)^## {number}\. ")
            self.assertRegex(exercises, rf"(?m)^## {number}\. ")

    def test_relative_markdown_links_resolve(self) -> None:
        missing: list[str] = []
        link_pattern = re.compile(r"\[[^]]+\]\(([^)]+)\)")
        for markdown in ROOT.glob("*.md"):
            for target in link_pattern.findall(markdown.read_text()):
                if target.startswith(("http://", "https://", "#")):
                    continue
                clean = target.split("#", 1)[0]
                if clean and not (markdown.parent / clean).exists():
                    missing.append(f"{markdown.name}: {target}")
        self.assertEqual([], missing)

    def test_package_inventory_matches_twelve_lessons(self) -> None:
        package_root = Path(delivery_engineering.__file__).parent
        modules = {
            path.stem
            for path in package_root.glob("*.py")
            if path.name != "__init__.py"
        }
        self.assertEqual(set(LESSONS), modules)


if __name__ == "__main__":
    unittest.main()
