import platform
import random
import time
import uuid
from copy import deepcopy
from importlib.metadata import version

import salabim as sim

from asrs.simulation.domain import SCHEMA, Rejected, World, digest, fixture
from asrs.simulation.executor import Executor, StopRun, phase_group
from asrs.strategies.relocation import POLICIES


def resolve_random(seed, draw_index=0):
    if not isinstance(draw_index, int) or not 0 <= draw_index <= 10000:
        raise Rejected("invalid_draw_index")
    rng = random.Random(seed)
    for _ in range(draw_index + 1):
        target = f"B{rng.randrange(27):02}"
    return {
        "seed": seed,
        "draw_index": draw_index,
        "generator": "python-random-randrange-v1",
        "python": platform.python_version(),
        "resolved_target": target,
    }


def run_trial(
    target="B00",
    policy=POLICIES[0],
    *,
    config=None,
    horizon=600000,
    wall_budget=30,
    selection=None,
    proposal=None,
):
    config = deepcopy(fixture() if config is None else config)
    run_id = str(uuid.uuid4())
    started = time.monotonic()
    manifest = {
        "schema": SCHEMA,
        "run_id": run_id,
        "fixture": config,
        "initial_hash": digest(config),
        "target": target,
        "policy": policy,
        "model": config.get("model"),
        "source": None,
        "original_depth": None,
        "selection": selection,
        "stops": {"horizon_ms": horizon, "wall_seconds": wall_budget},
        "units": {"time": "simulation_ms", "distance": "cell_pitch"},
        "dependencies": {
            "python": platform.python_version(),
            "salabim": version("salabim"),
        },
    }
    records, intervals = [], []
    world = None
    env = None

    def now():
        return int(env.now()) if env else 0

    def record(kind, pre=None, **fields):
        snapshot = world.snapshot() if world else None
        entry = {
            "run_id": run_id,
            "seq": len(records),
            "t": now(),
            "kind": kind,
            "cause_seq": len(records) - 1 if records else None,
            "pre_revision": pre
            if pre is not None
            else (world.revision if world else None),
            "post_revision": world.revision if world else None,
            "snapshot": snapshot,
            "snapshot_hash": digest(snapshot),
            **deepcopy(fields),
        }
        records.append(entry)
        return entry["seq"]

    outcome, reason = "stalled", "queue_drained"
    try:
        if (
            policy not in POLICIES
            or not isinstance(horizon, int)
            or isinstance(horizon, bool)
            or horizon < 0
            or wall_budget <= 0
        ):
            raise Rejected("invalid_policy_or_stop")
        if selection and selection["resolved_target"] != target:
            raise Rejected("selection_target_mismatch")
        try:
            world = World(config)
        except (KeyError, TypeError, ValueError) as error:
            raise Rejected(f"malformed_fixture: {error}") from error
        if target not in world.bin_ids:
            raise Rejected("unknown_target")
        source = next(s for s, bins in world.stacks.items() if target in bins)
        manifest.update(
            source=source,
            original_depth=len(world.stacks[source])
            - 1
            - world.stacks[source].index(target),
        )
        record("initial")
        env = sim.Environment(
            trace=False, yieldless=False, time_unit="milliseconds", random_seed=0
        )

        def action(executor):
            nonlocal outcome, reason
            try:
                yield from executor.retrieve(target, source, policy, proposal)
                outcome, reason = "completed", "ws_release_complete"
            except StopRun as stop:
                outcome, reason = stop.outcome, stop.reason
            except Exception as error:
                outcome, reason = "model_error", f"{type(error).__name__}: {error}"

        Executor(
            env=env,
            world=world,
            record=record,
            sequence=lambda: len(records),
            started=started,
            horizon=horizon,
            wall_budget=wall_budget,
            intervals=intervals,
            stop_at_ws=True,
            action=action,
        )
        env.run()
    except Rejected as error:
        outcome, reason = "invalid_input", str(error)
    except Exception as error:
        outcome, reason = "model_error", f"{type(error).__name__}: {error}"
    if world:
        pre = world.revision
        if world.terminal != outcome:
            world.terminal = outcome
            world.revision += 1
        record("terminal", pre, outcome=outcome, reason=reason)
    else:
        record("terminal", outcome=outcome, reason=reason)
    summary = metrics(records, intervals, outcome)
    summary.update(
        outcome=outcome,
        reason=reason,
        stop_t=now(),
        last_trustworthy_seq=len(records) - 1,
        pending_phase=deepcopy(world.active) if world else None,
        valid=outcome != "model_error",
        wall_seconds=time.monotonic() - started,
    )
    artifact = {
        "manifest": manifest,
        "records": records,
        "intervals": intervals,
        "summary": summary,
    }
    artifact["evidence_digest"] = normalized_digest(artifact)
    artifact["artifact_digest"] = digest(artifact)
    return artifact


def metrics(records, intervals, outcome):
    complete = [i for i in intervals if i["actual_end"] is not None]
    groups = {
        "empty_xy": [],
        "loaded_xy": [],
        "empty_vertical": [],
        "loaded_vertical": [],
        "grip_release": [],
    }
    for i in complete:
        key = phase_group(i)
        groups[key].append(i)
    durations = {
        k: sum(i["actual_end"] - i["start"] for i in v) for k, v in groups.items()
    }
    partial = next((i for i in intervals if i["actual_end"] is None), None)
    stop = records[-1]["t"]
    return {
        "definition": "independent-metrics-v1",
        "completion_ms": stop if outcome == "completed" else None,
        "blocker_transfers": sum(
            i["phase"] == "Release" and i["purpose"] == "blocker" for i in complete
        ),
        "duration_ms": durations,
        "xy_distance": {k: len(groups[k]) for k in ("empty_xy", "loaded_xy")},
        "observed_partial_xy": (stop - partial["start"])
        / (partial["due"] - partial["start"])
        if partial and partial["phase"] == "MoveXY"
        else 0,
        "metric_refs": {k: [i["end_seq"] for i in v] for k, v in groups.items()},
        "blocker_refs": [
            i["end_seq"]
            for i in complete
            if i["phase"] == "Release" and i["purpose"] == "blocker"
        ],
        "completion_ref": records[-2]["seq"] if outcome == "completed" else None,
    }


def normalized_digest(artifact):
    m = artifact["manifest"]
    manifest = {k: v for k, v in m.items() if k not in ("run_id", "dependencies")}
    records = [
        {k: v for k, v in r.items() if k != "run_id"} for r in artifact["records"]
    ]
    summary = {k: v for k, v in artifact["summary"].items() if k != "wall_seconds"}
    return digest(
        {
            "manifest": manifest,
            "records": records,
            "intervals": artifact["intervals"],
            "summary": summary,
        }
    )
