#!/usr/bin/env bash
# Start VaniSTU server in deterministic replay mode
set -e

PORT=${PORT:-8000}
HOST=${HOST:-127.0.0.1}

echo "=========================================================="
echo "Starting VaniSTU Duplex Server (Replay Mode)"
echo "URL: http://${HOST}:${PORT}"
echo "=========================================================="

python -m uvicorn src.server.app:app --host "${HOST}" --port "${PORT}"
