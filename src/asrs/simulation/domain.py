import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass, field

SCHEMA = "asrs-independent-run-v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def fixture(heights=(4, 4, 4, 4, 3, 3, 2, 2, 1)):
    n = 0
    stacks = {}
    for rank, height in enumerate(heights):
        bins = [f"B{i:02}" for i in range(n, n + height)]
        stacks[f"S{rank}"] = {
            "rank": rank,
            "xy": [rank % 3, rank // 3],
            "capacity": 4,
            "bins": bins,
        }
        n += height
    return {
        "id": "top-access-grid27-v1"
        if tuple(heights) == (4, 4, 4, 4, 3, 3, 2, 2, 1)
        else "synthetic-capacity-test",
        "stacks": stacks,
        "robot_start": [1, 0],
        "ws": [1, -1],
        "model": "top-access-motion-v1",
        "timing": {
            "empty_xy": 1000,
            "loaded_xy": 1000,
            "empty_vertical": 1000,
            "loaded_vertical": 1000,
            "grip": 1000,
            "release": 1000,
        },
    }


class Rejected(Exception):
    pass


@dataclass
class World:
    config: dict
    stacks: dict = field(init=False)
    robot: dict = field(init=False)
    ws: str | None = None
    claims: dict = field(default_factory=dict)
    locks: dict = field(default_factory=dict)
    active: dict | None = None
    revision: int = 0
    terminal: str | None = None
    completed_phases: set = field(default_factory=set)

    def __post_init__(self):
        self.config = deepcopy(self.config)
        self.stacks = {k: list(v["bins"]) for k, v in self.config["stacks"].items()}
        self.robot = {
            "xy": list(self.config["robot_start"]),
            "grip_z": 5,
            "cargo": None,
        }
        self.bin_ids = sorted(b for bins in self.stacks.values() for b in bins)
        if len(set(self.bin_ids)) != len(self.bin_ids):
            raise Rejected("duplicate_bin")
        if len(self.stacks) != 9 or any(
            self.config["stacks"][f"S{i}"]["xy"] != [i % 3, i // 3]
            or self.config["stacks"][f"S{i}"]["rank"] != i
            or self.config["stacks"][f"S{i}"]["capacity"] != 4
            for i in range(9)
        ):
            raise Rejected("invalid_grid")
        if self.config["robot_start"] != [1, 0] or self.config["ws"] != [1, -1]:
            raise Rejected("invalid_start_or_dock")
        if (
            self.config["model"] != "top-access-motion-v1"
            or set(self.config["timing"])
            != {
                "empty_xy",
                "loaded_xy",
                "empty_vertical",
                "loaded_vertical",
                "grip",
                "release",
            }
            or any(
                not isinstance(t, int) or isinstance(t, bool) or t <= 0
                for t in self.config["timing"].values()
            )
        ):
            raise Rejected("invalid_timing_or_model")
        self.check()

    def _state(self):
        return {
            "stacks": self.stacks,
            "robot": self.robot,
            "ws": self.ws,
            "claims": self.claims,
            "locks": self.locks,
            "active": self.active,
            "revision": self.revision,
            "terminal": self.terminal,
        }

    def snapshot(self):
        return deepcopy(self._state())

    def state_digest(self):
        # Hash synchronously; only snapshots retained by callers need a copy.
        return digest(self._state())

    def check(self):
        ids = [b for bins in self.stacks.values() for b in bins]
        ids += [b for b in [self.robot["cargo"], self.ws] if b is not None]
        if sorted(ids) != self.bin_ids or len(ids) != len(set(ids)):
            raise Rejected("custody_invariant")
        for stack, bins in self.stacks.items():
            incoming = sum(c["destination"] == stack for c in self.claims.values())
            if len(bins) + incoming > self.config["stacks"][stack]["capacity"]:
                raise Rejected("capacity_invariant")
        if (
            sum(c["destination"] == "W0" for c in self.claims.values())
            + int(self.ws is not None)
            > 1
        ):
            raise Rejected("ws_capacity")

    def reserve(self, operation, source, destination):
        # Capacity validation is independent of robot exclusivity (C6 last-slot case).
        if (
            operation in self.claims
            or source == destination
            or source not in (*self.stacks, "W0")
        ):
            raise Rejected("invalid_claim")
        if destination == "W0":
            free = (
                1
                - int(self.ws is not None)
                - sum(c["destination"] == "W0" for c in self.claims.values())
            )
        elif destination in self.stacks:
            free = (
                self.config["stacks"][destination]["capacity"]
                - len(self.stacks[destination])
                - sum(c["destination"] == destination for c in self.claims.values())
            )
        else:
            raise Rejected("unknown_destination")
        if free <= 0:
            raise Rejected("destination_full")
        if source == "W0" and self.ws is None:
            raise Rejected("ws_empty")
        if source in self.locks:
            raise Rejected("source_locked")
        self.claims[operation] = {"source": source, "destination": destination}
        self.locks[source] = operation
        self.revision += 1
        self.check()

    def stack_distances(self, source):
        """Raw Manhattan grid distances to all stacks, regardless of legality."""
        sx, sy = self.config["stacks"][source]["xy"]
        return {
            stack: abs(sx - data["xy"][0]) + abs(sy - data["xy"][1])
            for stack, data in self.config["stacks"].items()
        }

    def candidates(self, source):
        distances = self.stack_distances(source)
        candidates, excluded = [], []
        for name, data in self.config["stacks"].items():
            free = (
                data["capacity"]
                - len(self.stacks[name])
                - sum(c["destination"] == name for c in self.claims.values())
            )
            if name == source or free <= 0:
                excluded.append(
                    {"stack": name, "reason": "source" if name == source else "full"}
                )
            else:
                candidates.append(
                    {
                        "stack": name,
                        "free": free,
                        "distance": distances[name],
                        "rank": data["rank"],
                    }
                )
        return candidates, excluded

    def validate_proposal(self, source, destination, revision):
        if revision != self.revision:
            raise Rejected("stale_revision")
        if destination not in [c["stack"] for c in self.candidates(source)[0]]:
            raise Rejected("noncandidate")

    def start(self, interval):
        if self.active or self.terminal or interval["id"] in self.completed_phases:
            raise Rejected("robot_busy_or_repeated")
        phase = interval["phase"]
        if phase not in (
            "MoveXY",
            "LowerEmptyGripper",
            "Grip",
            "RaiseLoaded",
            "LowerLoaded",
            "Release",
            "RetractEmptyGripper",
        ):
            raise Rejected("unknown_phase")
        if (
            interval["operation"] in self.claims
            and self.locks.get(interval["source"]) != interval["operation"]
        ):
            raise Rejected("missing_source_lock")
        if (
            phase in ("RaiseLoaded", "LowerLoaded")
            and self.robot["cargo"] != interval["bin"]
        ):
            raise Rejected("missing_cargo")
        if (
            phase in ("LowerEmptyGripper", "RetractEmptyGripper")
            and self.robot["cargo"] is not None
        ):
            raise Rejected("unexpected_cargo")
        if phase == "MoveXY" and self.robot["grip_z"] != 5:
            raise Rejected("gripper_not_raised")
        if interval["from"] != {"xy": self.robot["xy"], "grip_z": self.robot["grip_z"]}:
            raise Rejected("pose_discontinuity")
        if phase == "Grip":
            self.validate_grip(interval)
        if phase == "Release":
            self.validate_release(interval)
        self.active = deepcopy(interval)
        self.revision += 1
        self.check()

    def validate_grip(self, interval):
        source, op = interval["source"], interval["operation"]
        claim = self.claims.get(op)
        top = (
            self.ws
            if source == "W0"
            else (self.stacks[source][-1] if self.stacks[source] else None)
        )
        if (
            not claim
            or claim["source"] != source
            or self.locks.get(source) != op
            or self.robot["cargo"] is not None
            or top != interval["bin"]
        ):
            raise Rejected("non_top_or_no_claim")
        xy = (
            self.config["ws"] if source == "W0" else self.config["stacks"][source]["xy"]
        )
        z = 1 if source == "W0" else len(self.stacks[source])
        if self.robot["xy"] != xy or self.robot["grip_z"] != z:
            raise Rejected("grip_pose")

    def validate_release(self, interval):
        op, dest = interval["operation"], interval["destination"]
        if (
            op not in self.claims
            or self.claims[op]["destination"] != dest
            or self.robot["cargo"] != interval["bin"]
        ):
            raise Rejected("invalid_release_custody_or_claim")
        expected_xy = (
            self.config["ws"] if dest == "W0" else self.config["stacks"][dest]["xy"]
        )
        expected_z = 1 if dest == "W0" else len(self.stacks[dest]) + 1
        if self.robot["xy"] != expected_xy or self.robot["grip_z"] != expected_z:
            raise Rejected("release_pose")
        if dest == "W0":
            if self.ws is not None:
                raise Rejected("ws_full")
        elif (
            len(self.stacks[dest])
            + sum(c["destination"] == dest for k, c in self.claims.items() if k != op)
            >= self.config["stacks"][dest]["capacity"]
        ):
            raise Rejected("destination_full")

    def complete(self, phase_id):
        if (
            phase_id in self.completed_phases
            or not self.active
            or self.active["id"] != phase_id
        ):
            raise Rejected("repeated_or_unknown_completion")
        i = self.active
        phase, op, source, dest = (
            i["phase"],
            i["operation"],
            i["source"],
            i["destination"],
        )
        # Validate all effects before committing any of them.
        if phase == "Grip":
            self.validate_grip(i)
        if phase == "Release":
            self.validate_release(i)
        if phase == "Grip":
            if source == "W0":
                self.robot["cargo"], self.ws = self.ws, None
            else:
                self.robot["cargo"] = self.stacks[source].pop()
        if phase == "Release":
            if dest == "W0":
                self.ws = self.robot["cargo"]
                del self.locks[source]
            else:
                self.stacks[dest].append(self.robot["cargo"])
            self.robot["cargo"] = None
            del self.claims[op]
        if phase == "RetractEmptyGripper":
            del self.locks[source]
        self.robot["xy"] = list(i["to"]["xy"])
        self.robot["grip_z"] = i["to"]["grip_z"]
        self.active = None
        self.completed_phases.add(phase_id)
        self.revision += 1
        self.check()


def path(start, end):
    if start == end:
        return []
    here = list(start)
    nodes = []
    if here == [1, -1]:
        here = [1, 0]
        nodes.append(list(here))
    grid_end = [1, 0] if end == [1, -1] else end
    for axis in (0, 1):
        while here[axis] != grid_end[axis]:
            here[axis] += 1 if grid_end[axis] > here[axis] else -1
            nodes.append(list(here))
    if end == [1, -1]:
        nodes.append([1, -1])
    return nodes
