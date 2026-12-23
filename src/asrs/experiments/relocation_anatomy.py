"""Why Nearest is close to optimal: split every option into seconds now and seconds later.

Uses the exact current-state model, so "later" is the true expected effect of a choice on
the rest of the day under optimal play, not an estimate from sampled returns.
"""

import numpy as np

from asrs.experiments.height_model import (
    RULES,
    Decisions,
    HeightEpisode,
    HeightModel,
    legal_actions,
    optimal_choice,
)
from asrs.scenarios.randomized import scenario_partition
from asrs.simulation.motion import (
    CAPACITY,
    DISTANCE,
    STACKS,
    finish_seconds,
    relocation_seconds,
)


def visited_decisions(rule, cases):
    """Decisions met by one rule, with the fixed and chosen seconds of whole episodes."""
    decisions, chosen_part, total = [], 0, 0
    for case in cases:
        episode = HeightEpisode(case["scenario"], case["workload"])
        while not episode.done:
            decision = episode.decision
            batch = Decisions(*(np.array([value]) for value in decision))
            action = int(rule(batch)[0])
            heights, source = decision[0], decision[1]
            # Only the trip and the height of the destination depend on the choice.
            chosen_part += 2 * DISTANCE[source, action]
            chosen_part += 2 * (CAPACITY - heights[action]) + 1
            decisions.append(decision)
            episode.step(action)
        total += episode.seconds
    batch = Decisions(*(np.array(column) for column in zip(*decisions)))
    return batch, chosen_part / len(cases), total / len(cases)


def option_seconds(model, decisions, values):
    """Exact (now, later) seconds of each legal option, given next-task values.

    Later blockers of the same target are handled optimally.
    """
    count = len(decisions.source)
    now = np.full((count, STACKS), np.nan)
    later = np.full((count, STACKS), np.nan)
    legal = legal_actions(decisions)

    def rest(heights, source, blockers, after):
        if blockers == 0:
            height = heights[source]
            return finish_seconds(height, source) + after[
                model.state_index(heights), source
            ]
        best = np.inf
        for stack in range(STACKS):
            if stack != source and heights[stack] < CAPACITY:
                seconds = relocation_seconds(
                    heights[source], heights[stack], DISTANCE[source, stack]
                )
                moved = heights.copy()
                moved[source] -= 1
                moved[stack] += 1
                best = min(best, seconds + rest(moved, source, blockers - 1, after))
        return best

    for row in range(count):
        heights = decisions.heights[row]
        source = decisions.source[row]
        blockers = heights[source] - 1 - decisions.target_slot[row]
        after = values[decisions.remaining_tasks[row] - 1]
        for stack in np.flatnonzero(legal[row]):
            now[row, stack] = relocation_seconds(
                heights[source], heights[stack], DISTANCE[source, stack]
            )
            moved = heights.copy()
            moved[source] -= 1
            moved[stack] += 1
            later[row, stack] = rest(moved, source, blockers - 1, after)
    return now, later


def anatomy(*, episodes=40, start=2000, sampled_decisions=3000, seed=0):
    cases = scenario_partition("validation", episodes, start=start)
    model = HeightModel()
    values = [np.zeros((len(model.heights), STACKS)), *model.task_values(optimal_choice)]
    decisions, chosen_part, total = visited_decisions(RULES["nearest"], cases)
    keep = np.random.default_rng(seed).choice(
        len(decisions.source), min(sampled_decisions, len(decisions.source)), False
    )
    sample = Decisions(*(column[keep] for column in decisions))
    now, later = option_seconds(model, sample, values)
    seconds = now + later
    regret = seconds - np.nanmin(seconds, axis=1, keepdims=True)
    rows = np.arange(len(keep))
    distance = DISTANCE[sample.source]
    spread = {
        name: float(np.mean(np.nanmax(part, axis=1) - np.nanmin(part, axis=1)))
        for name, part in (("now", now), ("later", later), ("total", seconds))
    }
    # Seconds added by one more step of distance and one more bin already in the stack,
    # comparing options of the same decision only.
    legal = ~np.isnan(now)
    properties = np.stack([distance, sample.heights], axis=2).astype(float)
    properties[~legal] = np.nan
    properties = (properties - np.nanmean(properties, axis=1, keepdims=True))[legal]
    effects = {}
    for name, part in (("now", now), ("later", later), ("total", seconds)):
        centered = (part - np.nanmean(part, axis=1, keepdims=True))[legal]
        per_step, per_bin = np.linalg.lstsq(properties, centered, rcond=None)[0]
        effects[name] = {
            "per_distance_step": float(per_step),
            "per_bin_in_destination": float(per_bin),
        }
    return {
        "episodes": episodes,
        "decisions": len(keep),
        "decisions_per_episode": len(decisions.source) / episodes,
        "nearest_seconds": float(total),
        "seconds_that_depend_on_the_choice": float(chosen_part),
        "spread_across_options": spread,
        "effects": effects,
        "rules": {
            name: {
                "mean_regret": float(regret[rows, rule(sample)].mean()),
                "optimal_share": float((regret[rows, rule(sample)] < 1e-9).mean()),
                "now": float(now[rows, rule(sample)].mean()),
                "later_minus_best": float(
                    (later[rows, rule(sample)] - np.nanmin(later, axis=1)).mean()
                ),
            }
            for name, rule in RULES.items()
            if name != "random"
        },
        "random_mean_regret": float(np.nanmean(regret, axis=1).mean()),
    }
