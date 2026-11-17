"""Versioned observable decision records, separate from any observation encoding."""

import json
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

from asrs.experiments.neural_config import validate_dataset_config
from asrs.experiments.scenarios import SPLITS, scenario_partition
from asrs.simulation.domain import digest
from asrs.storage import publish_json
from asrs.strategies.contracts import ACTIONS, Candidate, DecisionContext
from asrs.strategies.relocation import Nearest
from asrs.training.environment import RelocationEnvironment

SCHEMA = "asrs-raw-decision-dataset-v1"
RECORD_SCHEMA = "asrs-raw-decision-v1"


def context_to_record(context):
    return {
        "schema": RECORD_SCHEMA,
        **asdict(context),
        "action_ids": list(context.action_ids),
        "legal_mask": list(context.legal_mask),
    }


def context_from_record(record):
    if record["schema"] != RECORD_SCHEMA or tuple(record["action_ids"]) != ACTIONS:
        raise ValueError("raw_decision_contract")
    context = DecisionContext(
        revision=record["revision"],
        time_ms=record["time_ms"],
        target=record["target"],
        blocker=record["blocker"],
        source=record["source"],
        state=deepcopy(record["state"]),
        candidates=tuple(Candidate(**item) for item in record["candidates"]),
        stack_positions={
            key: tuple(value) for key, value in record["stack_positions"].items()
        },
        stack_distances=dict(record["stack_distances"]),
    )
    if (
        set(context.state["stacks"]) != set(ACTIONS)
        or set(context.stack_positions) != set(ACTIONS)
        or set(context.stack_distances) != set(ACTIONS)
        or context.source not in ACTIONS
        or any(type(value) is not bool for value in record["legal_mask"])
        or tuple(record["legal_mask"]) != context.legal_mask
        or not context.legal_candidates
        or len(set(context.legal_candidates)) != len(context.candidates)
        or not set(context.legal_candidates) <= set(ACTIONS)
    ):
        raise ValueError("raw_decision_state_or_mask")
    for candidate in context.candidates:
        if candidate.distance != context.stack_distances[candidate.stack]:
            raise ValueError("raw_candidate_distance")
    return context


def collect_demonstrations(config):
    validate_dataset_config(config)
    episodes = []
    for split in SPLITS:
        for case_index, case in enumerate(config["cases"]):
            resolved_cases = scenario_partition(
                split,
                config["episodes"][split],
                start=config["start"],
                tasks=config["tasks"],
                **case,
            )
            for resolved in resolved_cases:
                index = resolved["provenance"]["partition"]["index"]
                episode_id = f"{split}-case{case_index}-{index}"
                teacher = Nearest()
                env = RelocationEnvironment(teacher.id, **config["stops"])
                transition = env.reset(resolved["scenario"], resolved["workload"])
                decisions = []
                while transition.context is not None:
                    context = transition.context
                    # One teacher call, reused as label and action.
                    destination = teacher(context)
                    decisions.append(
                        {
                            "episode_id": episode_id,
                            "decision_index": len(decisions),
                            "context": context_to_record(context),
                            "teacher_action_index": context.action_ids.index(
                                destination
                            ),
                            "teacher_destination": destination,
                        }
                    )
                    transition = env.step(destination)
                    if transition.outcome == "illegal_action":
                        raise RuntimeError("teacher_illegal_action")
                result = env.result
                episodes.append(
                    {
                        "episode_id": episode_id,
                        "split": split,
                        "case": deepcopy(case),
                        "provenance": resolved["provenance"],
                        "inputs": result["inputs"],
                        "outcome": transition.outcome,
                        "reason": transition.reason,
                        "teacher_episode": result,
                        "decisions": decisions,
                    }
                )
    dataset = {
        "schema": SCHEMA,
        "teacher": Nearest.id,
        "config": deepcopy(config),
        "episodes": episodes,
    }
    dataset["dataset_digest"] = digest(dataset)
    return validate_dataset(dataset)


