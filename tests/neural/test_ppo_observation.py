import json
from copy import deepcopy
from dataclasses import replace

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.ppo_observation import BIN_CATEGORIES, CurrentInventoryEncoder
from asrs.inference.observation import encode_contexts
from asrs.simulation.domain import fixture
from asrs.strategies.relocation import Nearest
from asrs.training.environment import RelocationEnvironment, replay_actions
from asrs.training.records import context_from_record, context_to_record


def sample_episode():
    env = RelocationEnvironment("ppo-observation-check")
    transition = env.reset(fixture(), ["B00", "B03", "B06"])
    contexts = []
    while transition.context is not None:
        contexts.append(transition.context)
        transition = env.step(Nearest()(transition.context))
    return contexts, env.result


def test_inventory_and_roles_are_losslessly_readable_and_mask_is_separate():
    contexts, episode = sample_episode()
    encoder = CurrentInventoryEncoder()
    for context in contexts:
        encoded = encoder(context)
        features = encoded.features
        for name, spec in encoder.contract["inputs"].items():
            assert list(features[name].shape) == spec["shape"]
            assert features[name].dtype == torch.float32
        inventory = features["inventory"]
        assert torch.equal(inventory.sum(-1), torch.ones((9, 4)))
        decoded = [
            [BIN_CATEGORIES[index] for index in row]
            for row in inventory.argmax(-1).tolist()
        ]
        for index, stack in enumerate(context.action_ids):
            bins = context.state["stacks"][stack]
            assert decoded[index] == bins + ["EMPTY"] * (4 - len(bins))
            assert features["stacks"][index].tolist() == [
                context.stack_distances[stack] / 4,
                len(bins) / 4,
                (4 - len(bins)) / 4,
            ]
            for slot, bin_id in enumerate(bins):
                assert features["current_roles"][index, slot].tolist() == [
                    float(bin_id == context.target),
                    float(bin_id == context.blocker),
                ]
        assert features["current_roles"].sum().item() == 2
        assert features["source"].argmax().item() == context.action_ids.index(
            context.source
        )
        assert features["remaining_tasks"].item() == pytest.approx(
            (3 - context.task_index) / 3
        )
        assert encoded.legal_mask.tolist() == list(context.legal_mask)
        assert "legal_mask" not in features
        assert features["future_requests"].count_nonzero().item() == 0
        assert features["future_valid"].count_nonzero().item() == 0
    assert replay_actions(episode)["digests"] == episode["digests"]


def test_unknown_progress_is_preserved_and_rejected_by_ppo_encoder():
    contexts, _ = sample_episode()
    context = replace(contexts[0], task_index=None, task_count=None)
    record = json.loads(json.dumps(context_to_record(context)))
    assert "task_index" not in record and "task_count" not in record
    loaded = context_from_record(record)
    assert loaded.task_index is loaded.task_count is None
    assert json.loads(json.dumps(context_to_record(loaded))) == record
    with pytest.raises(ValueError, match="requires_task_progress"):
        CurrentInventoryEncoder()(loaded)


def test_progress_roundtrip_batching_and_no_future_access():
    contexts, _ = sample_episode()
    # Task 1 needs no relocation: task progress must not count decisions.
    assert {context.task_index for context in contexts} == {0, 2}
    assert all(context.task_count == 3 for context in contexts)
    for context in contexts:
        loaded = context_from_record(json.loads(json.dumps(context_to_record(context))))
        assert loaded.task_index == context.task_index and loaded.task_count == 3
        assert not hasattr(loaded, "workload")
    encoder = CurrentInventoryEncoder()
    features, masks = encode_contexts(encoder, contexts)
    assert features["inventory"].shape == (len(contexts), 9, 4, 28)
    assert masks.shape == (len(contexts), 9)
    assert sum(value[0].numel() for value in features.values()) == 1204


@pytest.mark.parametrize(
    "index,count", [(None, 3), (0, None), (True, 3), (-1, 3), (3, 3)]
)
def test_bad_progress_records_are_rejected(index, count):
    contexts, _ = sample_episode()
    record = context_to_record(contexts[0])
    record.update(task_index=index, task_count=count)
    with pytest.raises(ValueError, match="task_progress"):
        context_from_record(record)


def test_encoder_does_not_mutate_context_and_rejects_changed_inventory():
    contexts, _ = sample_episode()
    context = contexts[0]
    before = deepcopy(context)
    CurrentInventoryEncoder()(context)
    assert context == before
    context.state["stacks"][context.source][0] = "B99"
    with pytest.raises(ValueError, match="requires_27_bins"):
        CurrentInventoryEncoder()(context)
