"""An operating day: orders are released over time and served one by one by one robot.

This lifecycle adds three decisions to the shared World and Executor: which released order
to serve next, and where each target returns. Relocation, legality, custody and motion time
are the existing ones. Persistent Tasks remains the contract for fixed-order studies.
"""

import time

import salabim as sim

from asrs.simulation.domain import Rejected, World, digest
from asrs.simulation.executor import Executor, StopRun
from asrs.strategies.operations import OperationView, WaitingOrder

SCHEMA = "asrs-operation-result-v1"


def validate_orders(orders, bin_ids):
    if not orders or any(
        set(order) != {"bin", "release_ms"}
        or order["bin"] not in bin_ids
        or type(order["release_ms"]) is not int
        or order["release_ms"] < 0
        for order in orders
    ):
        raise Rejected("invalid_orders")
    releases = [order["release_ms"] for order in orders]
    if releases != sorted(releases):
        raise Rejected("orders_not_in_release_order")


def _number(bin_id):
    return int(bin_id[1:])


def run_operation(
    scenario,
    orders,
    policy,
    *,
    visible=None,
    trace=False,
    horizon_ms=100_000_000,
    wall_seconds=300,
):
    """Serve every order. Each policy decision is validated by the World before it acts.

    `visible` limits how many released orders the policy knows, oldest first and including
    the one being served. With visible=1 nothing about the next order is known.
    An order is delivered at workstation Release and finished after return and retract.
    With nothing released the robot waits where it is. Any abnormal stop raises.
    """
    if visible is not None and visible < 1:
        raise Rejected("visible_must_include_the_current_order")
    world = World(scenario)
    validate_orders(orders, world.bin_ids)
    env = sim.Environment(
        trace=False, yieldless=False, time_unit="milliseconds", random_seed=0
    )
    rows, decisions, events, intervals = [], [], [], []
    unserved = list(range(len(orders)))
    history = []
    failure = None

    def record(kind, pre=None, **fields):
        events.append(kind)
        return len(events) - 1

    def view(started_from, *, serving):
        limit = None if visible is None else visible - serving
        released = [n for n in unserved if orders[n]["release_ms"] <= env.now()]
        return OperationView(
            stacks=[
                [_number(b) for b in world.stacks[f"S{rank}"]]
                for rank in range(len(world.stacks))
            ],
            robot=started_from,
            now=int(env.now()) // 1000,
            waiting=tuple(
                WaitingOrder(
                    n, _number(orders[n]["bin"]), orders[n]["release_ms"] // 1000
                )
                for n in released[:limit]
            ),
            history=tuple(history),
        )

    def serve(executor, number, robot):
        target = orders[number]["bin"]
        source = next(s for s, bins in world.stacks.items() if target in bins)
        rank = int(source[1:])
        history.append(_number(target))
        row = {
            "order": number,
            "bin": target,
            "source": source,
            "release_ms": orders[number]["release_ms"],
            "start_ms": int(env.now()),
            "blockers": len(world.stacks[source])
            - 1
            - world.stacks[source].index(target),
        }

        def relocate(context):
            destination = policy.relocate(
                view(robot, serving=True), rank, _number(target)
            )
            decisions.append(["relocate", int(destination)])
            return f"S{destination}", context.revision

        yield from executor.retrieve(target, source, policy.id, relocate)
        row["delivered_ms"] = int(env.now())
        destination = int(
            policy.place(view(robot, serving=True), rank, _number(target))
        )
        decisions.append(["place", destination])
        operation = f"o{executor.operation_count}"
        executor.operation_count += 1
        yield from executor.transfer(
            "W0", f"S{destination}", target, "return", operation
        )
        row.update(returned_to=f"S{destination}", finished_ms=int(env.now()))
        rows.append(row)
        return destination

    def action(executor):
        nonlocal failure
        robot = scenario_start_rank(world)
        try:
            while unserved:
                next_release = orders[unserved[0]]["release_ms"]
                if next_release > env.now():
                    yield executor.hold(next_release - env.now())
                current = view(robot, serving=False)
                choice = policy.next_order(current)
                if not 0 <= choice < len(current.waiting):
                    raise Rejected("order_not_waiting")
                number = current.waiting[choice].number
                decisions.append(["order", number])
                unserved.remove(number)
                robot = yield from serve(executor, number, robot)
        except (StopRun, Rejected) as stop:
            failure = getattr(stop, "reason", None) or str(stop)

    Executor(
        env=env,
        world=world,
        record=record,
        sequence=lambda: len(events),
        started=time.monotonic(),
        horizon=horizon_ms,
        wall_budget=wall_seconds,
        intervals=intervals if trace else None,
        action=action,
        check_wall_after=False,
    )
    env.run()
    if failure or unserved:
        raise Rejected(f"operation_stopped: {failure or 'orders_left'}")
    world.check()
    result = {
        "schema": SCHEMA,
        "policy_id": policy.id,
        "visible": visible,
        "scenario_hash": digest(scenario),
        "orders": orders,
        "rows": rows,
        "decisions": decisions,
        "completion_ms": int(env.now()),
        "final_stacks": {stack: list(bins) for stack, bins in world.stacks.items()},
    }
    result["digest"] = digest(result)
    if trace:
        return result, {"scenario": scenario, "intervals": intervals}
    return result


def scenario_start_rank(world):
    start = world.robot["xy"]
    return next(
        data["rank"]
        for data in world.config["stacks"].values()
        if data["xy"] == start
    )


def check_motion(run):
    """Rebuild a traced day from its motion alone; reject any gap, jump or lost bin.

    Returns who holds each bin from every time that it changes, for display.
    """
    scenario = run["scenario"]
    stacks = {name: list(data["bins"]) for name, data in scenario["stacks"].items()}
    where = {
        **{name: data["xy"] for name, data in scenario["stacks"].items()},
        "W0": scenario["ws"],
    }
    clock, pose = 0, {"xy": scenario["robot_start"], "grip_z": 5}
    held, workstation = None, None
    custody = [{"t": 0, "stacks": dict(stacks), "cargo": None, "ws": None}]
    for motion in run["intervals"]:
        if motion["start"] < clock or motion["from"] != pose:
            raise ValueError(f"trace_gap: {motion['id']}")
        if motion["loaded"] and motion["attached_bin"] != held:
            raise ValueError(f"trace_custody: {motion['id']}")
        clock, pose = motion["actual_end"], motion["to"]
        if motion["phase"] == "Grip":
            if pose["xy"] == where["W0"]:
                held, workstation = workstation, None
            else:
                source = motion["source"]
                held = stacks[source][-1]
                stacks[source] = stacks[source][:-1]
            if held != motion["bin"]:
                raise ValueError(f"trace_wrong_bin: {motion['id']}")
        if motion["phase"] == "Release":
            if pose["xy"] != where[motion["destination"]]:
                raise ValueError(f"trace_destination: {motion['id']}")
            if motion["destination"] == "W0":
                workstation = held
            else:
                stacks[motion["destination"]] = [*stacks[motion["destination"]], held]
            held = None
        if motion["phase"] in ("Grip", "Release"):
            custody.append(
                {"t": clock, "stacks": dict(stacks), "cargo": held, "ws": workstation}
            )
    if clock != run["completion_ms"] or stacks != run["final_stacks"]:
        raise ValueError("trace_does_not_reach_the_recorded_end")
    return custody
