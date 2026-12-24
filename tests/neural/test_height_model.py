import pytest

np = pytest.importorskip("numpy")

from asrs.experiments.height_model import (
    RULES,
    Decisions,
    HeightEpisode,
    HeightModel,
    follow,
    optimal_choice,
)
from asrs.experiments.relocation_anatomy import anatomy
from asrs.scenarios.randomized import resolve_scenario
from asrs.strategies.relocation import Emptiest, Nearest, Random
from asrs.training.environment import RelocationEnvironment


def as_decisions(decision):
    heights, source, target_slot, remaining = decision
    return Decisions(
        np.array([heights]),
        np.array([source]),
        np.array([target_slot]),
        np.array([remaining]),
    )


@pytest.mark.parametrize("occupancy", ["O50", "Reference", "O86"])
@pytest.mark.parametrize("strategy", [Nearest(), Emptiest(), Random(3)])
def test_reduced_episode_reproduces_every_simulator_decision_and_time(
    occupancy, strategy
):
    case = resolve_scenario(
        inventory_seed=11, demand_seed=11, occupancy=occupancy, tasks=40
    )
    reduced = HeightEpisode(case["scenario"], case["workload"])
    simulator = RelocationEnvironment(strategy.id)
    transition = simulator.reset(case["scenario"], case["workload"])
    assert reduced.seconds * 1000 == transition.elapsed_ms
    decisions = 0
    while transition.context is not None:
        context = transition.context
        heights, source, target_slot, remaining = reduced.decision
        stacks = context.state["stacks"]
        assert heights == tuple(len(stacks[f"S{i}"]) for i in range(9))
        assert f"S{source}" == context.source
        assert target_slot == stacks[context.source].index(context.target)
        assert remaining == context.task_count - context.task_index
        rule = RULES[strategy.id.split("_")[0]](as_decisions(reduced.decision))
        action = strategy(context)
        if rule.ndim == 1:
            assert f"S{rule[0]}" == action
        else:
            assert tuple(rule[0] > 0) == context.legal_mask
        transition = simulator.step(action)
        assert reduced.step(int(action[1:])) * 1000 == transition.elapsed_ms
        decisions += 1
    assert decisions > 10 and reduced.done
    assert reduced.seconds * 1000 == simulator.result["summary"]["completion_ms"]


def test_reduced_episode_rejects_illegal_actions_without_advancing():
    case = resolve_scenario(inventory_seed=1, demand_seed=1, tasks=20)
    episode = HeightEpisode(case["scenario"], case["workload"])
    before = episode.decision
    with pytest.raises(ValueError, match="illegal_action"):
        episode.step(episode.source)
    assert episode.decision == before


@pytest.fixture(scope="module")
def small_model():
    return HeightModel(bins=6)


def test_exact_evaluation_matches_sampled_episodes(small_model):
    """The expectation must describe the same scenario generator the studies sample."""
    tasks = 12
    exact = small_model.expected_seconds(follow(RULES["nearest"]), tasks=tasks)
    sampled = []
    for seed in range(3000):
        case = resolve_scenario(
            inventory_seed=seed, demand_seed=seed, occupancy=6, tasks=tasks
        )
        episode = HeightEpisode(case["scenario"], case["workload"])
        while not episode.done:
            episode.step(int(RULES["nearest"](as_decisions(episode.decision))[0]))
        sampled.append(episode.seconds)
    standard_error = np.std(sampled) / np.sqrt(len(sampled))
    assert abs(np.mean(sampled) - exact) < 4 * standard_error


def test_optimal_value_is_a_lower_bound_for_every_rule(small_model):
    assert small_model.initial_probability.sum() == pytest.approx(1)
    optimum = small_model.expected_seconds(optimal_choice, tasks=20)
    costs = {
        name: small_model.expected_seconds(follow(rule), tasks=20)
        for name, rule in RULES.items()
    }
    assert all(optimum <= cost + 1e-9 for cost in costs.values())
    assert costs["random"] > costs["nearest"]


def test_relocation_anatomy_agrees_with_the_exact_costs():
    """Regret per decision must add up to the exact gap between a rule and the optimum."""
    report = anatomy(episodes=30, sampled_decisions=1500)
    model = HeightModel()
    gap = model.expected_seconds(follow(RULES["nearest"])) - model.expected_seconds(
        optimal_choice
    )
    per_day = report["rules"]["nearest"]["mean_regret"] * report["decisions_per_episode"]
    assert per_day == pytest.approx(gap, abs=3)
    # Immediate seconds are exactly two per step and minus two per bin.
    assert report["effects"]["now"] == {
        "per_distance_step": pytest.approx(2),
        "per_bin_in_destination": pytest.approx(-2),
    }
