"""Raw observable-context serialization, independent of study and tensor choices."""

from copy import deepcopy
from dataclasses import asdict

from asrs.strategies.contracts import ACTIONS, Candidate, DecisionContext

RECORD_SCHEMA = "asrs-raw-decision-v1"


def context_to_record(context):
    return {
        "schema": RECORD_SCHEMA,
        **asdict(context),
        "action_ids": list(context.action_ids),
        "legal_mask": list(context.legal_mask),
    }


def context_from_record(record):
    if record["schema"] != RECORD_SCHEMA or tuple(record["action_ids"]) != ACTIONS:
        raise ValueError("raw_decision_contract")
    context = DecisionContext(
        revision=record["revision"],
        time_ms=record["time_ms"],
        target=record["target"],
        blocker=record["blocker"],
        source=record["source"],
        state=deepcopy(record["state"]),
        candidates=tuple(Candidate(**item) for item in record["candidates"]),
        stack_positions={
            key: tuple(value) for key, value in record["stack_positions"].items()
        },
        stack_distances=dict(record["stack_distances"]),
    )
    if (
        set(context.state["stacks"]) != set(ACTIONS)
        or set(context.stack_positions) != set(ACTIONS)
        or set(context.stack_distances) != set(ACTIONS)
        or context.source not in ACTIONS
        or any(type(value) is not bool for value in record["legal_mask"])
        or tuple(record["legal_mask"]) != context.legal_mask
        or not context.legal_candidates
        or len(set(context.legal_candidates)) != len(context.candidates)
        or not set(context.legal_candidates) <= set(ACTIONS)
    ):
        raise ValueError("raw_decision_state_or_mask")
    for candidate in context.candidates:
        if candidate.distance != context.stack_distances[candidate.stack]:
            raise ValueError("raw_candidate_distance")
    return context
