"""Keep study orchestration out of the reusable runtime and learning components."""

import ast
from pathlib import Path


def test_runtime_and_training_do_not_import_experiment_orchestration():
    source = Path(__file__).resolve().parents[1] / "src/asrs"
    violations = []
    for package in ("simulation", "training", "inference", "strategies", "scenarios"):
        for path in (source / package).glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    modules = [node.module or ""]
                elif isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                else:
                    continue
                if any(module.startswith("asrs.experiments") for module in modules):
                    violations.append(f"{path.relative_to(source)}:{node.lineno}")
    assert not violations, violations
