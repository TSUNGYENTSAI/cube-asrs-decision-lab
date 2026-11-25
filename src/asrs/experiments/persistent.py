"""Paired persistent trajectories, measured budgets and descriptive analysis."""

import json
import math
import statistics
import time
import tracemalloc
import uuid
from collections import Counter
from pathlib import Path

from asrs.experiments.artifacts import ArtifactError, publish_json
from asrs.simulation.domain import canonical, digest
from asrs.simulation.persistent import (
    make_spec,
    read_result,
    run_trajectory,
    save_result,
    validate_result,
    wire_numbers,
)
from asrs.strategies.relocation import PERSISTENT_POLICIES, POLICIES, RANDOM_POLICY


def paired_stats(values):
    return {
        "n": len(values),
        "mean": statistics.mean(values) if values else None,
        "sd": statistics.stdev(values) if len(values) > 1 else None,
        "median": statistics.median(values) if values else None,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
    }


def pair_controls(spec):
    # Treatments differ; scenario, workload and stopping rules must match.
    return {k: v for k, v in spec.items() if k not in ("policy", "policy_seed")}


def validate_pair(left, right):
    validate_result(left)
    validate_result(right)
    if (
        [left["specification"]["policy"], right["specification"]["policy"]]
        != list(POLICIES)
        or left["run_id"] == right["run_id"]
        or pair_controls(left["specification"]) != pair_controls(right["specification"])
    ):
        raise ArtifactError("persistent_pair_controls_mismatch")


def profile_workload(
    tasks=100,
    *,
    scenario=None,
    workload=None,
    provenance=None,
    policies=POLICIES,
    policy_seed=0,
):
    measurements = []
    for policy in policies:
        # Profiling bootstrap only. Study budgets below are derived from these
        # measurements, not inherited from independent retrieval or treated as operating objectives.
        spec = make_spec(
            seed=provenance["seed"] if provenance else 0,
            tasks=tasks,
            policy=policy,
            horizon=100_000_000,
            wall_budget=600,
            scenario=scenario,
            workload=workload,
            provenance=provenance,
            policy_seed=policy_seed,
        )
        start = time.monotonic()
        result = run_trajectory(spec)
        headless_wall = time.monotonic() - start
        if result["summary"]["outcome"] != "completed":
            raise ArtifactError("profiling_trajectory_not_completed")
        tracemalloc.start()
        start = time.monotonic()
        rerun, trace = run_trajectory(spec, trace=True)
        replay_wall = time.monotonic() - start
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        if result["digests"] != rerun["digests"]:
            raise ArtifactError("profiling_determinism_mismatch")
        start = time.monotonic()
        boundaries = [r for r in trace["records"] if r["kind"] == "task_started"]
        # Backend lookup diagnostic; actual browser seek is measured separately.
        for r in boundaries:
            assert trace["records"][r["seq"]]["t"] == r["t"]
        seek_seconds = (time.monotonic() - start) / max(1, len(boundaries))
        measurements.append(
            {
                "policy": policy,
                "tasks": tasks,
                "seed": provenance["seed"] if provenance else 0,
                "headless_wall_seconds": headless_wall,
                "replay_wall_seconds": replay_wall,
                "replay_peak_python_bytes": peak,
                "trace_json_bytes": len(canonical(trace).encode()),
                "headless_result_bytes": len(canonical(result).encode()),
                "backend_task_lookup_nanoseconds": round(seek_seconds * 1_000_000_000),
                "simulation_ms": result["summary"]["stop_t"],
                "digests_match": True,
            }
        )
    wall = max(5, math.ceil(max(m["replay_wall_seconds"] for m in measurements) * 10))
    horizon = max(m["simulation_ms"] for m in measurements) * 3
    return {
        "measurements": measurements,
        "study_stops": {"horizon_ms": horizon, "wall_seconds": wall},
        "budget_rationale": "3x maximum measured simulated time; 10x maximum traced replay wall time, minimum 5s safety guard. Same settings for every treatment/seed; limits are diagnostics, not research performance targets.",
    }


