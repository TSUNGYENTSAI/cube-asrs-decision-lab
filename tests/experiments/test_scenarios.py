import pytest
from asrs.simulation.domain import Rejected, World, digest
from asrs.strategies.relocation import POLICIES
from asrs.training.environment import run_baseline, replay_actions
from asrs.experiments.scenarios import (
    GENERATOR,
    SPLITS,
    resolve_scenario,
    scenario_partition,
)
from asrs.simulation.persistent import make_spec, run_trajectory


@pytest.mark.parametrize(
    "occupancy,demand,i,d",
    [
        ("O50", "uniform", 0, 0),
        ("Reference", "uniform", 1, 7),
        ("Reference", "hotspot", 7, 1),
        ("O86", "uniform", 19, 23),
    ],
)
@pytest.mark.parametrize("policy", POLICIES)
def test_randomized_100_task_parity(occupancy, demand, i, d, policy):
    r = resolve_scenario(
        inventory_seed=i, demand_seed=d, occupancy=occupancy, demand=demand
    )
    episode = run_baseline(r["scenario"], r["workload"], policy)
    canonical, trace = run_trajectory(
        make_spec(scenario=r["scenario"], workload=r["workload"], policy=policy),
        trace=True,
    )
    assert episode["summary"]["completed"] == 100
    assert episode["digests"] == canonical["digests"]
    assert episode["tasks"] == canonical["tasks"]
    assert episode["summary"] == canonical["summary"]
    assert episode["final_state"] == trace["records"][-1]["snapshot"]
    decisions = [x for x in trace["records"] if x["kind"] == "decision"]
    assert episode["actions"] == [
        {
            "time_ms": x["t"],
            "revision": x["observation_revision"],
            "destination": x["proposal"],
        }
        for x in decisions
    ]
    assert replay_actions(episode)["digests"] == canonical["digests"]


def test_factor_independence_hashes_capacity_and_depth():
    a = resolve_scenario(inventory_seed=3, demand_seed=9)
    assert a == resolve_scenario(inventory_seed=3, demand_seed=9)
    b = resolve_scenario(inventory_seed=4, demand_seed=9)
    c = resolve_scenario(inventory_seed=3, demand_seed=10)
    assert a["scenario"] != b["scenario"] and a["workload"] == b["workload"]
    assert a["scenario"] == c["scenario"] and a["workload"] != c["workload"]
    for r in (a, b, c):
        world = World(r["scenario"])
        assert len(world.bin_ids) == 27 and len(r["workload"]) == 100
        assert r["provenance"]["scenario_hash"] == digest(r["scenario"])
        assert r["provenance"]["workload_hash"] == digest(r["workload"])
        assert any(bins != sorted(bins) for bins in world.stacks.values())
    # Demand regime never modifies inventory. Occupancy never alters geometry/timing.
    hot = resolve_scenario(inventory_seed=3, demand_seed=9, demand="hotspot")
    assert hot["scenario"] == a["scenario"] and hot["workload"] != a["workload"]
    sparse = resolve_scenario(inventory_seed=3, demand_seed=9, occupancy="O50")
    for key in ("robot_start", "ws", "model", "timing"):
        assert sparse["scenario"][key] == a["scenario"][key]


def test_disjoint_reproducible_data_partitions():
    partitions = {split: scenario_partition(split, 5) for split in SPLITS}
    seed_sets = []
    for split, values in partitions.items():
        assert values == scenario_partition(split, 5)
        assert values[2:] == scenario_partition(split, 3, start=2)
        seed_sets.append(
            {
                (v["provenance"]["inventory_seed"], v["provenance"]["demand_seed"])
                for v in values
            }
        )
        assert all(v["provenance"]["partition"]["split"] == split for v in values)
    assert (
        not seed_sets[0] & seed_sets[1]
        and not seed_sets[0] & seed_sets[2]
        and not seed_sets[1] & seed_sets[2]
    )


def test_no_silent_filter_of_infeasible_or_invalid_inputs():
    full = resolve_scenario(inventory_seed=0, demand_seed=0, occupancy=36)
    world = World(full["scenario"])
    target = next(bins[0] for bins in world.stacks.values())
    episode = run_baseline(full["scenario"], [target])
    assert episode["summary"]["outcome"] == "infeasible"
    assert episode["actions"] == []
    for kwargs in (
        {"inventory_seed": True},
        {"demand_seed": -1},
        {"occupancy": 37},
        {"occupancy": "unknown"},
        {"demand": "unknown"},
        {"tasks": 0},
    ):
        args = {"inventory_seed": 0, "demand_seed": 0, **kwargs}
        with pytest.raises(Rejected):
            resolve_scenario(**args)
