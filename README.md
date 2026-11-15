# Cube-ASRS Decision Lab

A personal lab for comparing synthetic top-access retrieval policies. Python/salabim runs the simulation; the TypeScript interface compares policies on the same ordered workload. Persistent Tasks offers Nearest, Emptiest and seeded Random legal-stack selection; Independent Retrieval and the controlled S2.5 matrix retain the original heuristic pair.

## Unified experiment workspace

The current **Experiment Workbench MVP** has two modes in the same blue three-column interface:

- **Independent Retrieval:** choose a Bin or all 27 Targets. Each policy starts from a fresh World and finishes at workstation Release; no return or final retract.
- **Persistent Tasks:** choose 1–500 requests and 1–10 consecutive Seeds. Each policy follows the same ordered workload per Seed, including return and final retract; inventory evolves between tasks.

Both modes compare Nearest and Emptiest together; Persistent Tasks includes Random by default (optional checkbox and independent policy seed), with results first and 3D loaded only on demand. These controls are the current MVP, not the long-term Workbench boundary or a claim of completed Phase A. [Current behavior and limits](docs/COMPARISON_WORKSPACE.md).

## Start the workspace

Requirements: Python 3.12+, uv, Node 22.12+ (validated on Python 3.12.3 / Node 24.21.0).

```bash
./scripts/start-review.sh
```

