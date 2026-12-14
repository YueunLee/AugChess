#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS_DIR="${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools-stage1}"
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/build/fairy-stockfish-stage0-stage1-nnue/engine/src/stockfish}"
CONFIG="$ROOT/variants/augmentchess_stage1_nnue.ini"

[[ -x "$TOOLS_BIN" ]] || { echo "Stage 1 generator missing: $TOOLS_BIN" >&2; exit 1; }
[[ -x "$ENGINE_BIN" ]] || { echo "Stage 1 inference engine missing: $ENGINE_BIN" >&2; exit 1; }
python3 -m unittest discover -s "$ROOT/tests/nnue" -p 'test_stage1_*.py'
"$TOOLS_BIN" check "$CONFIG"
"$ENGINE_BIN" check "$CONFIG"
python3 "$ROOT/scripts/check_piece_type_enum.py" "$TOOLS_DIR/src/types.h" "$ROOT/engine/src/types.h"
python3 "$ROOT/tests/augmentchess/test_stage1_geometry.py" \
  --engine "$ENGINE_BIN" --compare-engine "$TOOLS_BIN" --config "$CONFIG"
echo "Stage 1 generator/runtime movement parity: PASS"
