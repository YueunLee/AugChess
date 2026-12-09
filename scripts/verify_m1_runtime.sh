#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_HEAD="f638781c68c532180a791aa61f384721e9f00d19"
TOOLS_DIR="\${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools}"
ENGINE_DIR="$ROOT/engine"
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
ENGINE_BIN="\${AUGCHESS_ENGINE_BIN:-$ENGINE_DIR/src/stockfish}"
VARIANT_CONFIG="$ROOT/variants/augmentchess_m1_nnue.ini"

[[ -x "$TOOLS_BIN" ]] || {
  echo "M1 data generator is missing: $TOOLS_BIN" >&2
  exit 1
}
[[ -x "$ENGINE_BIN" ]] || {
  echo "M1 inference engine is missing: $ENGINE_BIN" >&2
  exit 1
}
[[ -f "$ENGINE_DIR/src/types.h" ]] || {
  echo "Fairy-Stockfish source is missing. Initialize the engine submodule first." >&2
  exit 1
}

ACTUAL_TOOLS_REV="$(git -C "$TOOLS_DIR" rev-parse HEAD)"
[[ "$ACTUAL_TOOLS_REV" == "$TOOLS_HEAD" ]] || {
  echo "NNUE-tools revision mismatch: $ACTUAL_TOOLS_REV (expected $TOOLS_HEAD)" >&2
  exit 1
}
EXPECTED_ENGINE_REV="$(git -C "$ROOT" ls-tree HEAD engine | awk '{print $3}')"
ACTUAL_ENGINE_REV="$(git -C "$ENGINE_DIR" rev-parse HEAD)"
[[ -n "$EXPECTED_ENGINE_REV" && "$ACTUAL_ENGINE_REV" == "$EXPECTED_ENGINE_REV" ]] || {
  echo "Fairy-Stockfish submodule revision mismatch: $ACTUAL_ENGINE_REV (expected $EXPECTED_ENGINE_REV)" >&2
  exit 1
}

echo "[verify] Generator/runtime PieceType contract"
python3 "$ROOT/scripts/check_m1_piece_type_enum.py" \
  "$TOOLS_DIR/src/types.h" "$ENGINE_DIR/src/types.h"

echo "[verify] Load M1 config in generator and inference engine"
"$TOOLS_BIN" check "$VARIANT_CONFIG"
"$ENGINE_BIN" check "$VARIANT_CONFIG"

run_m1_perft() {
  local binary="$1" label="$2" fen="$3"
  local raw="$ROOT/build/\${label}.raw"
  local moves="$ROOT/build/\${label}.moves"
  (
    cd "$ROOT"
    {
      echo "load variants/augmentchess_m1_nnue.ini"
      echo "setoption name UCI_Variant value augmentchess-m1"
      echo "position fen $fen"
      echo "go perft 2"
      sleep 2
      echo "quit"
    } | "$binary" > "$raw" 2>&1
  )
  grep -E '^[a-h][1-8][a-h][1-8]: ' "$raw" | sort > "$moves" || {
    echo "No perft root moves captured from $label" >&2
    cat "$raw" >&2
    exit 1
  }
}

compare_book() {
  local label="$1" path="$2" count=0 fen
  while IFS= read -r fen; do
    [[ -n "$fen" ]] || continue
    run_m1_perft "$TOOLS_BIN" "generator_\${label}_\${count}" "$fen"
    run_m1_perft "$ENGINE_BIN" "runtime_\${label}_\${count}" "$fen"
    diff -u \
      "$ROOT/build/generator_\${label}_\${count}.moves" \
      "$ROOT/build/runtime_\${label}_\${count}.moves"
    count=$((count + 1))
  done < "$path"
  [[ "$count" -eq 4 ]] || {
    echo "Expected 4 EPD entries in $path, found $count" >&2
    exit 1
  }
}

echo "[verify] Train/validation perft(2) parity"
compare_book train "$ROOT/data/m1_train.epd"
compare_book validation "$ROOT/data/m1_validation.epd"

echo
echo "M1 runtime verification passed."
