#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install -r requirements.txt
echo "Starting AEGIS on http://127.0.0.1:8000"
echo "Synthetic sample data only. No hardware required."
python3 -m backend
