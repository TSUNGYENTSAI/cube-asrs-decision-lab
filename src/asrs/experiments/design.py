"""Treatment plan for the five-case controlled comparison."""

from asrs.scenarios.controlled import CASES
from asrs.strategies.relocation import POLICIES


def comparison_plan():
    return {
        "id": "controlled-five-controlled-cells-v1",
        "cases": list(CASES),
        "seeds": list(range(10)),
        "treatments": list(POLICIES),
        "reference": "Reference",
        "bootstrap_seed": 20261109,
        "bootstrap_resamples": 20000,
        "estimand": "Emptiest minus Nearest; seed is the replicate",
        "limitations": "Fixed layout family, inventory regime at fixed requests; no factorial interaction or steady-state claim.",
    }
