"""Explicit entry point for the bounded PPO inspection, pilot and extended configurations."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Run/read a fixed PPO training study")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("artifacts/ppo/training"))
    parser.add_argument(
        "--force",
        action="store_true",
        help="Create a new study rather than reuse complete matching evidence",
    )
    args = parser.parse_args()
    try:
        from asrs.experiments.ppo_training import load_or_run_ppo

        directory, report = load_or_run_ppo(
            json.loads(args.config.read_text()), args.output, force=args.force
        )
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        parser.exit(1, f"PPO study stopped: {error}\n")
    print(
        json.dumps(
            {
                "directory": str(directory),
                "outcome": report["outcome"],
                "episodes": report["completed_episodes"],
                "decisions": report["decisions"],
                "wall_seconds": report["wall_seconds"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
