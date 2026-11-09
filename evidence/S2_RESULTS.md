# S2 — First persistent single-robot study

Implemented research baseline · 2026-11-09 · Reviewer/owner acceptance pending.

The **20 planned trajectories completed, with 10/10 valid paired comparisons and no failures or censoring**. For the fixed scene and saved uniform workloads, Nearest has lower cumulative cycle time in all ten pairs. Emptiest uses fewer blocker relocations in all ten pairs, yet costs more simulated time. This is a fixture-conditional first result, not a general policy ranking.

## Controls and reproducibility

Current review runtime revision: `4c1645d6e5b350d888e1bc43d5b2c401ab9e01ab`; source-content digest `59362c3a58611a5d02f514ed2d2cfd55f4f6126a88dc4906e7d8a11e67a9024d`. Python 3.12.3, salabim 26.0.8. The review fix changes unexpected Domain `Rejected` from policy attribution to model attribution; explicit illegal proposals remain policy errors. Custody/capacity/pose injection tests retain reasons, stop further tasks and count interrupted/not-started requests honestly.

[Post-fix requalification mapping](s2-review-fix/verification.json) binds twenty newly identified runs to the immutable original study: same scenarios, exact requests, treatments and stop settings, with new implementation provenance. All twenty normalized metrics/state/event digests and the paired summary match the original; this is verification of the same ten replicates, not twenty additional research samples. The original source revision `67e9f04e14994364a4fef08869fcad12e2361701` and records remain in `s2/`; their historical playback is explicitly unverified under the changed source identity. No original records or digests were relabeled or overwritten.

Exact M1 grid (27 bins, 3×3 stacks, capacity four), one robot/WS, existing synthetic timing/path model. Each trajectory has 100 uniform draws with replacement over sorted bin IDs; workload seeds 0–9. Within each seed both policies share identical saved initial state and requests. Return is fixed to the source captured at task start, ending after final retract. Inventory, pose and time persist; no warm-up is discarded.

Common study stops: **13,689,000 simulation ms / 21 wall seconds**. These were chosen after the short correctness gate and profiling: 3× maximum observed seed-0 simulated time and 10× measured replay wall time (minimum 5 seconds), shared across all pairs. They are safety controls, not operating performance targets.

Current saved study ID: `03e1e9e7-ab82-48bc-b3c8-84c94fc9b044`. [Full post-fix study index](s2-review-fix/s2-studies/03e1e9e7-ab82-48bc-b3c8-84c94fc9b044.json), [per-run mapping and verification](s2-review-fix/verification.json). Twenty current compact run records and a separate short partial result are in `s2-review-fix/s2-runs/`; no full trajectory ledger or snapshots are persisted. Stop controls and original profiling are reused explicitly to preserve comparability, rather than presented as a new profile measurement.

## Observed costs

| Across ten trajectories | Nearest | Emptiest |
| --- | ---: | ---: |
| Mean cumulative cycle time per 100 tasks | 4363.7 s | 4541.5 s |
| Mean retrieval latency per task | 29.635 s | 31.020 s |
| Mean blocker relocations per 100 tasks | 118.5 | 104.7 |
| Mean task-start depth | 1.185 | 1.047 |

Paired Δ = Emptiest − Nearest: mean **177.8 s**, sample SD 74.8 s, median 160.0 s, range 102.0–362.0 s; **n=10 trajectory pairs**. Mean relative difference in the paired population's mean totals is 4.07%. This ratio is not the mean of individual percentage differences.

Each policy has 1,000 completed requests across ten seeds; those tasks are correlated within trajectories. They are not 1,000 independent replicates. No inferential significance or confidence interval is claimed.

| Seed | Nearest cycle (s) | Emptiest cycle (s) | Paired Δ (s) | Δ blockers |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 4409.0 | 4563.0 | 154.0 | -16 |
| 1 | 4373.0 | 4511.0 | 138.0 | -18 |
| 2 | 4119.0 | 4323.0 | 204.0 | -9 |
| 3 | 4566.0 | 4668.0 | 102.0 | -14 |
| 4 | 4341.0 | 4511.0 | 170.0 | -13 |
| 5 | 4442.0 | 4664.0 | 222.0 | -5 |
| 6 | 4208.0 | 4570.0 | 362.0 | -8 |
| 7 | 3982.0 | 4140.0 | 158.0 | -18 |
| 8 | 4749.0 | 4855.0 | 106.0 | -25 |
| 9 | 4448.0 | 4610.0 | 162.0 | -12 |

Time components reconcile to total cycle cost. Emptiest saves grip/release work by making fewer blocker moves, but its XY and vertical components cost more in this experiment:

| Mean component per trajectory | Nearest (s) | Emptiest (s) | Δ (s) |
| --- | ---: | ---: | ---: |
| empty_vertical | 982.6 | 1025.0 | +42.4 |
| empty_xy | 319.5 | 370.8 | +51.3 |
| grip_release | 637.0 | 609.4 | -27.6 |
| loaded_vertical | 1782.6 | 1825.0 | +42.4 |
| loaded_xy | 642.0 | 711.3 | +69.3 |

## Temporal and inventory observations

| Descriptive trajectory measure | Nearest | Emptiest |
| --- | ---: | ---: |
| First ten tasks: mean cycle (s) | 45.24 | 48.00 |
| Last ten tasks: mean cycle (s) | 43.69 | 45.93 |

