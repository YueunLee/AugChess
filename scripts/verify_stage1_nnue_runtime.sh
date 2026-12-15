#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="${NNUE_TOOLS_DIR:-${STAGE1_NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools-stage1}}"
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
ENGINE_ROOT="${STAGE1_NNUE_ENGINE_BUILD_DIR:-$ROOT/build/fairy-stockfish-stage0-stage1-nnue}/engine"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ENGINE_ROOT/src/stockfish}"
CONFIG="$ROOT/variants/augmentchess_stage1_nnue.ini"
STAGE0_CONFIG="$ROOT/variants/augmentchess_stage0_nnue.ini"

[[ -x "$TOOLS_BIN" ]] || { echo "Stage 1 generator missing: $TOOLS_BIN" >&2; exit 1; }
[[ -x "$ENGINE_BIN" ]] || { echo "Stage 1 inference engine missing: $ENGINE_BIN" >&2; exit 1; }

python3 -m unittest discover -s "$ROOT/tests/nnue" -p 'test_stage1_nnue.py' -v
"$TOOLS_BIN" check "$CONFIG"
"$ENGINE_BIN" check "$CONFIG"
python3 "$ROOT/scripts/check_piece_type_enum.py" "$TOOLS_DIR/src/types.h" "$ENGINE_ROOT/src/types.h"

AUGCHESS_ENGINE="$TOOLS_BIN" AUGCHESS_STAGE1_CONFIG="$CONFIG" \
  python3 -m unittest discover -s "$ROOT/tests/augmentchess" -p 'test_stage1_engine.py' -v
AUGCHESS_ENGINE="$ENGINE_BIN" AUGCHESS_STAGE1_CONFIG="$CONFIG" \
  python3 -m unittest discover -s "$ROOT/tests/augmentchess" -p 'test_stage1_engine.py' -v

python3 "$ROOT/tests/augmentchess/test_stage0_geometry.py" \
  --engine "$ENGINE_BIN" --compare-engine "$TOOLS_BIN" --config "$STAGE0_CONFIG"
echo "Stage 1 NNUE generator/runtime movement parity: PASS"