def validate_dataset(dataset):
    if dataset["schema"] != SCHEMA or dataset["teacher"] != Nearest.id:
        raise ValueError("raw_dataset_schema_or_teacher")
    if (
        digest(
            {key: value for key, value in dataset.items() if key != "dataset_digest"}
        )
        != dataset["dataset_digest"]
    ):
        raise ValueError("raw_dataset_digest")
    config = validate_dataset_config(dataset["config"])
    expected_episodes = {
        f"{split}-case{case_index}-{index}": (split, case, index)
        for split in SPLITS
        for case_index, case in enumerate(config["cases"])
        for index in range(config["start"], config["start"] + config["episodes"][split])
    }
    seen = set()
    counts = {split: 0 for split in SPLITS}
    for episode in dataset["episodes"]:
        episode_id, split = episode["episode_id"], episode["split"]
        if episode_id in seen or episode_id not in expected_episodes:
            raise ValueError("duplicate_episode_or_invalid_id")
        expected_split, expected_case, expected_index = expected_episodes[episode_id]
        if split != expected_split or episode["case"] != expected_case:
            raise ValueError("raw_episode_case_or_split")
        seen.add(episode_id)
        counts[split] += 1
        partition = episode["provenance"]["partition"]
        index = partition["index"]
        if (
            partition["split"] != split
            or index != expected_index
            or not config["start"]
            <= index
            < config["start"] + config["episodes"][split]
            or episode["provenance"]["inventory_seed"]
            != 3 * index + SPLITS.index(split)
            or episode["provenance"]["demand_seed"] != 3 * index + SPLITS.index(split)
        ):
            raise ValueError("raw_dataset_partition")
        inputs = episode["inputs"]
        if (
            digest(inputs["scenario"]) != inputs["scenario_hash"]
            or digest(inputs["workload"]) != inputs["workload_hash"]
            or inputs["stops"] != config["stops"]
            or episode["teacher_episode"]["inputs"] != inputs
        ):
            raise ValueError("raw_episode_inputs")
        teacher_episode = episode["teacher_episode"]
        if (
            teacher_episode["policy_id"] != Nearest.id
            or digest(
                {
                    key: value
                    for key, value in teacher_episode.items()
                    if key != "episode_digest"
                }
            )
            != teacher_episode["episode_digest"]
            or episode["reason"] != teacher_episode["summary"]["reason"]
        ):
            raise ValueError("raw_teacher_episode_integrity")
        actions = teacher_episode["actions"]
        if len(actions) != len(episode["decisions"]):
            raise ValueError("raw_episode_action_count")
        for index, decision in enumerate(episode["decisions"]):
            context = context_from_record(decision["context"])
            label = decision["teacher_action_index"]
            if (
                decision["episode_id"] != episode_id
                or decision["decision_index"] != index
                or type(label) is not int
                or not 0 <= label < len(ACTIONS)
                or not context.legal_mask[label]
                or ACTIONS[label] != decision["teacher_destination"]
                or actions[index]
                != {
                    "time_ms": context.time_ms,
                    "revision": context.revision,
                    "destination": decision["teacher_destination"],
                }
            ):
                raise ValueError("raw_decision_label_or_order")
    if any(
        counts[split] != config["episodes"][split] * len(config["cases"])
        for split in SPLITS
    ):
        raise ValueError("raw_dataset_episode_counts")
    return dataset


def read_dataset(path):
    return validate_dataset(json.loads(Path(path).read_text()))


def collect_or_read(config, path):
    path = Path(path)
    if path.exists():
        dataset = read_dataset(path)
        if dataset["config"] != config:
            raise ValueError("existing_dataset_config_mismatch")
        return dataset
    dataset = collect_demonstrations(config)
    publish_json(path, dataset)
    return dataset


def split_decisions(dataset, split):
    if split not in SPLITS:
        raise ValueError("invalid_split")
    # Policy: include every observed legal decision, including incomplete episodes.
    return [
        decision
        for episode in dataset["episodes"]
        if episode["split"] == split
        for decision in episode["decisions"]
    ]


def dataset_coverage(dataset):
    coverage = {}
    for split in SPLITS:
        episodes = [
            episode for episode in dataset["episodes"] if episode["split"] == split
        ]
        records = split_decisions(dataset, split)
        coverage[split] = {
            "episodes": len(episodes),
            "completed_episodes": sum(
                episode["outcome"] == "completed" for episode in episodes
            ),
            "decisions": len(records),
            "source_stacks": sorted(
                {record["context"]["source"] for record in records}
            ),
            "distinct_distance_vectors": len(
                {
                    tuple(
                        record["context"]["stack_distances"][stack] for stack in ACTIONS
                    )
                    for record in records
                }
            ),
            "distinct_masks": len(
                {tuple(record["context"]["legal_mask"]) for record in records}
            ),
        }
    return coverage