Open the [ASRS Research Lab](http://localhost:5173). This starts the local backend at port 8000 and Vite at 5173; Ctrl-C stops the backend started by this script. To run them separately, use two terminals:

```bash
uv sync --locked --extra dev --extra web
uv run uvicorn asrs.api:app --host 127.0.0.1 --port 8000
```

```bash
npm ci --prefix web
npm run dev --prefix web
```

For remote access, open `http://<server-ip>:5173` from your browser. Vite listens on all network interfaces and proxies `/api` to the local backend, so only port **5173** needs to be reachable. The backend stays on loopback. Use a trusted VPN or firewall-restricted network: the proxied API has no login protection and must not be exposed directly to the public Internet. SSH forwarding of port 5173 also works.

## Run and read a comparison

1. Choose **Experiment Mode**. Select the M1 Target / all Targets, or configure persistent Task count, starting Seed and Seed count. Click **執行三種策略** (Persistent with Random) or **執行兩種策略** once.
2. For independent retrievals, compare fixed Target costs and paired differences. For multiple Seeds, start with **Study Overview**, read valid trajectory pairs, mean difference and cross-Seed SD, then open a **Selected Trajectory**. With fewer than two valid pairs, SD is unavailable.
3. Select a Target / Task to inspect actual depth, stack, relocations and cost breakdown. Persistent Task differences are diagnostic: the Worlds and robot positions may already differ. The whole trajectory is the main paired result. Reading starts in request order; largest-gap sorting is optional.
4. Open **本次 3D** under either policy. Replay ends at that case's recorded boundary and labels interrupted stops explicitly. Switching policy keeps the same selected case. Unverified replay is blocked while saved costs remain readable.
5. Under **保存 / 重開實驗設計**, save an unexecuted local draft, reload a copy for edits, or open its original execution. Each execution saves a detached configuration snapshot and a result reference; this is minimal local definition storage, not complete revision management.
6. Current saved-result references: `?retrieval=` for independent target results, `?targets=` for all-target evaluation, and `?comparison=` for persistent-task studies. Obsolete URLs, page redirects and archived data are removed; no migration or compatibility layer is provided.

Random uses its own nonnegative policy seed, independently of the workload seed. Reopening saved results retains that seed. The cumulative chart and task/replay panels show all selected policies; the task difference chart remains explicitly Emptiest − Nearest. Random − Nearest has its own eligibility and cross-seed statistics, so a missing Random result does not erase the original heuristic pair or become zero cost.

A 100-task sequence is one trajectory per policy, not 100 independent statistical replicates. Incomplete results retain failure reasons and cannot produce an overall winner. M1 and S2 keep separate native formats and lifecycle semantics; Tasks=1 is not M1.

## Existing CLI

```bash
uv run asrs --s2 --seed 0 --tasks 100 --policy nearest_stack_v1
uv run asrs --s2-study
uv run asrs --replay-s2 RUN_ID
```

## Relocation environment and randomized scenarios

The model-agnostic destination interface runs 100 persistent tasks with either
existing baseline and independently seeded inventory/demand. It exposes immutable
current physical context, legal actions and raw time/lifecycle data. Neural
observations, reward design and PPO remain future owner-led research.

```bash
uv run --locked python scripts/check-environment.py
```

This executes fixed-fixture Gate A before randomized Gate B and writes exact
inputs, action-replay episodes, paired results and step profiles under
`artifacts/rl-environment/`. See the [API, scenario contract and measured evidence](docs/RL_ENVIRONMENT.md).

## Checks

```bash
uv run pytest tests/test_api.py tests/test_s2_study.py -q
npm run build --prefix web
# Focused browser checks: both modes, saved designs, partial results, replay and viewport fit.
npm test --prefix web
```

Install Chromium once with `cd web && npx playwright install chromium` if needed. The browser checks start their own local backend and frontend and write output under ignored `web/test-results/`.

Headless commands (repository root):

```bash
uv run asrs --target B00 --policy nearest_stack_v1
uv run asrs --target B00 --policy emptiest_stack_v1
uv run asrs --evaluate
uv run asrs --evaluate --reverse
```

- [M1 runtime handoff](docs/M1_IMPLEMENTATION_HANDOFF.md): headless usage, runtime boundaries and current checks.
- [Technical specification](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) and [artifact contract](docs/RUN_ARTIFACT_V1.md).
- [Dependency notices](docs/DEPENDENCIES.md); exact dependency resolutions in both lockfiles.

## Scope and provenance

Fixed 3×3×4 synthetic grid, 27 bins, one robot and edge WS. M1 independent trials end at WS Release. S2 continues with return-to-source and final retract across persistent tasks. Synthetic metrics do not establish hardware throughput. Service-time models, alternative return strategies, multiple robots, layout editing and scenario sweeps remain future research.

Original model and visual geometry; no former-employer code, confidential material, customer data or commercial CAD/performance constants. These deterministic fixture results do not establish hardware timing or a general policy ranking.

## Controlled S2.5 study

The existing Workbench offers O50 / Reference / O86 / Skew / H500 and a five-case matrix. Case choices resolve balanced 18/27/31-bin fixtures, uniform or fixed-bin 80% hotspot demand, and 100/500-task horizons. The original S2 fixture remains a separate option. Matrix runs reuse the paired S2 evaluator with explicit saved scenarios, resolved workloads and a comparison plan; no separate simulation or experiment page is introduced.

Run the approved 100-trajectory matrix with `.venv/bin/asrs --s25 --output artifacts/s25`. Each case/seed shares the same 500 random draws, stored exactly as integer numerators over 2^53, with policy-independent resolved requests. Seed-block bootstrap uses 20,000 common resamples (seed 20261109); H500 sensitivity uses per-request cost. The matrix verifies every run by deterministic replay and checks all 20 Reference/H500 task-100 prefixes. Open `/?matrix=<experiment_id>` with the API artifact root pointing at that output directory. Native child runs and indices must travel together; replay also requires the recorded source/dependency identity.

Use original implementations and synthetic scenarios, or appropriately licensed public sources. Never import former-employer code, documents, configurations, diagrams, customer data or proprietary algorithms, including into this private repository.

## Research beyond M1

The project has a longer-term **experiment-first** direction; M1 is a deliberately bounded ASRS study, not a general experiment engine. The following are research planning documents and **do not alter M1 scope or acceptance**:

- [Optimization Research Catalog](docs/research/OPTIMIZATION_RESEARCH_CATALOG.md) — 24 proposed optimization questions across inventory/relocation, orders/tasks, multi-robot coordination, resources and joint policies; staged dependencies and S2 long-horizon study hypothesis.
- [Experiment-first Platform Principles](docs/research/EXPERIMENT_FIRST_PLATFORM_PRINCIPLES.md) — stable ownership/evidence boundaries and three targeted extensibility-review questions; future domain capabilities require separate approval.
Current controlled evidence and review: [S2.5 research](docs/S25_RESEARCH.md).
