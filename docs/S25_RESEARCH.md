# S2.5 controlled sensitivity results

Native matrix: `220a500f-4e92-4abe-92b2-b1489edf26be`; digest `981399b818821ba342b9160aa63e0b163a861c1f0ea3bf8f19cf885598ed274a`.

This is the authorized five-case study from Issue #19. Geometry, timing, one robot/WS and return-to-source-at-task-start remain fixed. Reference is balanced (3 bins per stack), distinct from the uneven original S2 fixture. Seeds 0–9 share exact external draw ranks across cases and exact resolved requests within each policy pair. Occupancy estimates inventory-regime performance at fixed requests, with different per-bin coverage.

Planned trajectories: 100; eligible policy pairs: 50/50; outcomes: `{'completed': 100}`.
Creation-time deterministic replay checks: `{'verified': 100}`. Reference/H500 exact task-metric and inventory prefixes: 20/20. Historical eligibility and replay availability remain distinct.

Δ = Emptiest − Nearest. Positive values favor Nearest. Intervals are conditional 95% percentile bootstrap intervals from 20,000 whole-seed block resamples, fixed seed 20261109; all cross-case contrasts use the same sampled seed indices. Tasks are correlated diagnostics, never independent replicates.

| Case | n | Mean total Δ (s) | Mean Δ / request (s) | 95% CI / request (s) | Mean relative Δ (%) |
| --- | ---: | ---: | ---: | --- | ---: |
| O50 | 10 | +115.600 | +1.156 | +0.548 / +1.746 | +2.91 |
| Reference | 10 | +131.300 | +1.313 | +0.625 / +2.049 | +3.00 |
| O86 | 10 | +88.600 | +0.886 | +0.043 / +1.559 | +1.94 |
| Skew | 10 | +391.000 | +3.910 | +2.818 / +4.997 | +9.84 |
| H500 | 10 | +925.000 | +1.850 | +1.601 / +2.111 | +4.15 |

## Matched-seed sensitivity against shared Reference

Reference appears once. The first three contrasts use total 100-task policy effects; H500 uses per-request policy effects at 500 versus 100 requests.

| Case − Reference | n | Mean contrast (s) | 95% CI (s) | Unit |
| --- | ---: | ---: | --- | --- |
| H500 | 10 | +0.537 | -0.261 / +1.250 | per request |
| O50 | 10 | -15.700 | -104.900 / +72.800 | 100-task total |
| O86 | 10 | -42.700 | -188.000 / +75.900 | 100-task total |
| Skew | 10 | +259.700 | +121.000 / +361.500 | 100-task total |

## Horizon windows

| H500 window | n | Mean Δ / request (s) | 95% CI (s) |
| --- | ---: | ---: | --- |
| after100 | 10 | +1.984 | +1.629 / +2.359 |
| first100 | 10 | +1.313 | +0.625 / +2.049 |
| last100 | 10 | +2.592 | +1.691 / +3.439 |

## Every seed effect

| Seed | O50 Δ (s) | Reference Δ (s) | O86 Δ (s) | Skew Δ (s) | H500 Δ (s) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | +270.000 | +91.000 | +99.000 | +430.000 | +1316.000 |
| 1 | +174.000 | -35.000 | +186.000 | +254.000 | +674.000 |
| 2 | +174.000 | +358.000 | -219.000 | +93.000 | +815.000 |
| 3 | +209.000 | +229.000 | +65.000 | +658.000 | +979.000 |
| 4 | +20.000 | +28.000 | +140.000 | +468.000 | +857.000 |
| 5 | +142.000 | +168.000 | +231.000 | +376.000 | +1018.000 |
| 6 | +142.000 | +42.000 | +192.000 | +178.000 | +1158.000 |
| 7 | +86.000 | +116.000 | -10.000 | +435.000 | +1030.000 |
| 8 | -49.000 | +54.000 | +62.000 | +348.000 | +614.000 |
| 9 | -12.000 | +262.000 | +140.000 | +670.000 | +789.000 |

## Protective stops and profiling

Shared controls: `{'horizon_ms': 71316000, 'wall_seconds': 116}`. Limits are safety controls, not treatment performance targets. Common simulated horizon is three times the maximum measured case/policy duration; wall guard is ten times the maximum traced replay wall duration (minimum five seconds). Profiles use the actual case fixtures and resolved workloads before freezing controls.

| Case | Policy | Headless wall (s) | Profile traced wall (s) | Peak Python MiB |
| --- | --- | ---: | ---: | ---: |
| O50 | nearest_stack_v1 | 0.188 | 1.484 | 27.0 |
| O50 | emptiest_stack_v1 | 0.192 | 1.580 | 27.3 |
| Reference | nearest_stack_v1 | 0.253 | 2.103 | 35.9 |
| Reference | emptiest_stack_v1 | 0.248 | 2.112 | 35.1 |
| O86 | nearest_stack_v1 | 0.271 | 2.240 | 38.2 |
| O86 | emptiest_stack_v1 | 0.274 | 2.366 | 38.6 |
| Skew | nearest_stack_v1 | 0.207 | 1.722 | 29.3 |
| Skew | emptiest_stack_v1 | 0.223 | 1.924 | 31.7 |
| H500 | nearest_stack_v1 | 1.233 | 10.469 | 175.6 |
| H500 | emptiest_stack_v1 | 1.254 | 11.509 | 180.2 |

