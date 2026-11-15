import argparse
import json

from asrs.experiments.artifacts import save_run
from asrs.experiments.independent import evaluate
from asrs.experiments.persistent import evaluate_matrix, evaluate_persistent
from asrs.simulation.independent import run_trial
from asrs.simulation.persistent import (
    make_spec,
    read_result,
    replay,
    run_trajectory,
    save_result,
)
from asrs.strategies.relocation import POLICIES


def main():
    parser = argparse.ArgumentParser(
        description="Synthetic ASRS experiments and verified replay"
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--controlled",
        action="store_true",
        help="Execute resolved five-case sensitivity matrix and verify all runs",
    )
    modes.add_argument(
        "--persistent",
        action="store_true",
        help="Persistent retrieval/return trajectory",
    )
    modes.add_argument(
        "--persistent-study",
        action="store_true",
        help="Profile then run the paired 100x10 study",
    )
    modes.add_argument(
        "--replay-persistent",
        metavar="RUN_ID",
        help="Verify compact persistent result by re-simulation",
    )
    parser.add_argument("--tasks", type=int, default=100)
    parser.add_argument("--seed", type=int, default=0)
    modes.add_argument("--evaluate", action="store_true")
    parser.add_argument(
        "--reverse", action="store_true", help="Internal order-isolation check"
    )
    parser.add_argument("--target", default="B00")
    parser.add_argument("--policy", choices=POLICIES, default=POLICIES[0])
    parser.add_argument("--horizon", type=int, default=600000)
    parser.add_argument("--output", default="artifacts")
    args = parser.parse_args()
    exit_code = 0
    if args.controlled:
        result = evaluate_matrix(args.output)
        output = {
            "experiment_id": result["experiment_id"],
            "summary": result["summary"],
            "analysis": result["analysis"],
        }
    elif args.persistent_study:
        result = evaluate_persistent(
            args.output, tasks=args.tasks, reverse=args.reverse
        )
        output = {
            "experiment_id": result["experiment_id"],
            "summary": result["summary"],
            "profiling": result["profiling"],
        }
    elif args.replay_persistent:
        output = replay(read_result(args.replay_persistent, args.output))
        output.pop("trace", None)
        exit_code = 0 if output["status"] == "verified" else 1
    elif args.persistent:
        result = run_trajectory(make_spec(args.seed, args.policy, tasks=args.tasks))
        path = save_result(result, args.output)
        output = {
            "artifact": str(path),
            "digests": result["digests"],
            "summary": result["summary"],
        }
    elif args.evaluate:
        result = evaluate(args.output, reverse=args.reverse)
        output = {
            "experiment_id": result["experiment_id"],
            "summary": result["summary"],
            "depth_groups": result["depth_groups"],
        }
    else:
        result = run_trial(args.target, args.policy, horizon=args.horizon)
        path = save_run(result, args.output)
        output = {
            "artifact": str(path),
            "evidence_digest": result["evidence_digest"],
            "summary": result["summary"],
        }
    print(json.dumps(output, indent=2))
    if exit_code:
        raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
