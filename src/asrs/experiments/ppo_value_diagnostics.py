"""Progress-only value calibration versus frozen critic Monte Carlo predictions.

Calibration/scoring split by entire validation episodes. No RL updates or GAE
value targets enter this comparison; diagnostics are exploratory, not a test set.
"""

import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np


def _episode_weights(records):
    counts = defaultdict(int)
    for record in records:
        counts[record["case_index"]] += 1
    return np.asarray([1 / counts[r["case_index"]] for r in records], dtype=float)


def _prediction_errors(actual, predicted, weights):
    error = predicted - actual
    mse = float(np.average(error**2, weights=weights))
    variance = float(
        np.average((actual - np.average(actual, weights=weights)) ** 2, weights=weights)
    )
    return {
        "rmse_seconds": math.sqrt(mse),
        "mae_seconds": float(np.average(np.abs(error), weights=weights)),
        "bias_seconds": float(np.average(error, weights=weights)),
        "r_squared": 1 - mse / variance if variance > 0 else None,
    }


def progress_value_diagnostic(episode_records, *, calibration_cases):
    """Fit intercept+slope*remaining_tasks on calibration episodes only.

    Each nonempty episode has equal aggregate weight, both in least squares and
    scoring metrics. Within-remaining-tasks centering is descriptive and uses only
    scoring records; it is not an independently evaluated predictive model.
    """
    calibration_ids = set(calibration_cases)
    records = [
        dict(record, case_index=case)
        for case, episode in episode_records.items()
        for record in episode
    ]
    fit = [r for r in records if r["case_index"] in calibration_ids]
    score = [r for r in records if r["case_index"] not in calibration_ids]
    if not fit or not score:
        raise ValueError("value_diagnostic_requires_disjoint_nonempty_episode_groups")
    for record in records:
        if any(
            not math.isfinite(record[name])
            for name in ("remaining_tasks", "critic_value_seconds", "mc_return_seconds")
        ):
            raise ValueError("value_diagnostic_nonfinite_record")
    fit_x = np.asarray([[1, r["remaining_tasks"]] for r in fit], dtype=float)
    fit_y = np.asarray([r["mc_return_seconds"] for r in fit], dtype=float)
    fit_weights = np.sqrt(_episode_weights(fit))
    coefficients, _, rank, _ = np.linalg.lstsq(
        fit_x * fit_weights[:, None], fit_y * fit_weights, rcond=None
    )
    if rank < 2:
        raise ValueError("value_diagnostic_progress_has_no_variation")
    actual = np.asarray([r["mc_return_seconds"] for r in score], dtype=float)
    critic = np.asarray([r["critic_value_seconds"] for r in score], dtype=float)
    progress = np.asarray([[1, r["remaining_tasks"]] for r in score]) @ coefficients
    weights = _episode_weights(score)
    centered_actual = actual.copy()
    centered_critic = critic.copy()
    remaining = np.asarray([r["remaining_tasks"] for r in score])
    for tasks in np.unique(remaining):
        mask = remaining == tasks
        centered_actual[mask] -= np.average(actual[mask], weights=weights[mask])
        centered_critic[mask] -= np.average(critic[mask], weights=weights[mask])
    actual_var = float(np.average(centered_actual**2, weights=weights))
    critic_var = float(np.average(centered_critic**2, weights=weights))
    correlation = None
    if actual_var > 0 and critic_var > 0:
        correlation = float(
            np.average(centered_actual * centered_critic, weights=weights)
            / math.sqrt(actual_var * critic_var)
        )
    return {
        "method": "episode_equal_weighted_linear_remaining_tasks_with_intercept",
        "calibration_cases": sorted(calibration_ids),
        "scoring_cases": sorted(set(episode_records) - calibration_ids),
        "nonempty_scoring_cases": sorted({r["case_index"] for r in score}),
        "empty_cases": sorted(
            case for case, rows in episode_records.items() if not rows
        ),
        "calibration_decisions": len(fit),
        "scoring_decisions": len(score),
        "intercept_seconds": float(coefficients[0]),
        "slope_seconds_per_remaining_task": float(coefficients[1]),
        "critic": _prediction_errors(actual, critic, weights),
        "progress_only": _prediction_errors(actual, progress, weights),
        "within_remaining_tasks": {
            "descriptive_only": True,
            "centered_correlation": correlation,
            "critic_centered_rmse_seconds": math.sqrt(
                float(
                    np.average(
                        (centered_critic - centered_actual) ** 2, weights=weights
                    )
                )
            ),
            "zero_centered_rmse_seconds": math.sqrt(actual_var),
        },
        "scoring_records": [
            dict(
                r,
                progress_prediction_seconds=float(p),
                centered_mc_return_seconds=float(a),
                centered_critic_value_seconds=float(v),
            )
            for r, p, a, v in zip(score, progress, centered_actual, centered_critic)
        ],
        "limitations": "One sampled return per visited state, correlated within episodes; progress-adjusted correlation does not isolate inventory effects from target/blocker/source, action randomness, or critic bias. No untouched-test claim.",
    }


def evaluate_critic_progress(evaluation_directory, policy):
    """Use the first half of the fixed cases to calibrate, second half to score."""
    directory = Path(evaluation_directory)
    metadata = json.loads((directory / "config.json").read_text())
    if not policy.endswith("_sample"):
        raise ValueError("critic_mc_diagnostic_requires_sampled_policy")
    episodes = {}
    for path in sorted((directory / "critic" / policy).glob("*.json")):
        saved = json.loads(path.read_text())
        episodes[saved["case_index"]] = saved["records"]
    count = metadata["config"]["episodes"]
    if set(episodes) != set(range(count)):
        raise ValueError("value_diagnostic_missing_evaluation_episodes")
    return progress_value_diagnostic(episodes, calibration_cases=range(count // 2))
