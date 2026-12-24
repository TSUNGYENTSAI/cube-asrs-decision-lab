"""Preflight return/value scale inspection; no PPO optimization or held-out claims."""

import uuid
from pathlib import Path

import torch

from asrs.experiments.neural import source_metadata
from asrs.experiments.ppo_model import IndependentActorCritic
from asrs.experiments.ppo_observation import CurrentInventoryEncoder
from asrs.inference.actions import mask_logits
from asrs.scenarios.controlled import resolve_case
from asrs.simulation.persistent import runtime_info
from asrs.storage import publish_json
from asrs.strategies.relocation import Nearest, Random
from asrs.training.environment import run_strategy
from asrs.training.rewards import complete_episode_rewards


def distribution_summary(values):
    """Linear-interpolated descriptive quantiles, not independent-sample inference."""
    tensor = torch.tensor(values, dtype=torch.float64)
    if tensor.numel() == 0:
        return {
            "count": 0,
            "min": None,
            "p05": None,
            "median": None,
            "p95": None,
            "max": None,
        }
    quantiles = torch.quantile(
        tensor, torch.tensor([0.05, 0.5, 0.95], dtype=torch.float64)
    ).tolist()
    return {
        "count": tensor.numel(),
        "min": tensor.min().item(),
        "p05": quantiles[0],
        "median": quantiles[1],
        "p95": quantiles[2],
        "max": tensor.max().item(),
    }


class UntrainedActor:
    """A frozen initial network with an independent categorical sampling stream."""

    id = "ppo-k0-untrained-scale-probe"

    def __init__(self, model, encoder, seed):
        self.model, self.encoder, self.seed = model, encoder, seed
        self.generator = torch.Generator().manual_seed(seed)
        self.decisions = []

    @torch.inference_mode()
    def __call__(self, context):
        observation = self.encoder(context)
        logits, scaled_value = self.model(observation.features)
        distribution = torch.distributions.Categorical(
            logits=mask_logits(logits, observation.legal_mask)
        )
        index = torch.multinomial(
            distribution.probs, 1, generator=self.generator
        ).item()
        flat = self.model.flatten_features(observation.features)
        hidden = self.model.actor[:-1](flat)
        self.decisions.append(
            {
                "action_index": index,
                "log_probability": distribution.log_prob(torch.tensor(index)).item(),
                "probabilities": distribution.probs.tolist(),
                "scaled_value": scaled_value.item(),
                "value_seconds": scaled_value.item() * self.model.value_scale_seconds,
                "actor_second_hidden_abs_gt_0_95_fraction": (hidden.abs() > 0.95)
                .float()
                .mean()
                .item(),
            }
        )
        return context.action_ids[index]


