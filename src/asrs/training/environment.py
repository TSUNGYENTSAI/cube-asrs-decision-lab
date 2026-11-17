"""Model-agnostic destination decisions over the authoritative persistent-task process.

Contexts contain current observables only. Time is raw milliseconds, with no RL
reward/termination mapping. Saved environment episodes are not native persistent-task results.
"""

from copy import deepcopy
from dataclasses import dataclass

from asrs.simulation.domain import Rejected, digest
from asrs.simulation.persistent import _start_trajectory, make_spec, runtime_info
from asrs.strategies.contracts import DecisionContext, RelocationStrategy
from asrs.strategies.relocation import PERSISTENT_POLICIES, POLICIES, create_strategy

SCHEMA = "asrs-destination-episode-v1"


@dataclass(frozen=True)
class Transition:
    context: DecisionContext | None
    elapsed_ms: int
    outcome: str
    reason: str | None = None


class RelocationEnvironment:
    def __init__(
        self, policy_id, *, policy_seed=0, horizon_ms=10_000_000, wall_seconds=60
    ):
        if not isinstance(policy_id, str) or not policy_id:
            raise ValueError("policy_id is required")
        self.policy_id = policy_id
        self.policy_seed = policy_seed
        self._horizon, self._wall = horizon_ms, wall_seconds
        self._ready = False
        self._observed_stop = None

    def reset(self, resolved_scenario, workload):
        # The shared lifecycle spec supports the built-in runners; custom policies
        # supply actions through the decision callback and carry their own ID.
        policy = (
            self.policy_id if self.policy_id in PERSISTENT_POLICIES else POLICIES[0]
        )
        self._spec = make_spec(
            scenario=resolved_scenario,
            workload=workload,
            policy=policy,
            horizon=self._horizon,
            wall_budget=self._wall,
            policy_seed=self.policy_seed,
        )
        self._context = None
        self._actions = []
        self._intervals = []
        self._prefix = 0
        self._tail = 0
        self._result = None
        self._env, self._world, self._executor, self._advance, self._finish = (
            _start_trajectory(
                self._spec,
                decision=self._pause,
                observed_stop=self._observed_stop,
                decision_policy=self.policy_id
                if self.policy_id not in PERSISTENT_POLICIES
                else None,
            )
        )
        self._ready = True
        self._advance()
        elapsed = int(self._env.now())
        if self._context is not None:
            self._prefix = elapsed
            return Transition(self._context, elapsed, "decision")
        self._tail = elapsed
        return self._complete(elapsed)

    def _pause(self, executor, context):
        self._context = context
        yield executor.passivate()
        return self._destination, self._context_revision

    def step(self, destination_stack_id):
        if not self._ready or self._context is None or self._result is not None:
            raise RuntimeError("no_pending_decision")
        context = self._context
        # Validate before scheduling, event recording, clock advance or mutation.
        if (
            not isinstance(destination_stack_id, str)
            or destination_stack_id not in context.legal_candidates
        ):
            return Transition(context, 0, "illegal_action", "noncandidate")
        self._world.validate_proposal(
            context.source, destination_stack_id, context.revision
        )
        self._actions.append(
            {
                "time_ms": context.time_ms,
                "revision": context.revision,
                "destination": destination_stack_id,
            }
        )
        self._destination, self._context_revision = (
            destination_stack_id,
            context.revision,
        )
        self._context = None
        self._executor.activate()
        self._advance()
        elapsed = int(self._env.now()) - context.time_ms
        if self._context is not None:
            self._intervals.append(elapsed)
            return Transition(self._context, elapsed, "decision")
        self._tail = elapsed
        return self._complete(elapsed)

    def _complete(self, elapsed):
        result = self._finish()
        summary = result["summary"]
        ledger = {
            "prefix_ms": self._prefix,
            "decision_interval_ms": self._intervals,
            "terminal_tail_ms": self._tail,
        }
        assert self._prefix + sum(self._intervals) + self._tail == summary["stop_t"]
        self._result = {
            "schema": SCHEMA,
            "policy_id": self.policy_id,
            "policy_seed": self.policy_seed,
            "runtime": runtime_info(),
            "inputs": {
                "scenario": deepcopy(self._spec["scenario"]),
                "workload": list(self._spec["workload"]),
                "scenario_hash": self._spec["initial_hash"],
                "workload_hash": self._spec["workload_hash"],
                "stops": deepcopy(self._spec["stops"]),
            },
            "actions": self._actions,
            "ledger": ledger,
            "tasks": result["tasks"],
            "summary": summary,
            "digests": result["digests"],
            "final_state": self._world.snapshot(),
            "observed_stop": result["observed_stop"],
        }
        self._result["episode_digest"] = digest(self._result)
        outcome = {
            "infeasible": "no_legal_move",
            "censored": "simulated_horizon",
            "timed_out": "wall_time_interruption",
        }.get(summary["outcome"], summary["outcome"])
        return Transition(None, elapsed, outcome, summary["reason"])

    @property
    def result(self):
        if self._result is None:
            raise RuntimeError("episode_not_finished")
        return deepcopy(self._result)


def run_baseline(scenario, workload, policy=POLICIES[0], *, policy_seed=0):
    adapter = create_strategy(policy, seed=policy_seed)
    return run_strategy(scenario, workload, adapter)


def run_strategy(
    scenario,
    workload,
    strategy: RelocationStrategy,
    *,
    horizon_ms=10_000_000,
    wall_seconds=60,
):
    """Evaluate any RelocationStrategy, including a future frozen NN adapter."""
    env = RelocationEnvironment(
        strategy.id,
        policy_seed=getattr(strategy, "seed", 0),
        horizon_ms=horizon_ms,
        wall_seconds=wall_seconds,
    )
    transition = env.reset(scenario, workload)
    while transition.context is not None:
        transition = env.step(strategy(transition.context))
        if transition.outcome == "illegal_action":
            raise Rejected(transition.reason)
    return env.result


def replay_actions(episode):
    """Consume recorded destinations, never call or reconstruct a policy/model."""
    if episode.get("schema") != SCHEMA or digest(
        {k: v for k, v in episode.items() if k != "episode_digest"}
    ) != episode.get("episode_digest"):
        raise Rejected("episode_hash_or_schema")
    inputs = episode["inputs"]
    if (
        digest(inputs["scenario"]) != inputs["scenario_hash"]
        or digest(inputs["workload"]) != inputs["workload_hash"]
    ):
        raise Rejected("episode_input_hash")
    env = RelocationEnvironment(
        episode["policy_id"],
        policy_seed=episode["policy_seed"],
        horizon_ms=inputs["stops"]["horizon_ms"],
        wall_seconds=inputs["stops"]["wall_seconds"],
    )
    if episode["summary"]["outcome"] == "timed_out":
        env._observed_stop = episode["observed_stop"]
    transition = env.reset(inputs["scenario"], inputs["workload"])
    for action in episode["actions"]:
        c = transition.context
        if (
            c is None
            or c.time_ms != action["time_ms"]
            or c.revision != action["revision"]
        ):
            raise Rejected("recorded_action_context_mismatch")
        transition = env.step(action["destination"])
        if transition.outcome == "illegal_action":
            raise Rejected("recorded_" + transition.outcome)
    if transition.context is not None:
        raise Rejected("recorded_actions_exhausted")
    result = env.result
    if any(
        result[k] != episode[k]
        for k in ("digests", "tasks", "summary", "final_state", "ledger", "actions")
    ):
        raise Rejected("recorded_action_result_mismatch")
    return result
