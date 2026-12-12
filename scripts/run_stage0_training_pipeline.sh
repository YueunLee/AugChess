#!/usr/bin/env bash
# Backwards-compatible Stage 0 Gen0..Gen5 entrypoint.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec bash "$ROOT/scripts/run_stage0_iterative_training.sh" "${1:-full}"
