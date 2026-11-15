"""Render the saved native matrix; never rerun or alter research observations."""
import argparse
from collections import Counter
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('matrix', type=Path)
parser.add_argument('--output', type=Path, default=Path('docs/S25_RESEARCH.md'))
args = parser.parse_args()
from asrs.s2_study import read_study
m = read_study(args.matrix.stem, args.matrix.parent.parent)
a = m['analysis']
def seconds(v): return f'{v/1000:+.3f}' if v is not None else 'unavailable'
def interval(v): return ' / '.join(seconds(x) for x in v) if v else 'insufficient n'
lines = ['# S2.5 controlled sensitivity results', '',
         f"Native matrix: `{m['experiment_id']}`; digest `{m['artifact_digest']}`.", '',
         'This is the authorized five-case study from Issue #19. Geometry, timing, one robot/WS and return-to-source-at-task-start remain fixed. Reference is balanced (3 bins per stack), distinct from the uneven original S2 fixture. Seeds 0–9 share exact external draw ranks across cases and exact resolved requests within each policy pair. Occupancy estimates inventory-regime performance at fixed requests, with different per-bin coverage.', '',
         f"Planned trajectories: {m['summary']['planned_trajectories']}; eligible policy pairs: {m['summary']['valid_pairs']}/50; outcomes: `{m['summary']['outcomes']}`.",
         f"Creation-time deterministic replay checks: `{dict(Counter(v['status'] for v in a['verification']))}`. Reference/H500 exact task-metric and inventory prefixes: {sum(p['metrics_inventory_match'] for p in a['prefix_checks'])}/{len(a['prefix_checks'])}. Historical eligibility and replay availability remain distinct.", '',
         'Δ = Emptiest − Nearest. Positive values favor Nearest. Intervals are conditional 95% percentile bootstrap intervals from 20,000 whole-seed block resamples, fixed seed 20261109; all cross-case contrasts use the same sampled seed indices. Tasks are correlated diagnostics, never independent replicates.', '',
         '| Case | n | Mean total Δ (s) | Mean Δ / request (s) | 95% CI / request (s) | Mean relative Δ (%) |',
         '| --- | ---: | ---: | ---: | --- | ---: |']
for c in m['plan']['cases']:
    v=a['effects_ms'][c]
    p=a['per_request_ms'][c]
    lines.append(f"| {c} | {v['n']} | {seconds(v['mean'])} | {seconds(p['mean'])} | {interval(p['ci95'])} | {a['relative_percent'][c]['mean']:+.2f} |")
lines += ['', '## Matched-seed sensitivity against shared Reference', '',
          'Reference appears once. The first three contrasts use total 100-task policy effects; H500 uses per-request policy effects at 500 versus 100 requests.', '',
          '| Case − Reference | n | Mean contrast (s) | 95% CI (s) | Unit |', '| --- | ---: | ---: | --- | --- |']
for c,v in a['sensitivity'].items():
    lines.append(f"| {c} | {v['n']} | {seconds(v['mean'])} | {interval(v['ci95'])} | {'per request' if c=='H500' else '100-task total'} |")
lines += ['', '## Horizon windows', '', '| H500 window | n | Mean Δ / request (s) | 95% CI (s) |', '| --- | ---: | ---: | --- |']
for w,v in a['windows_per_request_ms']['H500'].items():
    lines.append(f"| {w} | {v['n']} | {seconds(v['mean'])} | {interval(v['ci95'])} |")
lines += ['', '## Every seed effect', '', '| Seed | O50 Δ (s) | Reference Δ (s) | O86 Δ (s) | Skew Δ (s) | H500 Δ (s) |', '| ---: | ---: | ---: | ---: | ---: | ---: |']
for seed in m['plan']['seeds']:
    values = [next(p['delta_ms'] for p in e['study']['pairs'] if p['seed']==seed) for e in m['studies']]
    lines.append('| '+str(seed)+' | '+' | '.join(seconds(v) for v in values)+' |')
lines += ['', '## Protective stops and profiling', '', f"Shared controls: `{m['stops']}`. Limits are safety controls, not treatment performance targets. Common simulated horizon is three times the maximum measured case/policy duration; wall guard is ten times the maximum traced replay wall duration (minimum five seconds). Profiles use the actual case fixtures and resolved workloads before freezing controls.", '',
          '| Case | Policy | Headless wall (s) | Profile traced wall (s) | Peak Python MiB |', '| --- | --- | ---: | ---: | ---: |']
for e in m['studies']:
    for p in e['study']['profiling']['measurements']:
        lines.append(f"| {e['case_id']} | {p['policy']} | {p['headless_wall_seconds']:.3f} | {p['replay_wall_seconds']:.3f} | {p['replay_peak_python_bytes']/2**20:.1f} |")
lines += ['', '## Reproduce and inspect', '',
          'Run `.venv/bin/asrs --s25 --output artifacts/s25` from the pinned implementation/dependencies. Run `.venv/bin/python scripts/report-s25.py artifacts/s25/s2-studies/<matrix-id>.json` to render measured tables without re-execution. Native results preserve all tasks, summaries, statuses, source identity and scene/workload provenance. Common draws use exact integer numerators over 2^53.', '',
          'Start the existing Workbench with `ASRS_ARTIFACT_ROOT=artifacts/s25 ./scripts/start-review.sh`, then open `/?matrix='+m['experiment_id']+'`. Select Case → Seed → Task → on-demand 3D in the same interface. A copied index without its referenced native child results is insufficient for replay; re-simulation requires the recorded source/dependency identity.', '',
          'Machine-readable current evidence is in `docs/research/s25-index.json`; the full child-run bundle remains under ignored `artifacts/s25` to avoid checking large run payloads into source control.', '']
review = args.output.read_text().split('<!-- research-review -->',1)[1] if args.output.exists() and '<!-- research-review -->' in args.output.read_text() else ''
args.output.write_text('\n'.join(lines)+('\n<!-- research-review -->'+review if review else ''))
evidence=args.output.parent/'research'/'s25-index.json'
evidence.parent.mkdir(exist_ok=True)
evidence.write_text(json.dumps(m,sort_keys=True,separators=(',',':'))+'\n')
