import argparse
import json
from .domain import POLICIES
from .runner import run_trial
from .artifacts import save_run


def main():
    parser = argparse.ArgumentParser(description='Fresh single-target synthetic DES trial')
    parser.add_argument('--s25', action='store_true', help='Execute resolved five-case sensitivity matrix and verify all runs')
    parser.add_argument('--s2', action='store_true', help='Persistent retrieval/return trajectory')
    parser.add_argument('--s2-study', action='store_true', help='Profile then run the paired 100x10 study')
    parser.add_argument('--replay-s2', metavar='RUN_ID', help='Verify compact S2 result by re-simulation')
    parser.add_argument('--tasks', type=int, default=100)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--evaluate', action='store_true')
    parser.add_argument('--reverse', action='store_true', help='Internal order-isolation check')
    parser.add_argument('--target', default='B00')
    parser.add_argument('--policy', choices=POLICIES, default=POLICIES[0])
    parser.add_argument('--horizon', type=int, default=600000)
    parser.add_argument('--output', default='artifacts')
    args = parser.parse_args()
    if args.s25:
        from .s2_study import evaluate_matrix
        e = evaluate_matrix(args.output)
        print(json.dumps({'experiment_id':e['experiment_id'], 'summary':e['summary'], 'analysis':e['analysis']}, indent=2))
        return
    if args.s2_study:
        from .s2_study import evaluate_s2
        e = evaluate_s2(args.output, tasks=args.tasks, reverse=args.reverse)
        print(json.dumps({'experiment_id': e['experiment_id'], 'summary': e['summary'], 'profiling': e['profiling']}, indent=2))
        return
    if args.replay_s2:
        from .s2 import read_result, replay
        verification = replay(read_result(args.replay_s2, args.output))
        verification.pop('trace', None)
        print(json.dumps(verification, indent=2))
        if verification['status'] != 'verified':
            raise SystemExit(1)
        return
    if args.s2:
        from .s2 import make_spec, run_trajectory, save_result
        a = run_trajectory(make_spec(args.seed, args.policy, tasks=args.tasks))
        path = save_result(a, args.output)
        print(json.dumps({'artifact': str(path), 'digests': a['digests'], 'summary': a['summary']}, indent=2))
        return
    if args.evaluate:
        from .evaluation import evaluate
        e=evaluate(args.output, reverse=args.reverse)
        print(json.dumps({'experiment_id':e['experiment_id'],'summary':e['summary'],'depth_groups':e['depth_groups']},indent=2))
        return
    a = run_trial(args.target, args.policy, horizon=args.horizon)
    path = save_run(a, args.output)
    print(json.dumps({'artifact': str(path), 'evidence_digest': a['evidence_digest'], 'summary': a['summary']}, indent=2))


if __name__ == '__main__':
    main()
