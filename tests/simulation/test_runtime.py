from dataclasses import FrozenInstanceError
import pytest
from asrs.simulation.independent import run_trial
from asrs.strategies.relocation import Nearest


def test_context_is_detached_and_candidates_are_read_only():
    seen = []

    def proposal(context):
        seen.append(context)
        with pytest.raises(FrozenInstanceError):
            context.candidates[0].free = 999
        assert not hasattr(context, "world") and not hasattr(context, "workload")
        # Mutating the supplied snapshot cannot change the simulator's World.
        context.state["stacks"]["S0"].clear()
        return Nearest()(context), context.revision

    result = run_trial(proposal=proposal)
    assert result["summary"]["completion_ms"] == 55000
    assert len(seen) == 3
