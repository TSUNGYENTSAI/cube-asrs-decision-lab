import json
from copy import deepcopy
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def config():
    value = json.loads(
        (
            Path(__file__).resolve().parents[2] / "experiments/neural/distance_bc.json"
        ).read_text()
    )
    value["dataset"]["episodes"] = {"train": 2, "validation": 1, "test": 1}
    value["dataset"]["tasks"] = 8
    value["training"]["epochs"] = 20
    return value


@pytest.fixture(scope="module")
def dataset(config):
    from asrs.experiments.demonstrations import collect_demonstrations

    return collect_demonstrations(deepcopy(config["dataset"]))
