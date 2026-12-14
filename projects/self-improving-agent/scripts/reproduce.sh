#!/usr/bin/env bash
# Reproduce the tests and a fresh three-cycle run without touching the committed
# evidence in runs/. Run from anywhere; the script changes into the project root.
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH=src

python3 -m pytest -q

rm -rf /tmp/sia-repro
python3 -m sia.cli run --root /tmp/sia-repro --cycles 3 --operator-approval
python3 -m sia.cli report --root /tmp/sia-repro

echo
echo "Reproduction complete."
echo "Report: /tmp/sia-repro/experiments/report.md"
echo "Audit:  /tmp/sia-repro/audit.jsonl"
