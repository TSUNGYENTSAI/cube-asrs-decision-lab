"""Run one operating-day study from its configuration."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("artifacts/operations"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    try:
        from asrs.experiments.operations_study import run_operations_study

        directory, report = run_operations_study(
            json.loads(args.config.read_text()), args.output, workers=args.workers
        )
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        parser.exit(1, f"Operations study stopped: {error}\n")
    print(
        json.dumps(
            {
                "directory": str(directory),
                "episodes": report["episodes"],
                "wall_seconds": report["wall_seconds"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
