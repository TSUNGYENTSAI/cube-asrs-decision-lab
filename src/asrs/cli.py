import argparse
import json
from .domain import POLICIES
from .runner import run_trial
from .artifacts import save_run


def main():
    parser = argparse.ArgumentParser(description='Fresh single-target synthetic DES trial')
    parser.add_argument('--target', default='B00')
    parser.add_argument('--policy', choices=POLICIES, default=POLICIES[0])
    parser.add_argument('--horizon', type=int, default=600000)
    parser.add_argument('--output', default='artifacts')
    args = parser.parse_args()
    a = run_trial(args.target, args.policy, horizon=args.horizon)
    path = save_run(a, args.output)
    print(json.dumps({'artifact': str(path), 'evidence_digest': a['evidence_digest'], 'summary': a['summary']}, indent=2))


if __name__ == '__main__':
    main()
