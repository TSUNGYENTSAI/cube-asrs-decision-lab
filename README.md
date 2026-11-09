# Cube-ASRS Decision Lab

A personal, clean-room lab for inspecting synthetic top-access retrieval and comparing relocation policies. Real Python/salabim trials drive a TypeScript/Three.js workspace, immutable replay and 27-target paired evaluation.

**Status:** M1 A/B/C are integrated; S2 persistent retrieval/return, compact deterministic results, the first 100-task × 10-seed study and task-aware verified replay are implemented for review. [S2 results and evidence](evidence/S2_RESULTS.md) report 20 completed trajectories /10 valid pairs. [S2 contract and roadmap](docs/S2_ARCHITECTURE_CONTRACT.md); [tracking #4](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/4), deliveries #15–#17. [Implementation PR #18](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/18) is ready for review. Next: [S2.5 controlled robustness research #19](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/19), planning only before S3/S4. Owner acceptance and Merge remain separate; M1 tracking [#3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3) stays open.

## Start the review workspace

Requirements: Python 3.12+, uv, Node 22.12+ (validated on Python 3.12.3 / Node 24.21.0). Use `main` for the integrated M1 baseline.

```bash
./scripts/start-review.sh
```

Open [localhost:5173](http://localhost:5173). This starts the local backend at port 8000 and Vite at 5173; Ctrl-C stops the backend started by this script. To run them separately, use two terminals:

```bash
uv sync --locked --extra dev --extra web
uv run uvicorn asrs.api:app --host 127.0.0.1 --port 8000
```

```bash
npm ci --prefix web
npm run dev --prefix web
```

If this repository runs on another computer, forward **5173** to your browser machine; Vite proxies `/api` to the backend on that host. Both servers bind loopback.

## Review flow

1. Choose **Top view**, set **Show layers → 1 · bottom**, then click **B00** in the real 3D scene. The target selector is also keyboard accessible. Orbit/zoom/pan and Reset camera are available.
2. Select **Nearest Stack → Run Trial**. Observe the recorded robot/gripper/blockers and WS delivery. B00 completes in **55.0 synthetic seconds**. Read decision candidates and custody on the right.
3. Use Pause / timeline / Seq arrows at Grip, RaiseLoaded and Release; Reset Replay keeps the same run. Change to **Emptiest Stack → Run Trial**: fresh world, new run, **67.0 seconds** for B00.
4. **Compare All 27 Targets** executes 54 fresh trials. Scroll the right panel to depth groups and the per-target table. Open either policy's time button to replay that exact stored run, then **Return to comparison results**.
5. Try **Random Target**; resolved ID, seed and draw index are recorded. **Select in initial scene** returns to selection without running or mutating old artifacts.
6. Import `evidence/partial-mid-raise.json` through **Open an existing artifact → Import run JSON**. Seek to 3.5 s: B03 remains on the robot, WS empty. Corrupt evidence is rejected.

For a preserved completed evaluation, unpack its real artifacts and open the index:

```bash
mkdir -p artifacts
tar -xzf evidence/evaluation54-runs.tar.gz -C artifacts
```

[Open saved evaluation](http://localhost:5173/?experiment=c36b9cd9-36dc-477b-92bc-e4e26c579399). New runs always have new IDs; normalized evidence is reproducible.

## S2 persistent research

Open [S2 workspace](http://localhost:5173/s2.html) from the M1 header. Run a trajectory or **Run paired study · 100 × 10**. Both policies share the same saved sequence per seed; inventory persists, and targets return to their source at task start. Select either policy in a seed row to verify its backend re-simulation and inspect tasks, return custody, inventory and cost trends. Digest/version mismatches are explicitly unverified and cannot animate.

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

## Verification and evidence

```bash
uv run pytest -q
npm run build --prefix web
cd web
npx playwright install chromium
npm test
```

Headless commands (repository root):

```bash
uv run asrs --target B00 --policy nearest_stack_v1
uv run asrs --target B00 --policy emptiest_stack_v1
uv run asrs --evaluate
uv run asrs --evaluate --reverse
```

- [Engineering handoff](docs/M1_IMPLEMENTATION_HANDOFF.md): checkpoints, acceptance evidence and limits.
- [A evidence](evidence/A_RESULTS.md), [B evidence](evidence/B_RESULTS.md), [C evidence](evidence/C_RESULTS.md): actual traces, tests, screenshots and comparison results.
- [Technical specification](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) and [artifact contract](docs/RUN_ARTIFACT_V1.md).
- [Dependency notices](docs/DEPENDENCIES.md); exact dependency resolutions in both lockfiles.

## Scope and provenance

Fixed 3×3×4 synthetic grid, 27 bins, one robot and edge WS. M1 independent trials end at WS Release. S2 continues with return-to-source and final retract across persistent tasks. Synthetic metrics do not establish hardware throughput. Service-time models, alternative return strategies, multiple robots, layout editing and scenario sweeps remain future research.

Original model and visual geometry; no former-employer code, confidential material, customer data or commercial CAD/performance constants. These deterministic fixture results do not establish hardware timing or a general policy ranking.
