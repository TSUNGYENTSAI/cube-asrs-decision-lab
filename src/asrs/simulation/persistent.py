"""Persistent tasks; compact durable results and verified backend re-simulation.

No trace is retained during headless execution. Metrics and the event hash are
reduced online; a replay-only sink captures snapshots and intervals temporarily.
"""

import math
import platform
import random
import re
import time
import uuid
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import salabim as sim

from asrs.simulation.domain import Rejected, World, canonical, digest, fixture
from asrs.simulation.executor import Executor, StopRun, phase_group
from asrs.storage import ArtifactError, publish_json
from asrs.strategies.relocation import PERSISTENT_POLICIES, POLICIES, RANDOM_POLICY

RESULT_SCHEMA = "asrs-persistent-result-v1"
from asrs.strategies.return_placement import (
    RETURN_TO_TASK_SOURCE,
    ReturnContext,
    ReturnToTaskSource,
)

OUTCOMES = {
    "completed",
    "invalid_input",
    "infeasible",
    "policy_error",
    "censored",
    "timed_out",
    "stalled",
    "model_error",
}
GROUPS = ("empty_xy", "loaded_xy", "empty_vertical", "loaded_vertical", "grip_release")


def runtime_info():
    return {"python": platform.python_version(), "salabim": version("salabim")}


