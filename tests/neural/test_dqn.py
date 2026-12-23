import json
from copy import deepcopy
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
import numpy as np

from asrs.experiments.dqn_evaluation import network_policy
from asrs.experiments.dqn_model import (
    GreedyQStrategy,
    build_network,
    encode_decisions,
    flatten_observation,
    greedy_policy,
    legal_mask,
    load_checkpoint,
    rows_to_decisions,
)
from asrs.experiments.dqn_training import (
    SimulatorEpisode,
    completion_times,
    train_run,
    transition_terms,
    validate_dqn_config,
)
from asrs.experiments.height_model import HeightModel, OptimalPolicy, follow
from asrs.experiments.information_headroom import LookaheadPlanner
from asrs.experiments.ppo_observation import RoleInventoryEncoder
from asrs.scenarios.randomized import resolve_scenario, scenario_partition
from asrs.strategies.relocation import Random
from asrs.training.dqn import (
    ReplayBuffer,
    bellman_targets,
    exploration_rate,
    synchronize_target,
    update_dqn,
)
from asrs.training.environment import RelocationEnvironment, run_strategy

CONFIG = Path(__file__).resolve().parents[2] / "experiments/neural/dqn_objectives.json"


@pytest.fixture
def config():
    value = json.loads(CONFIG.read_text())
    value.update(episodes=6, tasks=20)
    value["optimizer"].update(warmup_decisions=40, batch_size=32)
    value["exploration"]["parallel_episodes"] = 3
    value["exploration"]["expected_decisions"] = 24
    value["validation"].update(episodes=3, evaluations=2)
    return value


def test_batch_encoding_equals_the_shared_role_encoder():
    case = resolve_scenario(inventory_seed=5, demand_seed=5, tasks=30)
    environment = RelocationEnvironment("encoding-check")
    transition = environment.reset(case["scenario"], case["workload"])
    strategy, encoder = Random(1), RoleInventoryEncoder()
    checked = 0
    while transition.context is not None:
        context = transition.context
        stacks = context.state["stacks"]
        row = [
            *(len(stacks[stack]) for stack in context.action_ids),
            context.action_ids.index(context.source),
            stacks[context.source].index(context.target),
            context.task_count - context.task_index,
        ]
        decisions = rows_to_decisions([row])
        expected = encoder(context)
        assert torch.equal(
            encode_decisions(decisions, task_count=30)[0], flatten_observation(expected)
        )
        assert torch.equal(legal_mask(decisions)[0], expected.legal_mask)
        transition = environment.step(strategy(context))
        checked += 1
    assert checked > 10


class Fixed(torch.nn.Module):
    def __init__(self, values):
        super().__init__()
        self.values = torch.tensor(values, dtype=torch.float32)

    def forward(self, features):
        return self.values.expand(len(features), 9)


def test_double_dqn_target_masks_selects_online_and_stops_at_the_episode_end():
    # Online prefers action 0, which is illegal, then action 2. The delayed network
    # prefers action 1; its value must not be used.
    online = Fixed([9.0, 1.0, 5.0, 0, 0, 0, 0, 0, 0])
    target = Fixed([9.0, 8.0, 3.0, 0, 0, 0, 0, 0, 0])
    legal = torch.ones(2, 9, dtype=torch.bool)
    legal[:, 0] = False
    targets = bellman_targets(
        online,
        target,
        torch.tensor([-20.0, -20.0]),
        torch.tensor([0.5, 0.0]),
        torch.zeros(2, 4),
        legal,
        scale=10.0,
    )
    assert targets.tolist() == [-2.0 + 0.5 * 3.0, -2.0]


def test_update_changes_only_online_and_target_moves_slowly():
    torch.manual_seed(0)
    online, delayed = torch.nn.Linear(4, 9), torch.nn.Linear(4, 9)
    delayed.load_state_dict(online.state_dict())
    before = delayed.weight.clone()
    optimizer = torch.optim.Adam(online.parameters(), lr=0.01)
    loss = update_dqn(
        online,
        optimizer,
        torch.ones(3, 4),
        torch.tensor([0, 0, 1]),
        torch.ones(3),
        max_gradient_norm=1.0,
    )
    assert loss > 0 and torch.equal(delayed.weight, before)
    synchronize_target(online, delayed, rate=0.1)
    assert torch.allclose(delayed.weight, before + 0.1 * (online.weight - before))


def test_replay_overwrites_the_oldest_and_marks_real_endings():
    replay = ReplayBuffer(2, state_width=1)
    replay.add([1], 0, -1.0, 0.9, [2])
    replay.add([2], 1, -2.0, 0.9, None)
    replay.add([3], 2, -3.0, 0.5, [4])
    assert len(replay) == 2
    assert replay.states[:, 0].tolist() == [3, 2]
    assert replay.discounts.tolist() == [0.5, 0.0]