Per-task records retain task-start depth, source, inventory height/free-capacity vectors, depth histograms and accessibility at task start/end. Both policies finish with nine nonempty/top-accessible stacks in every seed, while their memberships and depths can differ. This top-accessible count alone is too coarse to explain cost; task-start depth and component costs provide additional evidence. All ten fixed windows and trailing-ten trends are available in results and the UI. Early/late comparisons are descriptive within the same correlated trajectories.

## Determinism, failures and rendered evidence

- All **20/20** current review-build results reproduce normalized metrics, final state and event digests, and match the original study. The original delivery also ran reversed treatment order with matching twenty digests/paired summary; that earlier reversal check was not rerun for this one-line classification correction. Neither check adds independent research replicates.
- All **54/54** original M1 saved normalized run digests remain identical to the preserved ABC archive. B00 still completes at 55,000 / 67,000 ms.
- Python: `uv run --locked pytest -q` — **65 passed** on the classification-fix revision (existing Starlette/AnyIO deprecation warning). Includes short repeated/moved targets, WS custody, horizon boundaries, phase censorship, immutable observations, compact publication, pairing control mismatches, unavailable historical identity, digest mismatch and injected wall-stop prefix verification.
- Original delivery at head `962ee7b`: full browser suite **10 passed**, including seven M1 and three S2 workflows. Classification-fix revision: `npm test --prefix web -- s2.spec.ts` — **3 passed**, covering real WS return/cross-task playback, unverified refusal and full paired-study/saved-link restoration. These are submitter self-checks; no GitHub CI or independent reviewer execution is claimed. Actual Chromium software WebGL rendering, not concept imagery.
- `npm run build --prefix web` passed; existing shared Three.js bundle advisory remains (~519 kB). Playwright uses fresh servers on ports 8016/5176 and refuses stale server reuse.
- [Censored WS Grip result](s2-review-fix/s2-runs/4d2ba629-c6a7-4f05-ad7f-3e91bff90448.json): stops at 11,500 ms, B03 still at WS during unfinished pickup; one delivered, zero fully completed, one not started. Verified by regenerated prefix. No rollback/pretend completion.
- [Return custody screenshot](screenshots/s2-return-custody.png), [paired research/replay screenshot](screenshots/s2-study-replay.png), [browser navigation diagnostic](s2-browser-seek.json). [Live review smoke](s2-review-smoke.json) opens the preserved formal study on port 5173, verifies both recorded seed-0 policies, checks WS→Robot Grip custody, navigates to task 100 and confirms 27 grid bins / empty WS and robot at terminal, with two comparison curves and no page errors. This is a submitter smoke check, not independent Review or owner acceptance. The paired screenshot uses that formal run; the return-custody screenshot uses the separate browser correctness run. Navigation-and-capture wall time includes full-page screenshot and test inspection overhead.

Failure denominator in the formal study: 0/20 noncompleted trajectories; 0/2,000 started tasks interrupted; 0/10 excluded pairs; no artifact errors. Failure/censoring paths are proven separately by injected tests and the short partial result, not inferred from this all-success study.

## Storage and replay profiling

| Seed-0 profile | Nearest | Emptiest |
| --- | ---: | ---: |
| Headless wall seconds | 0.259 | 0.245 |
| Replay wall seconds with Python allocation tracing | 1.973 | 2.095 |
| Peak traced replay Python memory (MiB) | 34.59 | 34.62 |
| Compact result size (KiB) | 91.7 | 91.7 |
| Transient trace size (MiB) | 5.74 | 5.75 |

The memory measurement is traced Python allocations during replay, not whole-process RSS or browser GPU memory. Trace construction/serialization is part of the measured replay path. Lookup timings in the profile are backend task-boundary lookups, not user-perceived browser latency. The separate browser diagnostic includes navigation/seek/reset workflow overhead and confirms zero POSTs during local seek. These measurements support keeping traces transient and regenerating from t=0; no cache/checkpoint subsystem was added.

## Reproduce and inspect

From repository root:

```bash
uv run --locked pytest -q
npm run build --prefix web
npm test --prefix web
uv run asrs --s2-study --output artifacts
```

To open the preserved study through the usual local bridge:

```bash
mkdir -p artifacts/s2-runs artifacts/s2-studies
cp evidence/s2-review-fix/s2-runs/*.json artifacts/s2-runs/
cp evidence/s2-review-fix/s2-studies/*.json artifacts/s2-studies/
./scripts/start-review.sh
```

[Open preserved S2 study](http://localhost:5173/s2.html?study=03e1e9e7-ab82-48bc-b3c8-84c94fc9b044). Select either policy in a seed row to regenerate and verify its exact run; change tasks/layers, inspect WS return, then seek/reset without changing the compact result. A different implementation/dependency identity is explicitly shown as historical replay not verified, rather than being silently substituted.

Single trajectory / verification:

```bash
uv run asrs --s2 --seed 0 --tasks 100 --policy nearest_stack_v1
uv run asrs --replay-s2 RUN_ID
```

Historical execution requires the recorded code/dependencies to be available. This implementation verifies the currently loaded source-content identity and the availability of the recorded Git commit; it does not automatically checkout/install arbitrary historical versions. With different source/runtime identity, results remain readable and historical animation stays unverified.

## Limits and next research

The first result is conditional on a small fixed grid, uniform demand, 100-task horizon, synthetic motion and fixed return strategy. It establishes an inspectable, reproducible baseline. Next is [S2.5 #19](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/19): plan occupancy/demand/horizon sensitivity in the fixed geometry. S3 return-placement treatments follow that evidence; S4 must control occupancy/demand when varying geometry; interaction/DOE follows one-factor studies. None of those new strategies or generalized geometry has been implemented. Independent review and owner acceptance/Merge remain pending.