def evaluate_persistent(
    root="artifacts",
    *,
    seeds=range(10),
    tasks=100,
    profiling=None,
    horizon=None,
    wall_budget=None,
    reverse=False,
    run_fn=run_trajectory,
    read_fn=read_result,
    scenario=None,
    workloads=None,
    provenance=None,
    plan=None,
    policies=POLICIES,
    policy_seed=0,
):
    seeds = list(seeds)
    policies = tuple(policies)
    if policies not in (POLICIES, PERSISTENT_POLICIES):
        raise ArtifactError("unsupported_comparison_treatments")
    if not seeds or len(set(seeds)) != len(seeds):
        raise ArtifactError("invalid_persistent_seeds")
    if workloads is not None:
        from asrs.scenarios.controlled import validate_design

        validate_design(scenario, workloads, provenance, seeds, tasks)
    elif scenario is not None or provenance is not None:
        raise ArtifactError("explicit_study_requires_resolved_workloads")
    if plan is not None and plan.get("treatments") != list(policies):
        raise ArtifactError("unsupported_comparison_treatments")
    if horizon is None or wall_budget is None:
        profiling = (
            profile_workload(
                tasks,
                scenario=scenario,
                workload=workloads[seeds[0]] if workloads is not None else None,
                provenance=provenance[seeds[0]] if provenance is not None else None,
                policies=policies,
                policy_seed=policy_seed,
            )
            if profiling is None
            else profiling
        )
        horizon = profiling["study_stops"]["horizon_ms"]
        wall_budget = profiling["study_stops"]["wall_seconds"]
    slots, results = [], {}
    requests = [(seed, policy) for seed in seeds for policy in policies]
    if reverse:
        requests.reverse()
    seen = set()
    for seed, policy in requests:
        spec = make_spec(
            seed,
            policy,
            tasks=tasks,
            horizon=horizon,
            wall_budget=wall_budget,
            scenario=scenario,
            workload=workloads[seed] if workloads is not None else None,
            provenance=provenance[seed] if provenance is not None else None,
            policy_seed=policy_seed,
        )
        slot = {
            "seed": seed,
            "policy": policy,
            "run_id": None,
            "outcome": "model_error",
            "reason": None,
            "eligible": False,
            "available": False,
            "result_digest": None,
            "summary": None,
        }
        try:
            result = run_fn(spec)
            validate_result(result)
            slot["run_id"] = result["run_id"]
            if result["specification"] != spec or result["run_id"] in seen:
                raise ArtifactError("persistent_slot_identity_mismatch")
            seen.add(result["run_id"])
            save_result(result, root)
            published = read_fn(result["run_id"], root)
            validate_result(published)
            if published["result_digest"] != result["result_digest"]:
                raise ArtifactError("persistent_publication_mismatch")
            slot.update(
                outcome=result["summary"]["outcome"],
                reason=result["summary"]["reason"],
                available=True,
                eligible=result["summary"]["outcome"] == "completed",
                result_digest=result["result_digest"],
                summary=result["summary"],
            )
            results[(seed, policy)] = result
        except ArtifactError as error:
            slot.update(outcome="artifact_error", reason=str(error))
        except Exception as error:
            slot.update(
                outcome="model_error", reason=f"{type(error).__name__}: {error}"
            )
        slots.append(slot)
    slots_by_key = {(slot["seed"], slot["policy"]): slot for slot in slots}
    slots = [slots_by_key[seed, policy] for seed in seeds for policy in policies]
    pairs = []
    for seed in seeds:
        members = [slots_by_key[seed, policy] for policy in POLICIES]
        reasons = [
            f"{s['policy']}: {s['outcome']} ({s['reason']})"
            for s in members
            if not s["eligible"]
        ]
        if not reasons:
            try:
                validate_pair(*(results[(seed, p)] for p in POLICIES))
            except ArtifactError as error:
                reasons.append(str(error))
        eligible = not reasons
        left, right = (s["summary"] for s in members)
        contrasts = []
        if RANDOM_POLICY in policies:
            random_slot = slots_by_key[seed, RANDOM_POLICY]
            random_reasons = [
                f"{s['policy']}: {s['outcome']} ({s['reason']})"
                for s in (members[0], random_slot)
                if not s["eligible"]
            ]
            if not random_reasons:
                a, b = results[(seed, POLICIES[0])], results[(seed, RANDOM_POLICY)]
                if a["run_id"] == b["run_id"] or pair_controls(
                    a["specification"]
                ) != pair_controls(b["specification"]):
                    random_reasons.append("persistent_random_controls_mismatch")
            contrasts.append(
                {
                    "policy": RANDOM_POLICY,
                    "reference": POLICIES[0],
                    "eligible": not random_reasons,
                    "excluded_reasons": random_reasons,
                    "delta_ms": random_slot["summary"]["completion_ms"]
                    - left["completion_ms"]
                    if not random_reasons
                    else None,
                }
            )
            members.append(random_slot)
        pairs.append(
            {
                "seed": seed,
                "eligible": eligible,
                "excluded_reasons": reasons,
                "delta_ms": right["completion_ms"] - left["completion_ms"]
                if eligible
                else None,
                "delta_blockers": right["blocker_relocations"]
                - left["blocker_relocations"]
                if eligible
                else None,
                "slots": members,
                "contrasts": contrasts,
            }
        )
    index = {
        "schema": "asrs-persistent-study-v1",
        "experiment_id": str(uuid.uuid4()),
        "design": {
            "scenario": scenario,
            "provenance": {str(k): v for k, v in provenance.items()}
            if provenance
            else None,
            "comparison_plan": plan,
        },
        "tasks_per_trajectory": tasks,
        "seeds": seeds,
        "policies": list(policies),
        "stops": {"horizon_ms": horizon, "wall_seconds": wall_budget},
        "profiling": profiling,
        "slots": slots,
        "pairs": pairs,
        "summary": {
            "planned_trajectories": len(requests),
            "planned_pairs": len(seeds),
            "valid_pairs": sum(p["eligible"] for p in pairs),
            "excluded_pairs": sum(not p["eligible"] for p in pairs),
            "outcomes": dict(Counter(s["outcome"] for s in slots)),
            "noncompleted_trajectories": sum(not s["eligible"] for s in slots),
            "delta_ms": paired_stats([p["delta_ms"] for p in pairs if p["eligible"]]),
            "delta_blockers": paired_stats(
                [p["delta_blockers"] for p in pairs if p["eligible"]]
            ),
            "contrasts": {
                p: paired_stats(
                    [
                        c["delta_ms"]
                        for row in pairs
                        for c in row["contrasts"]
                        if c["policy"] == p and c["eligible"]
                    ]
                )
                for p in policies
                if p not in POLICIES
            },
        },
    }
    index = wire_numbers(index)
    index["artifact_digest"] = digest(index)
    publish_json(
        Path(root) / "persistent-studies" / f"{index['experiment_id']}.json", index
    )
    return index


