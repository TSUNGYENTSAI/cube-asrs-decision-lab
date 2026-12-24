#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync --locked --extra dev --extra web --extra neural
npm ci --prefix web
uv run --no-sync uvicorn asrs.interfaces.api:app --host 127.0.0.1 --port 8000 &
backend_pid=$!
trap 'kill "$backend_pid" 2>/dev/null || true' EXIT INT TERM
npm run dev --prefix web -- --strictPort