def test_exploration_follows_the_fixed_schedule():
    schedule = dict(start=1.0, end=0.1, decay_decisions=100)
    assert exploration_rate(0, **schedule) == 1.0
    assert exploration_rate(50, **schedule) == pytest.approx(0.55)
    assert exploration_rate(1000, **schedule) == pytest.approx(0.1)


@pytest.mark.parametrize("discount", [1.0, 0.95])
def test_task_baseline_shifts_every_return_by_the_same_amount(discount):
    """Different ways to split 10 tasks into intervals must earn an equal bonus."""

    def discounted_return(tasks_finished, baseline):
        objective = {
            "discount": discount,
            "discount_per": "task",
            "task_baseline_seconds": baseline,
        }
        total, weight = 0.0, 1.0
        for finished in tasks_finished:
            reward, factor = transition_terms(objective, 30.0, finished)
            total += weight * reward
            weight *= factor
        return total

    bonuses = [
        discounted_return(split, 46) - discounted_return(split, 0)
        for split in ([10], [0, 0, 1, 9], [5, 0, 5], [1] * 10)
    ]
    assert bonuses == pytest.approx([bonuses[0]] * 4)


def test_decision_discount_ignores_task_progress():
    objective = {"discount": 0.9, "discount_per": "decision", "task_baseline_seconds": 0}
    assert transition_terms(objective, 30.0, 0) == (-30.0, 0.9)
    assert transition_terms(objective, 30.0, 4) == (-30.0, 0.9)


def test_config_rejects_unknown_fields_and_other_demand(config):
    with pytest.raises(ValueError, match="dqn_config_fields"):
        validate_dqn_config({**config, "extra": 1})
    with pytest.raises(ValueError, match="homogeneous"):
        validate_dqn_config({**config, "demand": "hotspot"})
    per_decision = {**config["objectives"][0], "discount_per": "decision"}
    with pytest.raises(ValueError, match="requires_task_discount"):
        validate_dqn_config({**config, "objectives": [per_decision]})


def test_both_episode_sources_train_identical_networks(config, tmp_path):
    networks, reports = [], []
    for source in ("reduced", "simulator"):
        settings = {**deepcopy(config), "episode_source": source}
        directory = tmp_path / source
        reports.append(train_run(settings, config["objectives"][2], 42, directory))
        networks.append(
            load_checkpoint(directory / reports[-1]["final_checkpoint"])[0]
        )
    assert reports[0]["updates"] > 0
    for key in ("decisions", "updates", "training_completion_seconds"):
        assert reports[0][key] == reports[1][key]
    assert all(
        torch.equal(a, b)
        for a, b in zip(networks[0].parameters(), networks[1].parameters())
    )
    # The frozen checkpoint must act identically through the simulator's own encoder.
    cases = scenario_partition("validation", 2, start=1000, tasks=20)
    reduced = completion_times(greedy_policy(networks[0], task_count=20), cases)
    simulated = [
        run_strategy(
            case["scenario"], case["workload"], GreedyQStrategy(networks[0], "dqn")
        )["summary"]["completion_ms"]
        / 1000
        for case in cases
    ]
    assert reduced == simulated
    assert completion_times(
        greedy_policy(networks[0], task_count=20), cases, SimulatorEpisode
    ) == simulated


def test_stage_cached_policy_equals_the_plain_network():
    torch.manual_seed(3)
    network, model = build_network(), HeightModel()
    values = [
        list(model.task_values(follow(policy), tasks=2))[-1]
        for policy in (network_policy(network), greedy_policy(network))
    ]
    assert np.array_equal(*values)


def test_lookahead_without_information_is_the_exact_optimum():
    """K=0 must reproduce optimal actions; planned actions must replay in the simulator."""
    tasks = 12
    planner = LookaheadPlanner(tasks=tasks)
    optimal = OptimalPolicy(HeightModel(), tasks=tasks)
    for case in scenario_partition("validation", 3, start=0, tasks=tasks):
        inputs = case["scenario"], case["workload"]
        seconds, actions = planner.completion_seconds(*inputs, known_requests=3)
        environment = RelocationEnvironment("planned")
        environment.reset(*inputs)
        for action in actions:
            environment.step(f"S{action}")
        assert environment.result["summary"]["completion_ms"] == seconds * 1000
    cases = scenario_partition("validation", 200, start=0, tasks=tasks)
    planned = [
        planner.completion_seconds(
            case["scenario"], case["workload"], known_requests=0
        )[0]
        for case in cases
    ]
    # Exact ties may resolve differently, so compare paired means rather than actions.
    difference = np.array(planned) - np.array(completion_times(optimal, cases))
    assert abs(difference.mean()) < 4 * difference.std() / np.sqrt(len(cases)) + 1e-9