def wire_numbers(value):
    """Keep integral numeric values integral across Python/JavaScript JSON."""
    if isinstance(value, dict):
        return {k: wire_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [wire_numbers(v) for v in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def make_spec(
    seed=0,
    policy=POLICIES[0],
    *,
    tasks=100,
    workload=None,
    scenario=None,
    horizon=10_000_000,
    wall_budget=60,
    provenance=None,
    policy_seed=0,
):
    config = deepcopy(fixture() if scenario is None else scenario)
    bins = World(config).bin_ids
    rng = random.Random(seed)
    requests = (
        list(workload)
        if workload is not None
        else [bins[rng.randrange(len(bins))] for _ in range(tasks)]
    )
    spec = {
        "schema": "asrs-persistent-spec-v1",
        "scenario": config,
        "initial_hash": digest(config),
        "workload": requests,
        "workload_hash": digest(requests),
        "generator": {
            "id": "python-random-randrange-v1",
            "seed": seed,
            "python": platform.python_version(),
            "explicit": workload is not None,
        },
        "policy": policy,
        "return_strategy": RETURN_TO_TASK_SOURCE,
        "lifecycle": "persistent-retrieve-return-retract-v1",
        "metrics": "persistent-metrics-v1",
        "digests": "sha256-canonical-events-state-metrics-v1",
        "stops": {"horizon_ms": horizon, "wall_seconds": wall_budget},
        "runtime": runtime_info(),
    }
    if policy == RANDOM_POLICY:
        spec["policy_seed"] = policy_seed
    if provenance is not None:
        spec["design"] = deepcopy(provenance)
    validate_spec(spec)
    return spec


def validate_spec(spec):
    try:
        if (
            spec["schema"] != "asrs-persistent-spec-v1"
            or spec["policy"] not in PERSISTENT_POLICIES
            or spec["return_strategy"] != RETURN_TO_TASK_SOURCE
        ):
            raise Rejected("unsupported_persistent_treatment")
        if (
            spec["lifecycle"] != "persistent-retrieve-return-retract-v1"
            or spec["metrics"] != "persistent-metrics-v1"
            or spec["digests"] != "sha256-canonical-events-state-metrics-v1"
        ):
            raise Rejected("unsupported_persistent_definition")
        if spec["policy"] == RANDOM_POLICY:
            seed = spec.get("policy_seed")
            if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
                raise Rejected("invalid_policy_seed")
        elif "policy_seed" in spec:
            raise Rejected("unexpected_policy_seed")
        world = World(spec["scenario"])
        requests = spec["workload"]
        if (
            not isinstance(requests, list)
            or not 1 <= len(requests) <= 1000
            or any(b not in world.bin_ids for b in requests)
        ):
            raise Rejected("invalid_persistent_workload")
        if (
            digest(spec["scenario"]) != spec["initial_hash"]
            or digest(requests) != spec["workload_hash"]
        ):
            raise Rejected("persistent_spec_hash")
        if "design" in spec:
            from asrs.scenarios.controlled import validate_design

            seed = spec["generator"]["seed"]
            validate_design(
                spec["scenario"],
                {seed: requests},
                {seed: spec["design"]},
                [seed],
                len(requests),
            )
        h, w = spec["stops"]["horizon_ms"], spec["stops"]["wall_seconds"]
        if (
            not isinstance(h, int)
            or isinstance(h, bool)
            or h < 0
            or not isinstance(w, (int, float))
            or isinstance(w, bool)
            or not math.isfinite(w)
            or w <= 0
        ):
            raise Rejected("invalid_persistent_stops")
        return spec
    except (KeyError, TypeError, ValueError) as error:
        raise Rejected(f"malformed_persistent_spec: {error}") from error


def distribution(values):
    values = sorted(values)
    n = len(values)
    return {
        "n": n,
        "mean": sum(values) / n if n else None,
        "median": values[math.ceil(0.5 * n) - 1] if n else None,
        "p90": values[math.ceil(0.9 * n) - 1] if n else None,
        "p95": values[math.ceil(0.95 * n) - 1] if n else None,
        "min": values[0] if n else None,
        "max": values[-1] if n else None,
    }


def inventory(world):
    heights = {s: len(bins) for s, bins in world.stacks.items()}
    histogram = [sum(h > d for h in heights.values()) for d in range(4)]
    return {
        "heights": heights,
        "free": {
            s: world.config["stacks"][s]["capacity"] - h for s, h in heights.items()
        },
        "depth_histogram": histogram,
        "top_accessible": sum(h > 0 for h in heights.values()),
    }


def _start_trajectory(
    spec,
    *,
    trace=False,
    proposal=None,
    observed_stop=None,
    decision=None,
    decision_policy=None,
):
    """Build the authoritative persistent-task process; callers advance only this salabim env."""
    validate_spec(spec)
    spec = wire_numbers(deepcopy(spec))
    run_id = str(uuid.uuid4())
    world = World(spec["scenario"])
    env = sim.Environment(
        trace=False, yieldless=False, time_unit="milliseconds", random_seed=0
    )
    started = time.monotonic()
    event_hash = sha256()
    seq = 0
    tasks = []
    current = None
    records = [] if trace else None
    intervals = [] if trace else None
    outcome, reason = "stalled", "queue_drained"
    cutoff = None

    # Replaying a wall interruption uses its saved logical event cutoff. The host
    # deadline is disabled only for verification, never during ordinary execution.
    def record(kind, pre=None, **fields):
        nonlocal seq
        snapshot = world.snapshot() if trace else None
        event = {
            "seq": seq,
            "t": int(env.now()),
            "kind": kind,
            "task_index": current["index"] if current else None,
            "pre_revision": world.revision if pre is None else pre,
            "post_revision": world.revision,
            "snapshot_hash": digest(snapshot) if trace else world.state_digest(),
            **deepcopy(fields),
        }
        event_hash.update((canonical(event) + "\n").encode())
        if trace:
            records.append({"run_id": run_id, **event, "snapshot": snapshot})
        seq += 1
        if observed_stop and kind != "terminal" and seq == observed_stop["event_count"]:
            raise StopRun("timed_out", "wall_budget")
        return seq - 1

    def phase_done(i):
        group = phase_group(i)
        current["duration_ms"][group] += i["actual_end"] - i["start"]
        if i["phase"] == "MoveXY":
            current["xy_distance"]["loaded" if i["loaded"] else "empty"] += 1
        if i["phase"] == "Release":
            if i["purpose"] == "blocker":
                current["blocker_relocations"] += 1
            elif i["purpose"] == "target":
                current["delivered_t"] = int(env.now())
            else:
                current["returned_t"] = int(env.now())

    def action(executor):
        nonlocal current, outcome, reason
        try:
            for index, target in enumerate(spec["workload"]):
                if (
                    not observed_stop
                    and time.monotonic() - started >= spec["stops"]["wall_seconds"]
                ):
                    raise StopRun("timed_out", "wall_budget")
                if int(env.now()) >= spec["stops"]["horizon_ms"]:
                    raise StopRun("censored", "horizon")
                source = next(s for s, bins in world.stacks.items() if target in bins)
                current = {
                    "index": index,
                    "target": target,
                    "source": source,
                    "depth": len(world.stacks[source])
                    - 1
                    - world.stacks[source].index(target),
                    "start_t": int(env.now()),
                    "delivered_t": None,
                    "returned_t": None,
                    "end_t": None,
                    "start_seq": seq,
                    "end_seq": None,
                    "blocker_relocations": 0,
                    "duration_ms": dict.fromkeys(GROUPS, 0),
                    "xy_distance": {"empty": 0, "loaded": 0},
                    "outcome": "started",
                    "inventory_start": inventory(world),
                }
                tasks.append(current)
                record(
                    "task_started", target=target, source=source, depth=current["depth"]
                )
                executor.task_index = index
                executor.task_count = len(spec["workload"])
                yield from executor.retrieve(target, source, spec["policy"], proposal)
                record("retrieval_delivered", target=target)
                op = f"o{executor.operation_count}"
                executor.operation_count += 1
                destination = ReturnToTaskSource()(ReturnContext(target, source))
                yield from executor.transfer("W0", destination, target, "return", op)
                world.check()
                if (
                    world.ws
                    or world.robot["cargo"]
                    or world.active
                    or world.claims
                    or world.locks
                    or sum(map(len, world.stacks.values())) != len(world.bin_ids)
                ):
                    raise Rejected("invalid_task_completion")
                current.update(
                    end_t=int(env.now()),
                    end_seq=seq,
                    outcome="completed",
                    inventory_end=inventory(world),
                )
                record("task_completed", target=target)
            outcome, reason = "completed", "workload_completed"
        except StopRun as stop:
            outcome, reason = stop.outcome, stop.reason
        except Exception as error:
            # Only explicit proposal rejection is a policy_error (StopRun above).
            # Unexpected Domain/physical validation failures belong to the model.
            outcome, reason = "model_error", f"{type(error).__name__}: {error}"

    executor = Executor(
        env=env,
        world=world,
        record=record,
        sequence=lambda: seq,
        started=started,
        horizon=spec["stops"]["horizon_ms"],
        wall_budget=float("inf") if observed_stop else spec["stops"]["wall_seconds"],
        intervals=intervals,
        phase_done=phase_done,
        action=action,
        check_wall_after=False,
        decision=decision,
        decision_policy=decision_policy,
        policy_seed=spec.get("policy_seed", 0),
    )

    initialized = False

    def advance():
        nonlocal outcome, reason, initialized
        try:
            if not initialized:
                initialized = True
                record("initial")
            env.run()
        except StopRun as stop:
            outcome, reason = stop.outcome, stop.reason

    def finish():
        nonlocal outcome, reason, cutoff, tasks
        cutoff = {
            "event_count": seq,
            "t": int(env.now()),
            "phase_id": world.active["id"] if world.active else None,
            "phase_elapsed_ms": int(env.now()) - world.active["start"]
            if world.active
            else None,
        }
        if current and current["outcome"] == "started":
            current["outcome"] = outcome
        pre = world.revision
        world.terminal = outcome
        world.revision += 1
        record("terminal", pre, outcome=outcome, reason=reason)
        for task in tasks:
            task["retrieval_ms"] = (
                task["delivered_t"] - task["start_t"]
                if task["delivered_t"] is not None
                else None
            )
            task["cycle_ms"] = (
                task["end_t"] - task["start_t"] if task["end_t"] is not None else None
            )
            task["return_ms"] = (
                task["end_t"] - task["delivered_t"]
                if task["end_t"] is not None
                else None
            )
        completed = [t for t in tasks if t["outcome"] == "completed"]
        cycles = [t["cycle_ms"] for t in completed]
        durations = {g: sum(t["duration_ms"][g] for t in tasks) for g in GROUPS}
        cumulative = 0
        for task in tasks:
            cumulative += task["cycle_ms"] or 0
            task["cumulative_ms"] = cumulative if task["cycle_ms"] is not None else None
            prefix = [
                t["cycle_ms"]
                for t in tasks[max(0, task["index"] - 9) : task["index"] + 1]
                if t["cycle_ms"] is not None
            ]
            task["rolling_cycle_ms"] = sum(prefix) / len(prefix) if prefix else None
        summary = {
            "definition": "persistent-metrics-v1",
            "outcome": outcome,
            "reason": reason,
            "stop_t": int(env.now()),
            "completion_ms": int(env.now()) if outcome == "completed" else None,
            "planned": len(spec["workload"]),
            "started": len(tasks),
            "delivered": sum(t["delivered_t"] is not None for t in tasks),
            "completed": len(completed),
            "interrupted": len(tasks) - len(completed),
            "not_started": len(spec["workload"]) - len(tasks),
            "blocker_relocations": sum(t["blocker_relocations"] for t in tasks),
            "duration_ms": durations,
            "cycle_ms": distribution(cycles),
            "retrieval_ms": distribution(
                [t["retrieval_ms"] for t in tasks if t["retrieval_ms"] is not None]
            ),
            "windows": [
                {
                    "first": a + 1,
                    "last": min(a + 10, len(spec["workload"])),
                    "cycle_ms": distribution(
                        [
                            t["cycle_ms"]
                            for t in tasks[a : a + 10]
                            if t["cycle_ms"] is not None
                        ]
                    ),
                    "blocker_relocations": sum(
                        t["blocker_relocations"] for t in tasks[a : a + 10]
                    ),
                }
                for a in range(0, len(spec["workload"]), 10)
            ],
        }
        tasks, summary = wire_numbers(tasks), wire_numbers(summary)
        result = {
            "schema": RESULT_SCHEMA,
            "run_id": run_id,
            "specification": spec,
            "spec_digest": digest(spec),
            "tasks": tasks,
            "summary": summary,
            "observed_stop": cutoff,
            "digests": {
                "events": event_hash.hexdigest(),
                "state": world.state_digest(),
                "metrics": digest({"tasks": tasks, "summary": summary}),
            },
            "execution": {"wall_seconds": round(time.monotonic() - started, 6)},
        }
        result["result_digest"] = digest(result)
        validate_result(result)
        if not trace:
            return result
        transient = {
            "manifest": {
                "schema": "asrs-persistent-trace-v1",
                "run_id": run_id,
                "target": spec["workload"][0],
                "policy": spec["policy"],
                "fixture": spec["scenario"],
                "initial_hash": spec["initial_hash"],
                "spec_digest": result["spec_digest"],
                "original_depth": tasks[0]["depth"] if tasks else 0,
                "selection": None,
            },
            "records": records,
            "intervals": intervals,
            "summary": {
                **summary,
                "valid": outcome != "model_error",
                "blocker_transfers": summary["blocker_relocations"],
                "last_trustworthy_seq": seq - 1,
                "xy_distance": {
                    k: sum(t["xy_distance"][k] for t in tasks)
                    for k in ("empty", "loaded")
                },
            },
        }
        transient["evidence_digest"] = result["digests"]["events"]
        transient["artifact_digest"] = digest(transient)
        return result, transient

    return env, world, executor, advance, finish


def run_trajectory(spec, *, trace=False, proposal=None, observed_stop=None):
    _, _, _, advance, finish = _start_trajectory(
        spec, trace=trace, proposal=proposal, observed_stop=observed_stop
    )
    advance()
    return finish()


def validate_result(result):
    try:
        if (
            result["schema"] != RESULT_SCHEMA
            or digest({k: v for k, v in result.items() if k != "result_digest"})
            != result["result_digest"]
        ):
            raise ArtifactError("persistent_result_hash_or_schema")
        spec, tasks, s = result["specification"], result["tasks"], result["summary"]
        validate_spec(spec)
        if (
            digest(spec) != result["spec_digest"]
            or digest({"tasks": tasks, "summary": s}) != result["digests"]["metrics"]
        ):
            raise ArtifactError("persistent_spec_or_metrics_hash")
        if (
            s["outcome"] not in OUTCOMES
            or s["planned"] != len(spec["workload"])
            or s["started"] != len(tasks)
            or s["started"] + s["not_started"] != s["planned"]
            or s["completed"] + s["interrupted"] != s["started"]
        ):
            raise ArtifactError("persistent_denominators")
        if s["completed"] != sum(t["outcome"] == "completed" for t in tasks) or s[
            "delivered"
        ] != sum(t["delivered_t"] is not None for t in tasks):
            raise ArtifactError("persistent_task_counts")
        for index, task in enumerate(tasks):
            if (
                task["index"] != index
                or task["target"] != spec["workload"][index]
                or (index and task["start_t"] != tasks[index - 1]["end_t"])
            ):
                raise ArtifactError("persistent_task_sequence")
            if task["cycle_ms"] is not None and (
                task["cycle_ms"] != task["end_t"] - task["start_t"]
                or sum(task["duration_ms"].values()) != task["cycle_ms"]
            ):
                raise ArtifactError("persistent_task_cost")
        if s["outcome"] == "completed" and (
            s["completed"] != s["planned"]
            or sum(t["cycle_ms"] for t in tasks) != s["completion_ms"]
            or sum(s["duration_ms"].values()) != s["completion_ms"]
        ):
            raise ArtifactError("persistent_completion_reconciliation")
        return result
    except (KeyError, TypeError, ValueError, IndexError, Rejected) as error:
        if isinstance(error, ArtifactError):
            raise
        raise ArtifactError("malformed_persistent_result") from error


def save_result(result, root="artifacts"):
    validate_result(result)
    return publish_json(
        Path(root) / "persistent-runs" / f"{result['run_id']}.json", result
    )


def read_result(run_id, root="artifacts"):
    import json

    if not re.fullmatch(r"[0-9a-f-]{36}", run_id):
        raise ArtifactError("invalid_persistent_run_id")
    try:
        return validate_result(
            json.loads((Path(root) / "persistent-runs" / f"{run_id}.json").read_text())
        )
    except (OSError, ValueError) as error:
        raise ArtifactError("unavailable_persistent_result") from error


def replay(result):
    validate_result(result)
    check = {
        "status": "not_verified",
        "reason": None,
        "expected": result["digests"],
        "actual": None,
        "trace": None,
    }
    start = time.monotonic()
    cutoff = (
        result["observed_stop"] if result["summary"]["outcome"] == "timed_out" else None
    )
    candidate, trace = run_trajectory(
        result["specification"], trace=True, observed_stop=cutoff
    )
    check["actual"] = candidate["digests"]
    check["wall_seconds"] = time.monotonic() - start
    if candidate["digests"] != result["digests"]:
        check["reason"] = "normalized_digest_mismatch"
        return check
    check.update(
        status="verified",
        reason="observed_prefix_verified" if cutoff else "metrics_state_events_match",
        trace=trace,
    )
    return check
