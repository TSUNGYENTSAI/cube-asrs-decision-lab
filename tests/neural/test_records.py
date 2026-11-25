import json
from copy import deepcopy

import pytest

from asrs.experiments.demonstrations import (
    collect_demonstrations,
    collect_or_read,
    dataset_coverage,
    read_dataset,
    split_decisions,
    validate_dataset,
)
from asrs.simulation.domain import digest
from asrs.training.environment import replay_actions
from asrs.training.records import context_from_record, context_to_record


def test_raw_roundtrip_keeps_observable_state_and_episode_boundaries(dataset, tmp_path):
    path = tmp_path / "raw.json"
    path.write_text(json.dumps(dataset))
    loaded = read_dataset(path)
    assert loaded["dataset_digest"] == dataset["dataset_digest"]
    assert set(dataset_coverage(loaded)) == {"train", "validation", "test"}
    split_seeds = {}
    for episode in loaded["episodes"]:
        split_seeds.setdefault(episode["split"], set()).add(
            episode["provenance"]["inventory_seed"]
        )
        assert (
            replay_actions(episode["teacher_episode"])["digests"]
            == episode["teacher_episode"]["digests"]
        )
        for record in episode["decisions"]:
            context = context_from_record(record["context"])
            assert (
                json.loads(json.dumps(context_to_record(context))) == record["context"]
            )
            assert {
                "robot",
                "stacks",
                "claims",
                "locks",
                "active",
            } <= context.state.keys()
            assert not hasattr(context, "workload")
            context.state["stacks"][context.source].clear()
            assert record["context"]["state"]["stacks"][context.source]
    assert not split_seeds["train"] & split_seeds["validation"]
    assert not split_seeds["train"] & split_seeds["test"]
    assert not split_seeds["validation"] & split_seeds["test"]


def test_corrupt_digest_mask_and_label_are_rejected(dataset):
    broken = deepcopy(dataset)
    broken["episodes"][0]["inputs"]["workload"].append("B00")
    with pytest.raises(ValueError, match="digest"):
        validate_dataset(broken)
    for field, value in (("legal_mask", [False] * 9),):
        broken = deepcopy(dataset)
        record = next(
            record for episode in broken["episodes"] for record in episode["decisions"]
        )
        record["context"][field] = value
        broken["dataset_digest"] = digest(
            {k: v for k, v in broken.items() if k != "dataset_digest"}
        )
        with pytest.raises(ValueError, match="mask"):
            validate_dataset(broken)
    broken = deepcopy(dataset)
    record = next(
        record for episode in broken["episodes"] for record in episode["decisions"]
    )
    record["teacher_action_index"] = 99
    broken["dataset_digest"] = digest(
        {k: v for k, v in broken.items() if k != "dataset_digest"}
    )
    with pytest.raises(ValueError, match="label"):
        validate_dataset(broken)


def test_existing_raw_dataset_is_reused_not_recollected(dataset, tmp_path, monkeypatch):
    path = tmp_path / "raw.json"
    path.write_text(json.dumps(dataset))
    from asrs.experiments import demonstrations

    def forbidden(*args):
        raise AssertionError("must not recollect an existing dataset")

    monkeypatch.setattr(demonstrations, "collect_demonstrations", forbidden)
    assert (
        collect_or_read(dataset["config"], path)["dataset_digest"]
        == dataset["dataset_digest"]
    )
    other = deepcopy(dataset["config"])
    other["tasks"] += 1
    with pytest.raises(ValueError, match="config_mismatch"):
        collect_or_read(other, path)


def test_incomplete_and_zero_decision_episodes_are_retained(config):
    settings = deepcopy(config["dataset"])
    settings["stops"]["horizon_ms"] = 1
    dataset = collect_demonstrations(settings)
    assert all(
        episode["outcome"] == "simulated_horizon" for episode in dataset["episodes"]
    )
    # A decision may occur at t=0 before the 1ms horizon; retain those too.
    observed = sum(len(episode["decisions"]) for episode in dataset["episodes"])
    assert observed > 0
    assert any(not episode["decisions"] for episode in dataset["episodes"])
    assert (
        sum(
            len(split_decisions(dataset, split))
            for split in ("train", "validation", "test")
        )
        == observed
    )
    assert all(episode["reason"] for episode in dataset["episodes"])
    assert len(dataset["episodes"]) == 12


def test_raw_episode_ids_and_case_labels_must_match_manifest(dataset):
    broken = deepcopy(dataset)
    broken["episodes"][0]["episode_id"] = "../../unrelated"
    broken["dataset_digest"] = digest(
        {k: v for k, v in broken.items() if k != "dataset_digest"}
    )
    with pytest.raises(ValueError, match="invalid_id"):
        validate_dataset(broken)
    broken = deepcopy(dataset)
    broken["episodes"][0]["case"] = {"occupancy": 36, "demand": "uniform"}
    broken["dataset_digest"] = digest(
        {k: v for k, v in broken.items() if k != "dataset_digest"}
    )
    with pytest.raises(ValueError, match="case_or_split"):
        validate_dataset(broken)
