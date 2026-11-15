from dataclasses import FrozenInstanceError

import pytest

from asrs.simulation.domain import Rejected, fixture
from asrs.strategies.return_placement import ReturnContext, ReturnToTaskSource
from asrs.training.environment import run_strategy, replay_actions


class FrozenAdapter:
    """Stand-in for a frozen model: no training or simulator dependency."""

    id = "frozen-test-v1"

    def __call__(self, context):
        assert not hasattr(context, "workload") and not hasattr(context, "world")
        assert context.legal_candidates == tuple(
            name
            for name, allowed in zip(context.action_ids, context.legal_mask)
            if allowed
        )
        with pytest.raises(FrozenInstanceError):
            context.target = "B99"
        return context.legal_candidates[-1]


def test_custom_strategy_uses_same_context_and_replays_without_inference(monkeypatch):
    episode = run_strategy(fixture(), ["B00", "B03"], FrozenAdapter())
    assert episode["summary"]["outcome"] == "completed"
    assert episode["policy_id"] == FrozenAdapter.id
    assert episode["actions"]

    def forbidden(*args):
        raise AssertionError("replay must consume recorded actions")

    monkeypatch.setattr(FrozenAdapter, "__call__", forbidden)
    assert replay_actions(episode)["digests"] == episode["digests"]


def test_illegal_strategy_output_stops_evaluation_without_retry_loop():
    class InvalidAdapter(FrozenAdapter):
        def __call__(self, context):
            return context.source

    with pytest.raises(Rejected, match="noncandidate"):
        run_strategy(fixture(), ["B00"], InvalidAdapter())


def test_return_placement_uses_task_start_source():
    strategy = ReturnToTaskSource()
    assert strategy(ReturnContext("B00", "S7")) == "S7"
