# Independent retrieval artifact

`asrs-independent-run-v1` is one JSON document: manifest, ordered records, intervals, summary, normalized evidence digest and whole-artifact digest. Every physical wait is a salabim explicit-yield hold in integer simulation milliseconds. Domain is the only custody writer. `src/asrs/experiments/artifacts.py` validates; `src/asrs/storage.py` publishes by atomic exclusive hard link; published run IDs cannot be overwritten.

Manifest contains full config, initial config SHA256, original target/source/depth, stop conditions, dependency versions and optional resolved RNG provenance. Initial config includes all ordered bin memberships, positions, model and timing. The artifact records Python and salabim versions; no source files or Git state are scanned.

Records are zero-based contiguous seq, nondecreasing t, run ID, cause seq, pre/post revision, full committed snapshot and its SHA256. Phase start/complete, decisions/rejections, claims and terminal boundaries are explicit. `snapshot.active` remains set on interrupted phases; membership is the last committed truth, while visual interpolation uses the interval.

Intervals contain operation/phase IDs, typed purpose, bin/source/destination, planned start/due, actual completion/end sequence (null when unfinished), start sequence, robot XY and gripper Z endpoints, attached bin ID and cargo center endpoints. Renderer uses these endpoints only. `Grip` completion switches custody; `Release` completion switches it again. Blocker retract releases its lock; WS Release clears all remaining locks and ends the run without retract.

Replay selects the last record at t (or the explicit seq for stepping), then linearly interpolates only its active interval, clamped to summary.stop_t. Cargo center = recorded gripper pose minus 0.5 on Z. Other bins use membership order and fixed bin pitch. Never interpolate logical membership or finish a planned interval beyond a stop.

Metric components sum completed intervals and carry completion-record references. Partial XY is separate. Completion time is null for every unsuccessful run. Normalized digest excludes only invocation identity, dependency diagnostics and wall compute time. Artifact digest covers the complete payload excluding itself. Hashes use SHA256 over sorted-key compact JSON (ASCII); they detect accidental corruption, not malicious signatures.

Current checks generate successful, censored and infeasible fixtures directly from the runner. CLI: `uv sync --extra dev --extra web`, `uv run pytest -q`, `uv run asrs --target B00 --policy nearest_stack_v1`. Runtime artifacts go under ignored `artifacts/runs/`. HTTP and evaluation must call `run_trial`; no alternate execution or metric calculation.
