# Direct VM browser access (2026-11-09)

Owner requested direct Mac browser access without terminal commands or an SSH tunnel. Frontend is started on VM interface `0.0.0.0:5173`; backend stays on `127.0.0.1:8000` behind Vite's existing `/api` proxy.

Direct non-localhost HTTP does not expose `crypto.subtle`. Artifact verification now uses pinned `@noble/hashes` SHA-256 with identical canonical JSON and unchanged expected digests; integrity checks are retained. A browser regression disables Web Crypto explicitly and verifies real partial artifact custody. Vite is patched to 7.3.7 before network exposure; npm audit reports zero known vulnerabilities in the resolved dependencies.

Validation: production TypeScript/Vite build passed; all 7 Chromium workflows passed. Additional real-IP Chromium smoke at `http://10.88.128.10:5173` confirmed `isSecureContext=false`, `crypto.subtle` absent, saved 54-run evaluation readable, exact B00 replay reaching WS and new Run Trial successful. Mac-side routing remains dependent on the Mac being able to reach this VM's private network.

Runtime command: from `web/`, `node node_modules/vite/bin/vite.js --host 0.0.0.0 --port 5173 --strictPort`. Domain, simulation timing, policies and recorded run evidence are unchanged.
