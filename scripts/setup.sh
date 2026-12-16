#!/usr/bin/env bash
# setup.sh – One-command setup for XAI Audit Ledger
# Usage: ./setup.sh [--no-docker]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== XAI Audit Ledger – Setup ==="

# ── 1. Copy .env if not present ───────────────────────────────────────────────
if [ ! -f .env ]; then
  cp .env.example .env
  echo "[setup] Created .env from .env.example"
else
  echo "[setup] .env already exists, skipping copy"
fi

# ── 2. Python backend dependencies ───────────────────────────────────────────
echo "[setup] Installing Python dependencies..."
if command -v python3 &>/dev/null; then
  python3 -m pip install --quiet --upgrade pip
  python3 -m pip install --quiet -r backend/requirements.txt
  echo "[setup] Python dependencies installed."
else
  echo "[WARN] python3 not found. Skipping Python setup."
fi

# ── 3. Node.js / Hardhat dependencies ─────────────────────────────────────────
echo "[setup] Installing Node.js dependencies for contracts..."
if command -v npm &>/dev/null; then
  (cd contracts && npm ci --silent)
  echo "[setup] Node.js dependencies installed."
  echo "[setup] Compiling Solidity contracts..."
  (cd contracts && npx hardhat compile --quiet)
  echo "[setup] Contracts compiled."
else
  echo "[WARN] npm not found. Skipping Hardhat setup."
fi

# ── 4. Docker Compose (optional) ──────────────────────────────────────────────
if [[ "${1:-}" != "--no-docker" ]]; then
  if command -v docker &>/dev/null && docker compose version &>/dev/null 2>&1; then
    echo "[setup] Starting services with Docker Compose..."
    docker compose up -d --build
    echo "[setup] Services started."
    echo ""
    echo "  API:        http://localhost:8000"
    echo "  API docs:   http://localhost:8000/docs"
    echo "  IPFS API:   http://localhost:5001"
    echo "  IPFS GW:    http://localhost:8080"
    echo "  Ethereum:   http://localhost:8545"
  else
    echo "[WARN] Docker not found. Run manually:"
    echo "  uvicorn backend.main:app --reload"
  fi
fi

echo ""
echo "=== Setup complete ==="
echo ""
echo "Run tests:  pytest"
echo "Run API:    uvicorn backend.main:app --reload"
echo "Benchmarks: python scripts/benchmark.py"
echo "Adversarial: python scripts/adversarial_tests.py"
