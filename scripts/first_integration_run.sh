#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -f ".env" ]]; then
  echo "Missing .env. Fill /Users/du/Documents/coinglass-market-monitor/.env first." >&2
  exit 1
fi

if [[ ! -x ".venv/bin/python" ]]; then
  echo "Missing .venv. Create it with: python3 -m venv .venv && .venv/bin/pip install pytest" >&2
  exit 1
fi

echo "[1/3] Validate Coinalyze key"
PYTHONPATH=src .venv/bin/python scripts/validate_coinalyze.py

echo "[2/3] Run one live market analysis"
PYTHONPATH=src .venv/bin/python -m coinglass_monitor.cli run-once

echo "[3/3] If the output looks correct, start the 5-minute loop with:"
echo "PYTHONPATH=src .venv/bin/python -m coinglass_monitor.cli run-loop --interval-seconds 300"
