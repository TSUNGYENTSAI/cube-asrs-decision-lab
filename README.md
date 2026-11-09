# Cube-ASRS Decision Lab

A personal lab for comparing synthetic top-access retrieval policies. Python/salabim runs the simulation; the TypeScript interface compares Nearest and Emptiest on the same ordered workload.

## Unified experiment workspace

One comparison runs **Nearest and Emptiest against the same ordered workload**, starting from identical inventory. The original blue three-column layout now puts paired results first: overall cost, two shared charts, a per-request comparison table, and the selected task's cost breakdown. The desktop workspace fits the viewport; 3D loads only when explicitly opened. [Interface scope](docs/COMPARISON_WORKSPACE.md).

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

For remote access, open `http://<server-ip>:5173` from your browser. Vite listens on all network interfaces and proxies `/api` to the local backend, so only port **5173** needs to be reachable. The backend stays on loopback. SSH forwarding of port 5173 also works.

## Run and read a comparison

1. Set the shared task count (1–100) and workload seed. Click **執行兩種策略** once; both algorithms run automatically using the existing paired S2 evaluator.
2. Read total time, mean per task, blocker relocations and completion counts side by side. The headline describes this workload only.
3. Compare both cumulative time curves and the per-task delta chart. The table pairs both algorithms for each request; it starts with the largest cost difference. Sort chronologically or filter by task/bin.
4. Select a row to compare actual start depth, source, blocker relocations and retrieval/return/movement costs. Open either policy's **本次 3D** only if needed. Replay covers just this task and stops at its end; switching policy keeps the same task.
5. Reopen using the result URL or the saved comparison ID under **重開已保存的比較**. Old `/m1.html` and `/s2.html` links redirect to the single workspace. M1 remains available through the existing API/CLI; the main UI focuses on paired persistent-task comparison.

Each task includes retrieval, delivery, return to its source and final retract. Inventory evolves between tasks. A 100-task sequence is one trajectory per policy, not 100 independent statistical replicates. Incomplete results show completion counts and cannot produce an overall winner. Historical multi-seed S2 studies can be reopened one seed at a time.

## Saved S2 results and existing CLI

Restore the included compact research records before starting the bridge to inspect the preserved study:

```bash
mkdir -p artifacts/s2-runs artifacts/s2-studies
cp evidence/s2-review-fix/s2-runs/*.json artifacts/s2-runs/
cp evidence/s2-review-fix/s2-studies/*.json artifacts/s2-studies/
```

[Open preserved study](http://localhost:5173/s2.html?study=03e1e9e7-ab82-48bc-b3c8-84c94fc9b044). Results remain readable under changed code; verified historical replay requires the recorded source/dependency identity. Details and actual commands: [S2 delivery report](evidence/S2_RESULTS.md).

```bash
uv run asrs --s2 --seed 0 --tasks 100 --policy nearest_stack_v1
uv run asrs --s2-study
uv run asrs --replay-s2 RUN_ID
```

## Checks

```bash
uv run pytest tests/test_api.py tests/test_s2_study.py -q
npm run build --prefix web
# One browser workflow: paired results, selected-task replay, saved results and viewport fit.
npm test --prefix web
```

Install Chromium once with `cd web && npx playwright install chromium` if needed. The browser check starts its own local backend and frontend and writes output under ignored `web/test-results/`.

Headless commands (repository root):

```bash
uv run asrs --target B00 --policy nearest_stack_v1
uv run asrs --target B00 --policy emptiest_stack_v1
uv run asrs --evaluate
uv run asrs --evaluate --reverse
```

- [M1 runtime handoff](docs/M1_IMPLEMENTATION_HANDOFF.md): headless usage, runtime boundaries and recorded reports.
- [A evidence](evidence/A_RESULTS.md), [B evidence](evidence/B_RESULTS.md), [C evidence](evidence/C_RESULTS.md): actual traces, tests, screenshots and comparison results.
- [Technical specification](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) and [artifact contract](docs/RUN_ARTIFACT_V1.md).
- [Dependency notices](docs/DEPENDENCIES.md); exact dependency resolutions in both lockfiles.

## Scope and provenance

Fixed 3×3×4 synthetic grid, 27 bins, one robot and edge WS. M1 independent trials end at WS Release. S2 continues with return-to-source and final retract across persistent tasks. Synthetic metrics do not establish hardware throughput. Service-time models, alternative return strategies, multiple robots, layout editing and scenario sweeps remain future research.

Original model and visual geometry; no former-employer code, confidential material, customer data or commercial CAD/performance constants. These deterministic fixture results do not establish hardware timing or a general policy ranking.