def probe_return_scale(
    output,
    *,
    workload_seeds=(0, 1, 2),
    tasks=100,
    initialization_seed=42,
    policy_seed=42,
):
    """Existing balanced Reference/uniform cases are diagnostics, not chosen train/test data."""
    seeds = list(workload_seeds)
    if (
        not seeds
        or len(set(seeds)) != len(seeds)
        or any(type(seed) is not int or seed < 0 for seed in seeds)
    ):
        raise ValueError("invalid_probe_workload_seeds")
    encoder = CurrentInventoryEncoder()
    cuda_devices = (
        list(range(torch.cuda.device_count())) if torch.cuda.is_available() else []
    )
    with torch.random.fork_rng(devices=cuda_devices):
        torch.manual_seed(initialization_seed)
        model = IndependentActorCritic(encoder.contract).eval().requires_grad_(False)
    directory = Path(output) / str(uuid.uuid4())
    metadata = {
        "schema": "asrs-ppo-return-scale-probe-v1",
        "purpose": "preflight_only_not_training_or_held_out_evaluation",
        "scenario": "controlled_balanced_Reference_uniform",
        "workload_seeds": seeds,
        "tasks": tasks,
        "initialization_seed": initialization_seed,
        "policy_seed": policy_seed,
        "model": model.config,
        "observation_contract": encoder.contract,
        "source": source_metadata(),
        "runtime": {**runtime_info(), "torch": str(torch.__version__), "device": "cpu"},
    }
    publish_json(directory / "config.json", metadata)
    torch.save(model.state_dict(), directory / "initial-model.pt")
    rows = []
    pooled = {name: [] for name in ("nearest", "random", "untrained_actor")}
    previous_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        for seed in seeds:
            resolved = resolve_case("Reference", seed, tasks=tasks)
            for name, policy_returns in pooled.items():
                if name == "nearest":
                    strategy = Nearest()
                elif name == "random":
                    strategy = Random(seed=policy_seed)
                else:
                    strategy = UntrainedActor(model, encoder, policy_seed)
                episode = run_strategy(
                    resolved["scenario"], resolved["workload"], strategy
                )
                path = directory / f"seed-{seed}" / name
                publish_json(path / "episode.json", episode)
                # Incomplete episodes stop this diagnostic; no retries or favorable returns.
                accounting = complete_episode_rewards(episode)
                rewards = torch.tensor(
                    accounting["action_rewards_seconds"], dtype=torch.float64
                )
                returns = rewards.flip(0).cumsum(0).flip(0).tolist()
                policy_returns.extend(returns)
                details = {
                    "accounting": accounting,
                    "returns_seconds": returns,
                    "returns_scaled": [
                        value / model.value_scale_seconds for value in returns
                    ],
                }
                if name == "untrained_actor":
                    details["policy_decisions"] = strategy.decisions
                publish_json(path / "return-inspection.json", details)
                rows.append(
                    {
                        "workload_seed": seed,
                        "policy": name,
                        "completion_seconds": accounting["completion_seconds"],
                        "decisions": len(returns),
                        "returns_seconds": distribution_summary(returns),
                        "returns_scaled": distribution_summary(
                            details["returns_scaled"]
                        ),
                        "episode": str((path / "episode.json").relative_to(directory)),
                        "inspection": str(
                            (path / "return-inspection.json").relative_to(directory)
                        ),
                    }
                )
        report = {
            "schema": metadata["schema"],
            "value_scale_seconds": model.value_scale_seconds,
            "scope": "Monte Carlo return-to-go from complete diagnostic trajectories, not GAE targets or learned critic accuracy",
            "rows": rows,
            "pooled_decisions": {
                name: {
                    "returns_seconds": distribution_summary(values),
                    "returns_scaled": distribution_summary(
                        [value / model.value_scale_seconds for value in values]
                    ),
                }
                for name, values in pooled.items()
            },
            "limitations": "Decisions within trajectories are correlated. Three workload seeds are a scale check, not a policy ranking or training distribution choice.",
        }
        publish_json(directory / "report.json", report)
    except Exception as error:
        publish_json(
            directory / "failure.json",
            {"error_type": type(error).__name__, "reason": str(error)},
        )
        raise
    finally:
        torch.set_num_threads(previous_threads)
    return directory, report


def load_or_probe_return_scale(
    output,
    *,
    workload_seeds=(0, 1, 2),
    tasks=100,
    initialization_seed=42,
    policy_seed=42,
    force=False,
):
    """Cache handling belongs to the study module; saved source remains visible."""
    encoder = CurrentInventoryEncoder()
    with torch.random.fork_rng(devices=[]):
        config = IndependentActorCritic(encoder.contract).config
    expected = {
        "schema": "asrs-ppo-return-scale-probe-v1",
        "scenario": "controlled_balanced_Reference_uniform",
        "workload_seeds": list(workload_seeds),
        "tasks": tasks,
        "initialization_seed": initialization_seed,
        "policy_seed": policy_seed,
        "model": config,
        "observation_contract": encoder.contract,
    }
    if not force:
        for path in sorted(
            Path(output).glob("*/config.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ):
            import json

            metadata = json.loads(path.read_text())
            if any(metadata.get(key) != value for key, value in expected.items()):
                continue
            report_path = path.parent / "report.json"
            if not report_path.is_file():
                continue
            report = json.loads(report_path.read_text())
            expected_slots = [
                (seed, name)
                for seed in workload_seeds
                for name in ("nearest", "random", "untrained_actor")
            ]
            if [
                (row["workload_seed"], row["policy"]) for row in report["rows"]
            ] != expected_slots:
                raise ValueError("return_scale_manifest_slots")
            if not (path.parent / "initial-model.pt").is_file() or any(
                not (path.parent / row[field]).is_file()
                for row in report["rows"]
                for field in ("episode", "inspection")
            ):
                raise ValueError("return_scale_missing_evidence")
            return path.parent, report
    return probe_return_scale(
        output,
        workload_seeds=workload_seeds,
        tasks=tasks,
        initialization_seed=initialization_seed,
        policy_seed=policy_seed,
    )
