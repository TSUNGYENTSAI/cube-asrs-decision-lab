"""A small reproducible experiment entry point; no orchestration service."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Neural decision research: collect, train, evaluate"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("collect", "train", "run", "compare"):
        command = commands.add_parser(name)
        command.add_argument("--config", required=True, type=Path)
        command.add_argument("--dataset", required=True, type=Path)
        if name != "collect":
            command.add_argument(
                "--output", type=Path, default=Path("artifacts/neural")
            )
    evaluate = commands.add_parser("evaluate")
    evaluate.add_argument("--run", required=True, type=Path)
    evaluate.add_argument("--dataset", required=True, type=Path)
    args = parser.parse_args()
    try:
        from asrs.experiments.neural import evaluate_run, train_run
        from asrs.experiments.neural_config import validate_config
        from asrs.training.demonstrations import (
            collect_or_read,
            dataset_coverage,
            read_dataset,
        )

        if args.command == "evaluate":
            output = evaluate_run(args.run, read_dataset(args.dataset))
        else:
            config = validate_config(json.loads(args.config.read_text()))
            if args.command in ("collect", "run", "compare"):
                dataset = collect_or_read(config["dataset"], args.dataset)
            else:
                dataset = read_dataset(args.dataset)
            output = {
                "dataset": str(args.dataset),
                "dataset_digest": dataset["dataset_digest"],
                "coverage": dataset_coverage(dataset),
            }
            if args.command == "compare":
                from asrs.experiments.model_comparison import compare_models

                path, report = compare_models(config, dataset, args.output)
                output["comparison"] = str(path)
                output["models"] = report["models"]
            elif args.command in ("train", "run"):
                directory = train_run(config, dataset, args.output)
                output["run"] = str(directory)
                if args.command == "run":
                    report = evaluate_run(directory, dataset)
                    output["offline"] = report["offline"]
                    output["closed_loop"] = {
                        key: value
                        for key, value in report["closed_loop"].items()
                        if key != "pairs"
                    }
    except (OSError, ValueError, KeyError, TypeError, ImportError) as error:
        parser.exit(1, f"neural experiment failed: {error}\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
