# A/B/C integration into main — verification

## Git integration contract

The corrective PR targets `main`. It brings the existing complete A/B/C delivery into the default branch; it does not redevelop or refactor A/B/C.

| Role | Commit |
| --- | --- |
| Base main (A already present) | `890a6fed0592abe301715ede7e3e4a13bd44867a` |
| Existing complete A/B/C source | `acc2f9a1dc412f89b4db6cadc3984e0449273c2e` |
| Main-based integration merge | `1e8721a3fd409a06c0d22d8f6f59ed7e9411fe76` |

The integration merge has both the base-main and complete-delivery histories as ancestors. Its entire tree is identical to the complete source: Git tree `41bab3cab72514eb666ae241b778704eedc0b5bd`. Subsequent changes in this PR only correct delivery status/docs and add fresh integration evidence. Runtime, tests, dependency locks and launch scripts remain byte-for-byte equal to `acc2f9a1`, including direct-HTTP artifact hashing, Vite 7.3.7 and 40% label opacity.

Checks (all exited 0):

```bash
git merge-base --is-ancestor 890a6fed0592abe301715ede7e3e4a13bd44867a HEAD
git merge-base --is-ancestor acc2f9a1dc412f89b4db6cadc3984e0449273c2e HEAD
git diff --exit-code acc2f9a1 -- src tests web scripts pyproject.toml uv.lock
```

The previous GitHub PR merge targets were #8 → main, #9 → A branch, #10 → B branch. Their MERGED states alone did not prove B/C were in main. The new PR's merge base is latest main; reviewer verification must inspect its resulting tree. No GitHub PR was merged automatically.

## Re-run validation

Python and Node dependencies were installed from this integration tree's locks. Previous review processes were stopped; Chromium's web servers were started fresh from this checkout, rather than reusing earlier application processes.

| Command | Actual result |
| --- | --- |
| `uv sync --locked --extra dev --extra web` | Passed |
| `npm ci --prefix web` | Passed; npm audit reported zero known vulnerabilities |
| `uv run --locked pytest -q` | 43 passed |
| `npm run build --prefix web` | TypeScript/Vite production build passed |
| `npm test --prefix web` | 7 Chromium workflows passed |
| `git diff --check` | Passed |

Coverage includes Domain/DES invariants, exact B00 times/policy destinations, custody and partial truth, bridge/headless equivalence, 54 fresh attempted slots, reverse/repeated evaluation isolation, mismatched/failed/unavailable artifact accounting, all 27 real mesh picks, immutable replay, Results → exact run → Replay and SHA-256 checks without secure-context Web Crypto.

Existing nonblocking warnings remain: Vite bundle size (~533 kB /137 kB gzip), Starlette TestClient's upstream AnyIO deprecation, and npm's esbuild install-script notice. These are not failed tests. Browser evidence uses software WebGL; manual UX/owner acceptance remains separate.

## Direct VM browser verification

Fresh integration backend listens at `127.0.0.1:8000`, and Vite at `0.0.0.0:5173` proxies its `/api` requests. Actual Chromium requests used `http://10.88.128.10:5173/`.

| Actual action | Result |
| --- | --- |
| B00 / Nearest / Run → seek terminal | 55000 ms; WS=B00, robot empty |
| B00 / Emptiest / Run → seek terminal | 67000 ms; WS=B00, robot empty |
| Compare All | 54 slots / 27 valid pairs |
| B00 Nearest result row → exact replay | `28b55f29-1f1a-4846-bdea-683167c39d2a`; WS=B00 |
| Browser page errors | None |

Actual run IDs and normalized digests: [main-integration-smoke.json](main-integration-smoke.json). Actual screenshot: [main-integration-review.png](screenshots/main-integration-review.png). Existing complete portable run evidence remains in `evaluation54-runs.tar.gz`; no prior evidence was replaced.

## Review and merge boundary

Use `fix/m1-abc-main-integration` while reviewing this PR, and `main` after owner-authorized merge. Start command remains `./scripts/start-review.sh`; direct VM browser review is currently available without an SSH tunnel at the IP above. This PR does not merge unrelated research PR #11, start refactoring, or declare M1 accepted. Tracking #3 remains the owner-acceptance boundary.