## Reproduce and inspect

Run `.venv/bin/asrs --s25 --output artifacts/s25` from the pinned implementation/dependencies. Run `.venv/bin/python scripts/report-s25.py artifacts/s25/s2-studies/<matrix-id>.json` to render measured tables without re-execution. Native results preserve all tasks, summaries, statuses, source identity and scene/workload provenance. Common draws use exact integer numerators over 2^53.

Start the existing Workbench with `ASRS_ARTIFACT_ROOT=artifacts/s25 ./scripts/start-review.sh`, then open `/?matrix=220a500f-4e92-4abe-92b2-b1489edf26be`. Select Case → Seed → Task → on-demand 3D in the same interface. A copied index without its referenced native child results is insufficient for replay; re-simulation requires the recorded source/dependency identity.

Machine-readable current evidence is in `docs/research/s25-index.json`; the full child-run bundle remains under ignored `artifacts/s25` to avoid checking large run payloads into source control.

<!-- research-review -->
## Research review: observed effects and remaining uncertainty

All five cell means favor Nearest in this fixed synthetic setup. Individual seeds still reverse the policy ranking in O50 (2/10), Reference (1/10) and O86 (2/10); Skew and H500 favor Nearest in all ten seeds. This is evidence about this scene/generator family, not a generally dominant policy. The O86 mean-effect interval is particularly close to zero (+0.043 s/request lower endpoint).

Demand is the clearest observed sensitivity. Skew increases the matched-seed policy effect relative to Reference by +2.597 s/request (conditional 95% CI +1.210 to +3.615). O50 and O86 have smaller mean policy effects than Reference, but their matched-seed contrast intervals include zero. H500's normalized gap is larger by +0.537 s/request, with CI −0.261 to +1.250. These intervals do not establish absence of occupancy/horizon effects; ten seeds in one fixed layout family leave material uncertainty. No uncorrected multiple-comparison winner selection is used.

H500's first 100 tasks exactly reproduce Reference for every seed/policy. Mean policy gap is +1.313 s/request in tasks 1–100, +1.984 in 101–500 and +2.592 in 401–500. These window means suggest evolution worth inspecting, but neither a monotonic trend nor steady-state convergence is established. The full-horizon versus Reference contrast remains uncertain.

The saved cost decomposition gives the following observed mean per-request differences (Emptiest − Nearest). XY/vertical/handling reconcile to total cycle cost; retrieval/return are an alternative decomposition and must not be added to those motion groups.

| Case | Blocker relocations / request | XY (s) | Vertical (s) | Handling (s) | Retrieval (s) | Return/retract (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| O50 | −0.230 | +0.752 | +0.864 | −0.460 | +0.475 | +0.681 |
| Reference | −0.144 | +1.085 | +0.516 | −0.288 | +1.108 | +0.205 |
| O86 | −0.015 | +0.422 | +0.494 | −0.030 | +0.746 | +0.140 |
| Skew | +0.092 | +1.460 | +2.266 | +0.184 | +3.746 | +0.164 |
| H500 | −0.114 | +1.206 | +0.872 | −0.227 | +1.571 | +0.279 |

Emptiest often relocates fewer blockers yet incurs more motion time. Under Skew, most of its additional total cost appears in retrieval, with a larger vertical component. Treatment-dependent inventory evolution is a plausible explanation; this study does not isolate a causal mechanism or a return-policy interaction. Task-start sources/depths, inventories and cost groups remain saved for targeted inspection.

## Platform evidence and next decision

The actual 100-run matrix opens in the existing Workbench. Browser inspection selected all five cases at seed 9 (100 task rows for O50/Reference/O86/Skew; 500 for H500), then replayed task 18/B30 from the saved 31-bin O86 scene. No browser page errors occurred. The same Design → Execute → Analyze → Inspect flow is preserved; no dedicated S2.5 page or separate simulation was introduced. [Actual overview](images/workbench-s25.png).

Validation: 68 backend tests, seven browser tests and production TypeScript/Vite build pass. Focused coverage includes short-case capacity/custody, exact 100/500 prefixes, mismatched provenance, paired controls, partial results, unavailable child artifacts, rejected replay, M1 and S2. The first long-prefix check correctly exposed the old default horizon's censoring; the final matrix used a profiled common horizon. H500 profiling plus execution takes about 27–30 seconds here, so browser verification allows a longer wait. The existing on-demand 3D chunk remains approximately 511 kB before gzip.

Proceed to an independent Research Review before accepting S2.5 or designing S3. If this evidence is accepted, a bounded S3 design should include both Uniform Reference and fixed-bin Skew when comparing relocation/return combinations, with shared seeds and explicit interaction contrasts. The present study cannot select a Return Strategy. If a decision instead depends on occupancy or horizon sensitivity, first run a bounded additional seed/layout study; do not launch a full factorial or multi-robot expansion automatically.

The decision-driven-poc skill helped keep the research tied to a bounded decision and enforce correctness before interpreting costs. Actual task feedback: the preflight gate caught horizon censoring, and the five-cell design produced an informative demand contrast while leaving occupancy/horizon contrasts uncertain. Suggested workflow improvement: make profiling/analysis stages and their expected wait visible during synchronous execution; no skill-file change was made.
