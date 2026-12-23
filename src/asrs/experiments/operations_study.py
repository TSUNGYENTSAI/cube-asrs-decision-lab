"""Matched operating-day comparisons: every policy serves the same cases in the simulator."""

import json
import random
import statistics
import time
import uuid
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
from pathlib import Path

import numpy as np
import torch

from asrs.experiments.demand_beliefs import (
    MarkovBelief,
    NeuralBelief,
    OracleBelief,
    frequency_belief,
    prediction_quality,
    request_numbers,
    transition_belief,
    uniform_belief,
)
from asrs.experiments.exact_planner import ExactPlanner
from asrs.experiments.neural import source_metadata
from asrs.experiments.planning import RolloutPlanner, VisitAwarePolicy
from asrs.scenarios.orders import (
    batch_orders,
    demand_transition,
    online_orders,
    sample_requests,
)
from asrs.scenarios.randomized import SPLITS, resolve_scenario
from asrs.simulation.domain import digest
from asrs.simulation.operations import run_operation
from asrs.simulation.persistent import runtime_info
from asrs.storage import publish_json
from asrs.strategies.operations import RulePolicy

SCHEMA = "asrs-operations-study-v1"
HISTORIES = 5
# Popular items of an earlier season; disjoint from the current six.
EARLIER_POPULAR = ("B02", "B07", "B11", "B16", "B20", "B26")


def resolve_case(split, index, condition):
    """One matched day: inventory, requests and release times, shared by all policies."""
    seed = 3 * index + SPLITS.index(split)
    demand, bins = condition["demand"], condition.get("bins", 27)
    case = resolve_scenario(
        inventory_seed=seed,
        demand_seed=seed,
        occupancy=bins,
        demand="hotspot" if demand == "hotspot" else "uniform",
        tasks=condition.get("orders", 100),
    )
    requests = case["workload"]
    if demand == "family":
        requests = sample_requests(
            demand_transition("family", bins=bins), len(requests), seed=f"day:{seed}"
        )
    if demand == "distinct":
        requests = [f"B{number:02}" for number in range(bins)]
        random.Random(f"distinct:{seed}").shuffle(requests)
    interval = condition.get("mean_interval_seconds")
    if interval is None:
        return case["scenario"], batch_orders(requests)
    return case["scenario"], online_orders(
        requests, seed=seed, mean_interval_seconds=interval
    )


@lru_cache(maxsize=None)
def learned_belief(kind, demand, history, history_seed):
    """Fit a predictor on past requests only; evaluated days use other seeds."""
    popular = {"popular": EARLIER_POPULAR} if kind == "stale" else {}
    past = request_numbers(
        sample_requests(
            demand_transition(demand, **popular),
            history,
            seed=f"history:{demand}:{kind == 'stale'}:{history_seed}",
        )
    )
    if kind in ("frequency", "stale"):
        return frequency_belief(past)
    if kind == "transition":
        return transition_belief(past)
    if kind == "neural":
        return NeuralBelief(past, seed=history_seed)
    raise ValueError(f"unknown_predictor: {kind}")


def build_belief(spec, demand, requests, case_index):
    kind = spec["kind"]
    if kind == "none":
        return uniform_belief()
    if kind == "true":
        return MarkovBelief("true", demand_transition(demand))
    if kind == "oracle":
        beyond = MarkovBelief("true", demand_transition(demand))
        return OracleBelief(requests, spec["known"], beyond)
    return learned_belief(kind, demand, spec["history"], case_index % HISTORIES)


@lru_cache(maxsize=None)
def exact_planner(orders, bins):
    return ExactPlanner(tasks=orders, bins=bins)


def build_policy(spec, condition, orders, case_index, planner):
    kind = spec["kind"]
    if kind == "rule":
        return RulePolicy(spec["sequencing"], spec["relocation"], spec["placement"])
    if kind == "exact":
        return exact_planner(len(orders), condition.get("bins", 27))
    requests = request_numbers([order["bin"] for order in orders])
    belief = build_belief(
        spec["belief"], condition["demand"], requests, case_index
    )
    if kind == "visit_aware":
        return VisitAwarePolicy(
            belief, horizon=planner["visit_horizon"], seed=case_index
        )
    if kind == "rollout":
        return RolloutPlanner(
            belief,
            horizon=planner["rollout_horizon"],
            samples=planner["rollout_samples"],
            seed=case_index,
            controls=frozenset(spec["controls"]),
            objective=spec.get("objective", "finish"),
        )
    raise ValueError(f"unknown_policy: {kind}")


def day_metrics(result):
    rows = result["rows"]
    waits = sorted((r["delivered_ms"] - r["release_ms"]) / 1000 for r in rows)
    return {
        "makespan": result["completion_ms"] / 1000,
        "mean_wait": statistics.mean(waits),
        "p95_wait": waits[int(np.ceil(0.95 * len(waits))) - 1],
        "within_10_min": sum(wait <= 600 for wait in waits) / len(waits),
        "orders_in_first_hour": sum(r["delivered_ms"] <= 3_600_000 for r in rows),
        "relocations": sum(r["blockers"] for r in rows),
        "repeats": sum(a["bin"] == b["bin"] for a, b in zip(rows, rows[1:])),
        "busy": sum(r["finished_ms"] - r["start_ms"] for r in rows) / 1000,
    }


