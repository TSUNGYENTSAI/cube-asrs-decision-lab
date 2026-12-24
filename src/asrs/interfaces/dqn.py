"""Run or read a fixed DQN training study."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("artifacts/dqn/training"))
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Create a new study rather than reuse complete matching evidence",
    )
    args = parser.parse_args()
    try:
        from asrs.experiments.dqn_training import load_or_run_dqn

        directory, report = load_or_run_dqn(
            json.loads(args.config.read_text()),
            args.output,
            workers=args.workers,
            force=args.force,
        )
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        parser.exit(1, f"DQN study stopped: {error}\n")
    print(json.dumps({"directory": str(directory), "runs": report["runs"]}, indent=2))


if __name__ == "__main__":
    main()
