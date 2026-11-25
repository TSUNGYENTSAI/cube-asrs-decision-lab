"""A small reproducible experiment entry point; no orchestration service."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Neural decision research: collect, train, evaluate"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("collect", "train", "run", "compare", "representations", "parameters"):
        command = commands.add_parser(name)
        command.add_argument("--config", required=True, type=Path)
        command.add_argument("--dataset", required=True, type=Path)
        if name != "collect":
            command.add_argument(
                "--output",
                type=Path,
                default=Path("artifacts/observation-representation")
                if name in ("representations", "parameters")
                else Path("artifacts/neural"),
            )
        if name in ("representations", "parameters"):
            command.add_argument("--study", required=True, type=Path)
            command.add_argument("--baseline", type=Path)
            command.add_argument("--force", action="store_true")
    evaluate = commands.add_parser("evaluate")
    evaluate.add_argument("--run", required=True, type=Path)
    evaluate.add_argument("--dataset", required=True, type=Path)
    args = parser.parse_args()
    try:
        from asrs.experiments.demonstrations import (
            collect_or_read,
            dataset_coverage,
            read_dataset,
        )
        from asrs.experiments.neural import evaluate_run, train_run
        from asrs.experiments.neural_config import validate_config

        if args.command == "evaluate":
            output = evaluate_run(args.run, read_dataset(args.dataset))
        else:
            config = validate_config(json.loads(args.config.read_text()))
            if args.command in (
                "collect",
                "run",
                "compare",
                "representations",
                "parameters",
            ):
                dataset = collect_or_read(config["dataset"], args.dataset)
            else:
                dataset = read_dataset(args.dataset)
            output = {
                "dataset": str(args.dataset),
                "dataset_digest": dataset["dataset_digest"],
                "coverage": dataset_coverage(dataset),
            }
            if args.command in ("representations", "parameters"):
                from asrs.experiments.representation import (
                    compare_parameter_budgets,
                    compare_representations,
                    find_representation_study,
                )

                settings = json.loads(args.study.read_text())
                if args.command == "parameters":
                    baseline_settings = {
                        "schema": "asrs-representation-study-v1",
                        "seeds": settings["seeds"],
                        "epochs": settings["epochs"],
                        "align_initialization": True,
                    }
                else:
                    baseline_settings = settings
                baseline = args.baseline
                if baseline is None and not args.force:
                    baseline = find_representation_study(
                        config, dataset, args.output, baseline_settings
                    )
                directory, results = compare_representations(
                    config,
                    dataset,
                    args.output,
                    baseline_settings,
                    baseline=baseline,
                )
                if args.command == "parameters":
                    directory, results = compare_parameter_budgets(
                        config,
                        dataset,
                        Path.cwd(),
                        directory,
                        results,
                        settings,
                        force=args.force,
                        output=args.output / "parameter-matched",
                    )
                output["study"] = str(directory)
                output["runs"] = len(results)
            elif args.command == "compare":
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
