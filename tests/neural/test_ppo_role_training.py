import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.ppo_model import IndependentActorCritic
from asrs.experiments.ppo_observation import RoleInventoryEncoder
from asrs.experiments.ppo_training import (
    load_or_run_ppo,
    load_ppo_checkpoint,
    run_ppo_study,
)
from asrs.simulation.domain import fixture
from asrs.training.environment import RelocationEnvironment, replay_actions


def test_role_encoding_is_invariant_to_arbitrary_id_renaming_and_ordinary_swaps():
    context = RelocationEnvironment("role-check").reset(fixture(), ["B00"]).context
    encoder = RoleInventoryEncoder()
    original = encoder(context)
    mapping = {f"B{i:02}": f"arbitrary-{26 - i}" for i in range(27)}
    state = deepcopy(context.state)
    state["stacks"] = {
        s: [mapping[b] for b in bins] for s, bins in state["stacks"].items()
    }
    renamed = replace(
        context,
        state=state,
        target=mapping[context.target],
        blocker=mapping[context.blocker],
    )
    encoded = encoder(renamed)
    assert sum(t.numel() for t in original.features.values()) == 256
    assert original.features["occupancy"].sum() == 27
    assert original.features["current_roles"].sum() == 2
    assert original.features["future_roles"].count_nonzero() == 0
    assert original.features["future_valid"].count_nonzero() == 0
    assert torch.equal(original.legal_mask, encoded.legal_mask)
    assert all(
        torch.equal(t, encoded.features[n]) for n, t in original.features.items()
    )
    # Only ordinary identities swap: role locations and the physical structure stay fixed.
    ordinary = [
        b
        for bins in context.state["stacks"].values()
        for b in bins
        if b not in (context.target, context.blocker)
    ]
    swap = dict(zip(ordinary, ordinary[::-1]))
    state = deepcopy(context.state)
    state["stacks"] = {
        s: [swap.get(b, b) for b in bins] for s, bins in state["stacks"].items()
    }
    swapped = encoder(replace(context, state=state))
    assert all(
        torch.equal(t, swapped.features[n]) for n, t in original.features.items()
    )
    model = IndependentActorCritic(encoder.contract)
    assert all(
        torch.equal(a, b)
        for a, b in zip(model(original.features), model(encoded.features))
    )
    # Target depth is retained; exchanging target with an ordinary source slot changes it.
    changed = deepcopy(context.state)
    bins = changed["stacks"][context.source]
    target_slot = bins.index(context.target)
    other_slot = next(
        i for i, b in enumerate(bins) if b not in (context.target, context.blocker)
    )
    bins[target_slot], bins[other_slot] = bins[other_slot], bins[target_slot]
    assert not torch.equal(
        original.features["current_roles"],
        encoder(replace(context, state=changed)).features["current_roles"],
    )


def small_config():
    config = json.loads(Path("experiments/neural/ppo_inspection.json").read_text())
    config.update(tasks=4, episodes_per_rollout=2)
    config["optimizer"].update(update_epochs=2, minibatch_size=8)
    return config


def test_real_complete_rollout_updates_both_networks_and_preserves_targets(tmp_path):
    config = small_config()
    directory, report = run_ppo_study(config, tmp_path)
    assert report["completed_episodes"] == 2 and report["completed_tasks"] == 8
    rollout = json.loads((directory / "iterations/0001/rollout.json").read_text())
    update = json.loads((directory / "iterations/0001/update.json").read_text())
    assert update["fixed_targets_verified"]
    assert update["before"]["terms"]["probability_ratio"] == pytest.approx(
        [1] * report["decisions"], abs=1e-5
    )
    assert sum(rollout["fixed"]["normalized_advantages"]) / report[
        "decisions"
    ] == pytest.approx(0, abs=1e-6)
    offset = 0
    for episode, length in zip(rollout["episodes"], rollout["episode_lengths"]):
        native = json.loads((directory / episode["artifact"]).read_text())
        assert replay_actions(native)["digests"] == native["digests"]
        accounting = episode["accounting"]
        assert accounting["initial_prefix_seconds"] - sum(
            accounting["action_rewards_seconds"]
        ) == pytest.approx(accounting["completion_seconds"])
        if length:
            last = offset + length - 1
            record = rollout["records"][last]
            assert rollout["fixed"]["td_errors_seconds"][last] == pytest.approx(
                record["reward_seconds"] - record["old_value_seconds"], abs=1e-3
            )
        offset += length
    for i, record in enumerate(rollout["records"]):
        assert rollout["fixed"]["value_targets_seconds"][i] == pytest.approx(
            record["old_value_seconds"] + rollout["fixed"]["advantages_seconds"][i],
            abs=1e-3,
        )
        legal = record["context"]["legal_mask"]
        assert legal[record["action_index"]]
        assert all(
            p == 0 for p, valid in zip(record["old_probabilities"], legal) if not valid
        )
    for step in update["optimization_steps"]:
        for network in ("actor", "critic"):
            assert 0 < step[f"{network}_gradient_norm_before_clip"]
            assert step[f"{network}_gradient_norm_after_clip"] <= 0.50001
    initial, encoder = load_ppo_checkpoint(directory / "initial.pt")
    final, _ = load_ppo_checkpoint(directory / report["final_checkpoint"])
    for network in ("actor", "critic"):
        assert any(
            not torch.equal(a, b)
            for a, b in zip(
                getattr(initial, network).parameters(),
                getattr(final, network).parameters(),
            )
        )
    from asrs.training.records import context_from_record

    context = context_from_record(rollout["records"][0]["context"])
    logits, value = final(encoder(context).features)
    probabilities = logits.masked_fill(
        ~encoder(context).legal_mask, -torch.inf
    ).softmax(-1)
    assert probabilities.tolist() == pytest.approx(
        update["after"]["probabilities"][0], abs=1e-6
    )
    assert value.item() * 1000 == pytest.approx(
        update["after"]["values_seconds"][0], abs=1e-3
    )
    cached, _ = load_or_run_ppo(config, tmp_path)
    assert cached == directory


def test_incomplete_episode_saves_diagnostics_and_stops_without_retry(tmp_path):
    config = small_config()
    config["stops"]["horizon_ms"] = 1
    with pytest.raises(RuntimeError):
        run_ppo_study(config, tmp_path)
    (directory,) = tmp_path.iterdir()
    failure = json.loads((directory / "failure.json").read_text())
    assert failure["phase"] == "collection"
    assert failure["episode_index"] == 0
    assert failure["completed_iterations"] == 0
    assert failure["episode_diagnostic"]["episode"]["summary"]["outcome"] != "completed"
    assert (directory / "failure-model.pt").is_file()
    assert not (directory / "report.json").exists()
    assert not list(directory.glob("iterations/*/after.pt"))
