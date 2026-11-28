#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
./build_native_large_effects_dev.sh
./run_native_action_transition_pipeline_v1_test.sh
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python test_native_state_action_transition_v1.py
./run_native_lifecycle_v1_test.sh
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python test_native_large_effects.py
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python test_native_variant_pieces.py
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python test_native_v19_base.py
