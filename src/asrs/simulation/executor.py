"""One physical phase/transfer executor shared by independent retrieval and persistent tasks."""

import time

import salabim as sim

from asrs.simulation.domain import Rejected, path
from asrs.strategies.contracts import Candidate, DecisionContext
from asrs.strategies.relocation import RANDOM_POLICY, create_strategy


def phase_group(interval):
    if interval["phase"] == "MoveXY":
        return "loaded_xy" if interval["loaded"] else "empty_xy"
    if interval["phase"] in ("Grip", "Release"):
        return "grip_release"
    return "loaded_vertical" if interval["loaded"] else "empty_vertical"


class StopRun(Exception):
    def __init__(self, outcome, reason):
        self.outcome, self.reason = outcome, reason


class Executor(sim.Component):
    def setup(
        self,
        *,
        world,
        record,
        sequence,
        started,
        horizon,
        wall_budget,
        intervals=None,
        phase_done=None,
        stop_at_ws=False,
        action=None,
        check_wall_after=True,
        decision=None,
        decision_policy=None,
        policy_seed=0,
    ):
        self.world, self.config, self.record, self.sequence = (
            world,
            world.config,
            record,
            sequence,
        )
        self.started, self.horizon, self.wall_budget = started, horizon, wall_budget
        self.intervals, self.phase_done, self.stop_at_ws = (
            intervals,
            phase_done,
            stop_at_ws,
        )
        self.phase_count = 0
        self.operation_count = 0
        self.source = None
        self.last_interval = None
        self.action = action
        self.check_wall_after = check_wall_after
        self.decision = decision
        self.decision_policy = decision_policy
        self.policy_seed = policy_seed
        self.strategy = None
        self.task_index = None
        self.task_count = None

    def now(self):
        return int(self.env.now())

    def process(self):
        yield from self.action(self)

    def phase(self, phase, purpose, bin_id, op, dest, to_xy=None, to_z=None):
        world, config, now, record = self.world, self.config, self.now, self.record
        started, wall_budget, horizon = self.started, self.wall_budget, self.horizon
        intervals = self.intervals
        if time.monotonic() - started >= wall_budget:
            raise StopRun("timed_out", "wall_budget")
        if now() >= horizon:
            raise StopRun("censored", "horizon")
        begin = {"xy": list(world.robot["xy"]), "grip_z": world.robot["grip_z"]}
        end = {
            "xy": list(to_xy if to_xy is not None else begin["xy"]),
            "grip_z": to_z if to_z is not None else begin["grip_z"],
        }
        loaded = world.robot["cargo"] is not None
        timing = config["timing"]
        if phase == "MoveXY":
            duration = timing["loaded_xy" if loaded else "empty_xy"]
        elif phase in ("Grip", "Release"):
            duration = timing[phase.lower()]
        else:
            duration = (
                abs(end["grip_z"] - begin["grip_z"])
                * timing["loaded_vertical" if loaded else "empty_vertical"]
            )
        if duration <= 0:
            raise Rejected("nonpositive_phase")
        interval = {
            "id": f"p{self.phase_count}",
            "operation": op,
            "phase": phase,
            "purpose": purpose,
            "bin": bin_id,
            "source": self.source,
            "destination": dest,
            "loaded": loaded,
            "attached_bin": world.robot["cargo"],
            "start": now(),
            "due": now() + duration,
            "from": begin,
            "to": end,
            "actual_end": None,
            "end_seq": None,
            "bin_from": [*begin["xy"], begin["grip_z"] - 0.5] if loaded else None,
            "bin_to": [*end["xy"], end["grip_z"] - 0.5] if loaded else None,
            "start_seq": self.sequence(),
        }
        pre = world.revision
        world.start(interval)
        self.phase_count += 1
        self.last_interval = interval
        if intervals is not None:
            intervals.append(interval)
        record("phase_start", pre, phase_id=interval["id"], operation=op)
        remaining = horizon - now()
        if duration > remaining:
            yield self.hold(remaining)
            raise StopRun("censored", "horizon_mid_phase")
        yield self.hold(duration)
        pre = world.revision
        world.complete(interval["id"])
        if self.stop_at_ws and phase == "Release" and dest == "W0":
            world.terminal = "completed"
        interval["actual_end"] = now()
        interval["end_seq"] = self.sequence()
        if self.phase_done:
            self.phase_done(interval)
        record("phase_complete", pre, phase_id=interval["id"], operation=op)
        if (
            self.check_wall_after
            and time.monotonic() - started >= wall_budget
            and world.terminal != "completed"
        ):
            raise StopRun("timed_out", "wall_budget")

    def move(self, xy, purpose, bin_id, op, dest):
        for node in path(self.world.robot["xy"], xy):
            yield from self.phase("MoveXY", purpose, bin_id, op, dest, to_xy=node)

    def transfer(self, source, dest, bin_id, purpose, op, *, retract=True):
        self.source = source
        world = self.world
        pre = world.revision
        world.reserve(op, source, dest)
        self.record("claim", pre, operation=op, destination=dest)
        if source != "W0":
            yield from self.phase(
                "LowerEmptyGripper",
                purpose,
                bin_id,
                op,
                dest,
                to_z=len(world.stacks[source]),
            )
        yield from self.phase("Grip", purpose, bin_id, op, dest)
        yield from self.phase("RaiseLoaded", purpose, bin_id, op, dest, to_z=5)
        xy = self.config["ws"] if dest == "W0" else self.config["stacks"][dest]["xy"]
        yield from self.move(xy, purpose, bin_id, op, dest)
        z = 1 if dest == "W0" else len(world.stacks[dest]) + 1
        yield from self.phase("LowerLoaded", purpose, bin_id, op, dest, to_z=z)
        yield from self.phase("Release", purpose, bin_id, op, dest)
        if retract:
            yield from self.phase(
                "RetractEmptyGripper", purpose, bin_id, op, dest, to_z=5
            )

    def retrieve(self, target, source, policy, proposal=None):
        world = self.world
        if self.strategy is None and self.decision is None and proposal is None:
            self.strategy = create_strategy(policy, seed=self.policy_seed)
        while True:
            count = self.operation_count
            self.operation_count += 1
            self.source = source
            bin_id = world.stacks[source][-1]
            purpose = "target" if bin_id == target else "blocker"
            op = f"o{count}"
            dest = "W0" if purpose == "target" else None
            yield from self.move(
                self.config["stacks"][source]["xy"], purpose, bin_id, op, dest
            )
            if purpose == "blocker":
                candidates, excluded = world.candidates(source)
                candidates.sort(key=lambda c: c["rank"])
                if not candidates:
                    self.record(
                        "decision",
                        decision_id=f"d{count}",
                        source=source,
                        bin=bin_id,
                        candidates=[],
                        excluded=excluded,
                        proposal=None,
                        validation={
                            "accepted": False,
                            "reason": "no_legal_destination",
                        },
                    )
                    raise StopRun("infeasible", "no_legal_destination")
                context = DecisionContext(
                    revision=world.revision,
                    time_ms=self.now(),
                    target=target,
                    blocker=bin_id,
                    source=source,
                    task_index=self.task_index,
                    task_count=self.task_count,
                    state=world.snapshot(),
                    candidates=tuple(Candidate(**c) for c in candidates),
                    stack_distances=world.stack_distances(source),
                    stack_positions={
                        stack: tuple(data["xy"])
                        for stack, data in self.config["stacks"].items()
                    },
                )
                if self.decision is not None:
                    dest, rev = yield from self.decision(self, context)
                elif proposal is not None:
                    # Fault injection for physical validation tests.
                    dest, rev = proposal(context)
                else:
                    dest, rev = self.strategy(context), context.revision
                try:
                    world.validate_proposal(source, dest, rev)
                except Rejected as error:
                    self.record(
                        "rejection",
                        decision_id=f"d{count}",
                        source=source,
                        bin=bin_id,
                        candidates=candidates,
                        excluded=excluded,
                        observation_revision=rev,
                        proposal=dest,
                        validation={"accepted": False, "reason": str(error)},
                    )
                    raise StopRun("policy_error", str(error))
                metadata = (
                    {"policy_id": self.decision_policy} if self.decision_policy else {}
                )
                self.record(
                    "decision",
                    decision_id=f"d{count}",
                    source=source,
                    bin=bin_id,
                    candidates=candidates,
                    excluded=excluded,
                    observation_revision=rev,
                    proposal=dest,
                    validation={"accepted": True, "reason": "legal_candidate"},
                    explanation="external_destination"
                    if metadata
                    else "uniform_legal_random"
                    if policy == RANDOM_POLICY
                    else "strategy_selection",
                    **metadata,
                )
            yield from self.transfer(
                source, dest, bin_id, purpose, op, retract=purpose != "target"
            )
            if purpose == "target":
                return
