"""Evaluate frozen PPO checkpoints on one fixed validation workload definition."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Matched PPO / heuristic evaluation")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--training", type=Path, required=True)
    parser.add_argument("--iterations", type=int, nargs="+", default=[0, 20])
    parser.add_argument("--output", type=Path, default=Path("artifacts/ppo/evaluation"))
    parser.add_argument(
        "--bc-checkpoint",
        type=Path,
        help="Optional existing BC Nearest checkpoint evaluated on the same workloads",
    )
    parser.add_argument("--without-baselines", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        from asrs.experiments.ppo_evaluation import load_or_run_evaluation

        directory, report = load_or_run_evaluation(
            json.loads(args.config.read_text()),
            args.training,
            args.output,
            iterations=args.iterations,
            include_baselines=not args.without_baselines,
            bc_checkpoint=args.bc_checkpoint,
            force=args.force,
        )
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        parser.exit(1, f"PPO evaluation stopped: {error}\n")
    print(
        json.dumps(
            {
                "directory": str(directory),
                "episodes": report["completed_episodes"],
                "summary": report["summary"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
