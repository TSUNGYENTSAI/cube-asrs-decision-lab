from dataclasses import FrozenInstanceError
import pytest
from asrs.domain import World, fixture, ordered_candidates
from asrs.policies import observe
from asrs.runner import run_trial


def test_observation_is_deeply_immutable_and_detached():
    w = World(fixture())
    candidates = ordered_candidates(w.candidates('S0')[0], 'nearest_stack_v1')
    observation = observe(w.revision, candidates)
    with pytest.raises(FrozenInstanceError):
        observation.revision = 9
    with pytest.raises(TypeError):
        observation.candidates[0]['free'] = 999
    with pytest.raises(TypeError):
        observation.candidates[0]['key'][0] = 999
    candidates[0]['free'] = 999
    assert observation.candidates[0]['free'] != 999
    assert not hasattr(observation, 'world') and not hasattr(observation, 'workload')


def test_injected_policy_receives_observation_not_world():
    seen = []
    def proposal(observation, candidates):
        seen.append(observation)
        return candidates[0]['stack'], observation.revision
    assert run_trial(proposal=proposal)['summary']['outcome'] == 'completed'
    assert seen and all(not hasattr(o, 'stacks') for o in seen)
