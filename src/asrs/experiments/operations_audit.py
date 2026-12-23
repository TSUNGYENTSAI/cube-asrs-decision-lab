"""Check finished studies: matched workloads, reproducible days, and where time goes."""

import json
import statistics
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import torch

from asrs.experiments.operations_study import (
    build_policy,
    day_metrics,
    expand_arms,
    resolve_case,
)
from asrs.simulation.domain import digest
from asrs.simulation.operations import check_motion, run_operation


def time_shares(intervals):
    """Seconds per activity; together they cover all robot work."""
    seconds = dict.fromkeys(("digging", "fetching", "returning", "driving_to_order"), 0)
    for motion in intervals:
        length = (motion["actual_end"] - motion["start"]) / 1000
        if motion["purpose"] == "blocker":
            seconds["digging"] += length
        elif motion["purpose"] == "return":
            seconds["returning"] += length
        elif motion["phase"] == "MoveXY" and not motion["loaded"]:
            seconds["driving_to_order"] += length
        else:
            seconds["fetching"] += length
    return seconds


def waiting_when_choosing(rows):
    """Mean number of released, unstarted orders whenever the next one was chosen."""
    return statistics.mean(
        sum(
            other["release_ms"] <= row["start_ms"] <= other["start_ms"]
            for other in rows
        )
        for row in rows
    )


def audit_day(config, arm, case_index, recorded):
    """Repeat one studied day from scratch and verify it independently."""
    torch.set_num_threads(1)
    condition = arm["condition"]
    scenario, orders = resolve_case(
        config["split"], config["start"] + case_index, condition
    )
    policy = build_policy(
        arm["policy"], condition, orders, case_index, config["planner"]
    )
    result, trace = run_operation(
        scenario, orders, policy, visible=condition.get("visible"), trace=True
    )
    check_motion({**result, **trace})
    served = sorted(row["order"] for row in result["rows"])
    metrics = day_metrics(result)
    shares = time_shares(trace["intervals"])
    return {
        "arm": arm["id"],
        "condition": condition["id"],
        "case": case_index,
        "inputs": digest({"scenario": scenario, "orders": orders}),
        "reproduced": result["digest"] == recorded["digest"]
        and all(metrics[name] == recorded[name] for name in metrics),
        "every_order_served_once": served == list(range(len(orders))),
        "work_adds_up": abs(sum(shares.values()) - metrics["busy"]) < 1e-6,
        "seconds": shares,
        "waiting_when_choosing": waiting_when_choosing(result["rows"]),
    }


def audit_study(study, *, cases, workers=1, arms=None):
    """Audit some days of every arm; `arms` limits the check to selected IDs."""
    study = Path(study)
    config = json.loads((study / "config.json").read_text())["config"]
    recorded = {
        (row["arm"], row["case"]): row
        for row in json.loads((study / "rows.json").read_text())
    }
    selected = [
        arm for arm in expand_arms(config) if arms is None or arm["id"] in arms
    ]
    jobs = [(arm, case) for case in cases for arm in selected]
    with ProcessPoolExecutor(workers) as executor:
        days = list(
            executor.map(
                audit_day,
                [config] * len(jobs),
                [arm for arm, _ in jobs],
                [case for _, case in jobs],
                [recorded[arm["id"], case] for arm, case in jobs],
                chunksize=4,
            )
        )
    inputs = {}
    for day in days:
        inputs.setdefault((day["condition"], day["case"]), set()).add(day["inputs"])
    return {
        "study": f"{config['name']}/{study.name}",
        "days_checked": len(days),
        "same_inputs_for_every_policy": all(len(seen) == 1 for seen in inputs.values()),
        # Conditions may share days on purpose, such as those that only hide orders.
        "different_days_within_condition": all(
            len({frozenset(inputs[condition, case]) for case in cases}) == len(cases)
            for condition in {condition for condition, _ in inputs}
        ),
        "reproduced": all(day["reproduced"] for day in days),
        "every_order_served_once": all(day["every_order_served_once"] for day in days),
        "work_adds_up": all(day["work_adds_up"] for day in days),
        "mechanism": {
            arm["id"]: {
                "waiting_when_choosing": statistics.mean(
                    day["waiting_when_choosing"]
                    for day in days
                    if day["arm"] == arm["id"]
                ),
                **{
                    part: statistics.mean(
                        day["seconds"][part] for day in days if day["arm"] == arm["id"]
                    )
                    for part in ("digging", "fetching", "returning", "driving_to_order")
                },
            }
            for arm in selected
        },
    }