def read_study(experiment_id, root="artifacts"):
    import re

    if not re.fullmatch(r"[0-9a-f-]{36}", experiment_id):
        raise ArtifactError("invalid_persistent_study_id")
    try:
        value = json.loads(
            (Path(root) / "persistent-studies" / f"{experiment_id}.json").read_text()
        )
        if (
            value["schema"]
            not in ("asrs-persistent-study-v1", "asrs-persistent-matrix-v1")
            or digest({k: v for k, v in value.items() if k != "artifact_digest"})
            != value["artifact_digest"]
        ):
            raise ArtifactError("persistent_study_hash")
        return value
    except (OSError, KeyError, ValueError) as error:
        raise ArtifactError("unavailable_persistent_study") from error


def evaluate_matrix(root="artifacts", *, seeds=range(10), case_ids=None, tasks=None):
    """Resolve the finite plan, then use the existing paired evaluator per case."""
    import random

    from asrs.experiments.design import comparison_plan
    from asrs.scenarios.controlled import CASES, resolve_case
    from asrs.simulation.persistent import replay

    seeds = list(seeds)
    case_ids = list(CASES) if case_ids is None else list(case_ids)
    if (
        not seeds
        or len(set(seeds)) != len(seeds)
        or not case_ids
        or len(set(case_ids)) != len(case_ids)
    ):
        raise ArtifactError("invalid_matrix_plan")
    plan = comparison_plan()
    plan.update(cases=case_ids, seeds=seeds)
    designs = {c: {s: resolve_case(c, s, tasks) for s in seeds} for c in case_ids}
    profiles = {
        c: profile_workload(len(d[seeds[0]]["workload"]), **d[seeds[0]])
        for c, d in designs.items()
    }
    horizon = max(p["study_stops"]["horizon_ms"] for p in profiles.values())
    wall = max(p["study_stops"]["wall_seconds"] for p in profiles.values())
    studies = []
    for c, designs_by_seed in designs.items():
        first = designs_by_seed[seeds[0]]
        study = evaluate_persistent(
            root,
            seeds=seeds,
            tasks=len(first["workload"]),
            scenario=first["scenario"],
            workloads={s: d["workload"] for s, d in designs_by_seed.items()},
            provenance={s: d["provenance"] for s, d in designs_by_seed.items()},
            plan=plan,
            profiling=profiles[c],
            horizon=horizon,
            wall_budget=wall,
        )
        studies.append({"case_id": c, "study": study})
    rng = random.Random(plan["bootstrap_seed"])
    # Whole-seed blocks, common resamples across all cells/contrasts. Missing
    # seeds stay missing, never wrap or substitute another seed.
    blocks = [
        [rng.randrange(len(seeds)) for _ in seeds]
        for _ in range(plan["bootstrap_resamples"])
    ]

    def summarize(mapping):
        valid = [s for s in seeds if s in mapping]
        vals = [mapping[s] for s in valid]
        means = []
        for row in blocks:
            sampled = [mapping[seeds[i]] for i in row if seeds[i] in mapping]
            if sampled:
                means.append(statistics.mean(sampled))
        means.sort()
        return {
            **paired_stats(vals),
            "seeds": valid,
            "excluded_seeds": [s for s in seeds if s not in mapping],
            "ci95": [
                means[int(0.025 * (len(means) - 1))],
                means[int(0.975 * (len(means) - 1))],
            ]
            if len(vals) > 1
            else None,
        }

    effects, normalized, relative, windows, verification = {}, {}, {}, {}, []
    prefix = []
    loaded = {}
    for entry in studies:
        c, study = entry["case_id"], entry["study"]
        effects[c] = {p["seed"]: p["delta_ms"] for p in study["pairs"] if p["eligible"]}
        relative[c] = {
            p["seed"]: 100 * p["delta_ms"] / p["slots"][0]["summary"]["completion_ms"]
            for p in study["pairs"]
            if p["eligible"]
        }
        normalized[c] = {
            s: v / study["tasks_per_trajectory"] for s, v in effects[c].items()
        }
        windows[c] = {}
        for pair in study["pairs"]:
            runs = []
            for slot in pair["slots"]:
                if not slot["available"]:
                    verification.append(
                        {
                            "case_id": c,
                            "seed": pair["seed"],
                            "run_id": slot["run_id"],
                            "status": "unavailable",
                        }
                    )
                    continue
                run = read_result(slot["run_id"], root)
                try:
                    check = replay(run)
                except Exception as error:
                    check = {
                        "status": "not_verified",
                        "reason": f"{type(error).__name__}: {error}",
                    }
                verification.append(
                    {
                        "case_id": c,
                        "seed": pair["seed"],
                        "run_id": run["run_id"],
                        "status": check["status"],
                        "reason": check["reason"],
                    }
                )
                loaded[(c, pair["seed"], slot["policy"])] = run
                runs.append(run)
            if pair["eligible"]:
                for label, a, b in [
                    ("first100", 0, 100),
                    ("after100", 100, 500),
                    (
                        "last100",
                        max(0, study["tasks_per_trajectory"] - 100),
                        study["tasks_per_trajectory"],
                    ),
                ]:
                    left, right = [r["tasks"][a:b] for r in runs]
                    if left and len(left) == len(right):
                        windows[c].setdefault(label, {})[pair["seed"]] = (
                            sum(t["cycle_ms"] for t in right)
                            - sum(t["cycle_ms"] for t in left)
                        ) / len(left)
    if "Reference" in case_ids and "H500" in case_ids:
        for seed in seeds:
            for policy in POLICIES:
                a, b = (
                    loaded.get(("Reference", seed, policy)),
                    loaded.get(("H500", seed, policy)),
                )
                ok = bool(
                    a
                    and b
                    and len(a["tasks"]) >= 100
                    and len(b["tasks"]) >= 100
                    and a["tasks"][:100] == b["tasks"][:100]
                )
                prefix.append(
                    {"seed": seed, "policy": policy, "metrics_inventory_match": ok}
                )
    contrasts = {}
    if "Reference" in effects:
        for c in case_ids:
            if c == "Reference":
                continue
            # Horizons compare per-request costs, occupancy/demand compare totals.
            source = normalized if c == "H500" else effects
            contrasts[c] = summarize(
                {
                    s: source[c][s] - source["Reference"][s]
                    for s in seeds
                    if s in source[c] and s in source["Reference"]
                }
            )
    matrix = {
        "schema": "asrs-persistent-matrix-v1",
        "experiment_id": str(uuid.uuid4()),
        "plan": plan,
        "studies": studies,
        "stops": {"horizon_ms": horizon, "wall_seconds": wall},
        "analysis": {
            "effects_ms": {c: summarize(v) for c, v in effects.items()},
            "per_request_ms": {c: summarize(v) for c, v in normalized.items()},
            "relative_percent": {c: summarize(v) for c, v in relative.items()},
            "sensitivity": contrasts,
            "windows_per_request_ms": {
                c: {w: summarize(v) for w, v in ws.items()} for c, ws in windows.items()
            },
            "prefix_checks": prefix,
            "verification": verification,
        },
        "summary": {
            "planned_trajectories": sum(
                s["study"]["summary"]["planned_trajectories"] for s in studies
            ),
            "valid_pairs": sum(s["study"]["summary"]["valid_pairs"] for s in studies),
            "outcomes": dict(
                Counter(
                    slot["outcome"] for s in studies for slot in s["study"]["slots"]
                )
            ),
        },
    }
    matrix = wire_numbers(matrix)
    matrix["artifact_digest"] = digest(matrix)
    publish_json(
        Path(root) / "persistent-studies" / f"{matrix['experiment_id']}.json", matrix
    )
    return matrix
