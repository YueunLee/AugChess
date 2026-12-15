#!/usr/bin/env bash
# Stage 1 Gen0..Gen5 NNUE training entry point.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec bash "$ROOT/scripts/run_stage1_iterative_training.sh" "${1:-full}"
