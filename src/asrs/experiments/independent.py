"""27 paired targets; invoke the single trial runner, aggregate recorded metrics."""

import json
import uuid
from collections import Counter
from pathlib import Path

from asrs.experiments.artifacts import (
    ArtifactError,
    publish_json,
    read_run,
    save_run,
    validate_artifact,
)
from asrs.simulation.domain import digest, fixture
from asrs.simulation.independent import run_trial
from asrs.strategies.relocation import POLICIES


def pair_key(artifact):
    m = artifact["manifest"]
    return {
        "initial_hash": m["initial_hash"],
        "target": m["target"],
        "model": m["model"],
        "stops": m["stops"],
        "source": m["source"],
        "original_depth": m["original_depth"],
    }


def validate_pair(left, right, target):
    validate_artifact(left)
    validate_artifact(right)
    if (
        left["manifest"]["target"] != target
        or right["manifest"]["target"] != target
        or pair_key(left) != pair_key(right)
    ):
        raise ArtifactError(
            "pair_mismatch: initial state/model/target/stops/source/depth"
        )
    if [left["manifest"]["policy"], right["manifest"]["policy"]] != list(
        POLICIES
    ) or left["manifest"]["run_id"] == right["manifest"]["run_id"]:
        raise ArtifactError("pair_mismatch: policy_or_run_identity")


def stats(values):
    return {
        "n": len(values),
        "mean": sum(values) / len(values) if values else None,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
    }


def evaluate(root="artifacts", *, reverse=False, trial_fn=run_trial, read_fn=read_run):
    config = fixture()
    targets = sorted(b for stack in config["stacks"].values() for b in stack["bins"])
    depths = {
        b: len(s["bins"]) - 1 - k
        for s in config["stacks"].values()
        for k, b in enumerate(s["bins"])
    }
    slots = []
    artifacts = {}
    seen_ids = set()
    requests = [(target, policy) for target in targets for policy in POLICIES]
    if reverse:
        requests.reverse()
    for target, policy in requests:
        slot = {
            "target": target,
            "occurrence": 0,
            "policy": policy,
            "depth": depths[target],
            "run_id": None,
            "outcome": "model_error",
            "run_outcome": None,
            "valid": False,
            "replayable": False,
            "reason": None,
            "metrics": None,
            "evidence_digest": None,
        }
        try:
            a = trial_fn(target, policy)
            slot["run_id"] = a["manifest"]["run_id"]
            slot["run_outcome"] = a["summary"]["outcome"]
            validate_artifact(a)
            if (
                a["manifest"]["target"] != target
                or a["manifest"]["policy"] != policy
                or a["manifest"]["initial_hash"] != digest(config)
                or a["manifest"]["original_depth"] != depths[target]
                or slot["run_id"] in seen_ids
            ):
                raise ArtifactError("invalid_slot_identity")
            seen_ids.add(slot["run_id"])
            save_run(a, root)
            # Re-read the published evidence; unavailable/corrupt publication is an explicit slot outcome.
            published = read_fn(slot["run_id"], root)
            validate_artifact(published)
            if published["artifact_digest"] != a["artifact_digest"]:
                raise ArtifactError("published_artifact_mismatch")
            slot.update(
                outcome=a["summary"]["outcome"],
                valid=a["summary"]["valid"],
                replayable=True,
                reason=a["summary"]["reason"],
                metrics=a["summary"],
                evidence_digest=a["evidence_digest"],
            )
            artifacts[(target, policy)] = a
        except ArtifactError as error:
            slot.update(outcome="artifact_error", reason=str(error))
        except Exception as error:
            slot.update(
                outcome="model_error", reason=f"{type(error).__name__}: {error}"
            )
        slots.append(slot)
    slots_by_key = {(slot["target"], slot["policy"]): slot for slot in slots}
    slots = [
        slots_by_key[target, policy]
        for target in sorted(targets)
        for policy in POLICIES
    ]
    pairs = []
    for target in targets:
        pair_slots = [slots_by_key[target, policy] for policy in POLICIES]
        reasons = []
        for slot in pair_slots:
            if not slot["valid"] or slot["outcome"] != "completed":
                reasons.append(
                    f"{slot['policy']}: {slot['outcome']} ({slot['reason']})"
                )
        if not reasons:
            try:
                validate_pair(
                    *(artifacts[(target, policy)] for policy in POLICIES), target
                )
            except ArtifactError as error:
                reasons.append(str(error))
        valid = not reasons
        delta = (
            pair_slots[1]["metrics"]["completion_ms"]
            - pair_slots[0]["metrics"]["completion_ms"]
            if valid
            else None
        )
        pairs.append(
            {
                "target": target,
                "occurrence": 0,
                "depth": depths[target],
                "valid": valid,
                "excluded_reasons": reasons,
                "delta_ms": delta,
                "slots": pair_slots,
            }
        )

    def group_summary(group):
        valid = [p for p in group if p["valid"]]
        policies = {}
        for policy in POLICIES:
            ss = [s for p in group for s in p["slots"] if s["policy"] == policy]
            successes = [s for s in ss if s["valid"] and s["outcome"] == "completed"]
            matched = [s for p in valid for s in p["slots"] if s["policy"] == policy]
            policies[policy] = {
                "attempted": len(ss),
                "outcomes": dict(Counter(s["outcome"] for s in ss)),
                "valid_successes": len(successes),
                "completion_ms": stats(
                    [s["metrics"]["completion_ms"] for s in successes]
                ),
                "paired_completion_ms": stats(
                    [s["metrics"]["completion_ms"] for s in matched]
                ),
                "paired_xy_distance": stats(
                    [sum(s["metrics"]["xy_distance"].values()) for s in matched]
                ),
                "paired_handling_ms": stats(
                    [
                        sum(
                            v
                            for k, v in s["metrics"]["duration_ms"].items()
                            if k not in ("empty_xy", "loaded_xy")
                        )
                        for s in matched
                    ]
                ),
                "blocker_transfers": sum(
                    s["metrics"]["blocker_transfers"] for s in successes
                ),
            }
        return {
            "targets": len(group),
            "valid_pairs": len(valid),
            "excluded_pairs": len(group) - len(valid),
            "delta_ms": stats([p["delta_ms"] for p in valid]),
            "policies": policies,
        }

    experiment = {
        "schema": "asrs-experiment-v1",
        "experiment_id": str(uuid.uuid4()),
        "fixture": config,
        "initial_hash": digest(config),
        "targets": targets,
        "policies": list(POLICIES),
        "slots": slots,
        "pairs": pairs,
        "summary": group_summary(pairs),
        "depth_groups": {
            str(d): group_summary([p for p in pairs if p["depth"] == d])
            for d in range(4)
        },
    }
    experiment["artifact_digest"] = digest(experiment)
    publish_json(
        Path(root) / "experiments" / f"{experiment['experiment_id']}.json", experiment
    )
    return experiment


def read_experiment(experiment_id, root="artifacts"):
    # Reuse run-ID validation form, but no runner or mutable projection.
    import re

    if not re.fullmatch(r"[0-9a-f-]{36}", experiment_id):
        raise ArtifactError("invalid_experiment_id")
    try:
        value = json.loads(
            (Path(root) / "experiments" / f"{experiment_id}.json").read_text()
        )
        if (
            value["schema"] != "asrs-experiment-v1"
            or digest({k: v for k, v in value.items() if k != "artifact_digest"})
            != value["artifact_digest"]
        ):
            raise ArtifactError("invalid_experiment_hash")
        return value
    except (OSError, KeyError, json.JSONDecodeError) as error:
        raise ArtifactError("unavailable_experiment") from error
