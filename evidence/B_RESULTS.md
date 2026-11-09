# B runtime evidence

Base: A `f6c57e0`; reviewed UX baseline `b6d3bdb` (merged PR #2).

- `uv run pytest -q`: 30 passed (28 domain + 2 bridge integration tests).
- `npm run build --prefix web`: TypeScript and Vite build passed. Three.js bundle emits an advisory >500 kB warning.
- `npm test --prefix web`: Chromium 141 / Playwright 1.56.1, four browser workflows passed.

Browser checks: all 27 real ray picks in Top view with cutaway, orbit-drag suppression, B00 Nearest/Emptiest actual HTTP runs, pre/mid/post Grip/Raise/Release projections, dock arrival vs WS Release, one cargo mesh, no POST during replay, unchanged digest after setup edits, seeded provenance, visible busy errors, partial stop at 3500 ms and rejection of corrupt/unsupported data.

The first browser run found an occluded top bin in the oblique view. Added Top view and limited selection pinning to replay; all 27 initial bins then passed real ray picking. This is a runtime observation, not a concept-image check.

A small artifact-store correction in this checkpoint wraps directory/tempfile creation failures as `ArtifactError`, verified by an HTTP write-failure test. Domain/policy/timing remain A-owned.

## Actual screenshots and trace references

- `screenshots/nearest_stack_v1-ws.png`: B00, t=55000, terminal seq=84; WS=B00, cargo empty.
- `screenshots/emptiest_stack_v1-ws.png`: B00, t=67000, terminal seq=96; WS=B00, cargo empty.
- `screenshots/partial-mid-raise.png`: imported checked-in `partial-mid-raise.json`, t=3500; cargo=B03, WS empty, gripper z=4.5.

B00 run IDs are visible in the screenshots. Persistent runtime JSON is under ignored `artifacts/runs/`; readable matching timing/custody ledgers are in `A_RESULTS.md`. Browser evidence uses software WebGL, not hardware performance testing.

No full C7/C9 comparison acceptance is claimed at B. Final owner/ChatGPT review remains pending.
