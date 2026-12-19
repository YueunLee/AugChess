#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS_DIR="${NNUE_TOOLS_DIR:-$ROOT/build/vendor/variant-nnue-tools}"
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
CONFIG="$ROOT/variants/augmentchess_stage0_nnue.ini"

[[ -x "$TOOLS_BIN" ]] || { echo "Stage 0 generator missing: $TOOLS_BIN" >&2; exit 1; }
[[ -x "$ENGINE_BIN" ]] || { echo "Stage 0 inference engine missing: $ENGINE_BIN" >&2; exit 1; }
python3 -m unittest discover -s "$ROOT/tests/nnue" -p 'test_stage0_*.py'
"$TOOLS_BIN" check "$CONFIG"
"$ENGINE_BIN" check "$CONFIG"
python3 "$ROOT/scripts/check_piece_type_enum.py" "$TOOLS_DIR/src/types.h" "$ROOT/engine/src/types.h"
python3 "$ROOT/tests/augmentchess/test_stage0_geometry.py" \
  --engine "$ENGINE_BIN" --compare-engine "$TOOLS_BIN" --config "$CONFIG"
echo "Stage 0 generator/runtime movement parity: PASS"
