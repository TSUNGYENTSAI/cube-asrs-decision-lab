# Cube-ASRS Decision Lab

A personal, clean-room lab for inspecting synthetic top-access retrieval and comparing relocation policies. Real Python/salabim trials drive a TypeScript/Three.js workspace, immutable replay and 27-target paired evaluation.

**Status:** this tree contains the complete existing A/B/C implementation from `acc2f9a1`. PR #8 brought A into `main`; PR #9 and #10 merged into intermediate implementation branches. The corrective integration PR targets `main` and preserves the existing implementation. Independent review, owner acceptance and integration merge remain separate. Tracking [#3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3) stays open. See [main integration evidence](evidence/MAIN_INTEGRATION.md).

## Start the review workspace

Requirements: Python 3.12+, uv, Node 22.12+ (validated on Python 3.12.3 / Node 24.21.0). For the corrective integration PR, use `fix/m1-abc-main-integration`; after it merges, use `main`.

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

Fixed 3×3×4 synthetic grid, 27 bins, one robot and edge WS. A trial ends at WS Release completion. Metrics describe independent retrievals; no continuous throughput, service, return/restore, multi-robot traffic, layout editor or occupancy sweep.

Original model and visual geometry; no former-employer code, confidential material, customer data or commercial CAD/performance constants. These deterministic fixture results do not establish hardware timing or a general policy ranking.