def run_arm(arm, config, case_index):
    """One policy on one matched day."""
    torch.set_num_threads(1)
    condition = arm["condition"]
    scenario, orders = resolve_case(
        config["split"], config["start"] + case_index, condition
    )
    policy = build_policy(
        arm["policy"], condition, orders, case_index, config["planner"]
    )
    started = time.perf_counter()
    result = run_operation(
        scenario, orders, policy, visible=condition.get("visible")
    )
    return {
        "arm": arm["id"],
        "case": case_index,
        **day_metrics(result),
        "wall_seconds": time.perf_counter() - started,
        "digest": result["digest"],
    }


def expand_arms(config):
    """Cross every condition with every policy; IDs read `condition/policy`."""
    return [
        {"id": f"{c['id']}/{p['id']}", "condition": c, "policy": p}
        for c, p in product(config["conditions"], config["policies"])
    ]


def paired(rows, reference, metric):
    """Mean difference to the reference on the same days, with its standard error."""
    deltas = [a[metric] - b[metric] for a, b in zip(rows, reference, strict=True)]
    return {
        "mean": statistics.mean(deltas),
        "standard_error": statistics.stdev(deltas) / len(deltas) ** 0.5,
        "wins": sum(delta < 0 for delta in deltas),
    }


METRICS = (
    "makespan",
    "mean_wait",
    "p95_wait",
    "within_10_min",
    "orders_in_first_hour",
    "relocations",
    "repeats",
    "busy",
    "wall_seconds",
)


def summarize(config, rows):
    by_arm = {}
    for row in rows:
        by_arm.setdefault(row["arm"], []).append(row)
    summary = {}
    for arm in expand_arms(config):
        selected = sorted(by_arm[arm["id"]], key=lambda row: row["case"])
        reference = sorted(
            by_arm[f"{arm['condition']['id']}/{config['reference']}"],
            key=lambda row: row["case"],
        )
        summary[arm["id"]] = {
            "condition": arm["condition"]["id"],
            "policy": arm["policy"]["id"],
            "mean": {
                metric: statistics.mean(row[metric] for row in selected)
                for metric in METRICS
            },
            "delta": {
                metric: paired(selected, reference, metric)
                for metric in ("makespan", "mean_wait", "p95_wait")
            },
        }
    return summary


def predictor_quality(config):
    """Forecast scores on the evaluated days, separate from completion time."""
    specs = {}
    for policy in config["policies"]:
        belief = policy.get("belief")
        if belief and belief["kind"] != "oracle":
            specs[json.dumps(belief, sort_keys=True)] = belief
    quality = []
    for condition in config["conditions"]:
        for spec in specs.values():
            if spec["kind"] == "stale" and condition["demand"] != "hotspot":
                continue
            scores = []
            for case_index in range(config["episodes"]):
                _, orders = resolve_case(
                    config["split"], config["start"] + case_index, condition
                )
                requests = request_numbers([order["bin"] for order in orders])
                belief = build_belief(spec, condition["demand"], requests, case_index)
                scores.append(prediction_quality(belief, requests))
            quality.append(
                {
                    "condition": condition["id"],
                    "belief": spec,
                    "log_loss": statistics.mean(s["log_loss"] for s in scores),
                    "top3": statistics.mean(s["top3"] for s in scores),
                }
            )
    return quality


def run_operations_study(config, output, *, workers=1):
    if config["schema"] != SCHEMA:
        raise ValueError("operations_study_schema")
    arms = expand_arms(config)
    directory = Path(output).resolve() / config["name"] / str(uuid.uuid4())
    publish_json(
        directory / "config.json",
        {
            "config": config,
            "source": {**source_metadata(), "files": source_digests()},
            "runtime": runtime_info(),
        },
    )
    print("Operations study:", directory, flush=True)
    started = time.perf_counter()
    jobs = [(arm, case) for case in range(config["episodes"]) for arm in arms]
    with ProcessPoolExecutor(workers) as executor:
        rows = list(
            executor.map(
                run_arm,
                [arm for arm, _ in jobs],
                [config] * len(jobs),
                [case for _, case in jobs],
                chunksize=max(1, min(16, len(jobs) // (workers * 8))),
            )
        )
    report = {
        "schema": SCHEMA,
        "name": config["name"],
        "wall_seconds": time.perf_counter() - started,
        "episodes": len(rows),
        "summary": summarize(config, rows),
    }
    if config.get("score_predictors"):
        report["prediction_quality"] = predictor_quality(config)
    publish_json(directory / "rows.json", rows)
    publish_json(directory / "report.json", report)
    return directory, report


def source_digests():
    """Uncommitted research code cannot be recovered from a revision alone."""
    root = Path(__file__).resolve().parents[1]
    names = (
        "experiments/demand_beliefs.py",
        "experiments/exact_planner.py",
        "experiments/height_model.py",
        "experiments/operations_study.py",
        "experiments/planning.py",
        "scenarios/orders.py",
        "simulation/motion.py",
        "simulation/operations.py",
        "strategies/operations.py",
    )
    return {name: digest((root / name).read_text()) for name in names}
