#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

PORT="${PORT:-8000}"

if command -v uv >/dev/null 2>&1; then
  echo "Starting MYNDREX OpsPilot ERP & Cited AI Control Plane on http://127.0.0.1:${PORT} ..."
  exec uv run --python 3.12 uvicorn src.main:app --host 127.0.0.1 --port "${PORT}"
else
  if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    .venv/bin/pip install -q fastapi uvicorn pydantic httpx pytest
  fi
  echo "Starting MYNDREX OpsPilot ERP & Cited AI Control Plane on http://127.0.0.1:${PORT} ..."
  exec .venv/bin/uvicorn src.main:app --host 127.0.0.1 --port "${PORT}"
fi
