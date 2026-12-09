#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
DATA_DIR="$ROOT/training_data/m1"
THREADS="${THREADS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 8)}"
DEPTH="${DEPTH:-8}"
TRAIN_COUNT="${TRAIN_COUNT:-100000000}"
VAL_COUNT="${VAL_COUNT:-5000000}"

[[ -x "$TOOLS_BIN" ]] || {
  echo "Generator missing. Run bash scripts/setup_m1_nnue.sh first." >&2
  exit 1
}
[[ -f "$ROOT/data/m1_train.epd" && -f "$ROOT/data/m1_validation.epd" ]] || {
  echo "M1 opening book files are missing." >&2
  exit 1
}
mkdir -p "$DATA_DIR"

# Relative UCI paths avoid tokenization issues if the repository's absolute
# path contains spaces (for example under a Windows user directory).
cd "$ROOT"

generate_one() {
  local label="$1" count="$2" seed="$3" book="$4" output="$5"
  echo "[data] $label: count=$count depth=$DEPTH seed=$seed"
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "setoption name Threads value $THREADS"
    echo "setoption name Use NNUE value false"
    echo "setoption name PruneAtShallowDepth value false"
    echo "generate_training_data set_recommended_uci_options depth $DEPTH count $count book $book random_move_min_ply 1 random_move_max_ply 32 random_move_count 8 random_multi_pv 4 random_multi_pv_diff 100 write_min_ply 5 write_max_ply 200 eval_limit 10000 seed $seed output_file_name $output"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$DATA_DIR/generate_$label.log"

  [[ -s "$ROOT/$output.bin" ]] || {
    echo "Expected generated file not found: $ROOT/$output.bin" >&2
    exit 1
  }
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "validate_training_data $output.bin"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$DATA_DIR/validate_$label.log"
}

generate_one train "$TRAIN_COUNT" "m1-train-20261209" \
  data/m1_train.epd "training_data/m1/train"
generate_one validation "$VAL_COUNT" "m1-validation-20261209" \
  data/m1_validation.epd "training_data/m1/validation"

TOOLS_DIR="${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
AUGCHESS_COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
ENGINE_BASE_COMMIT="$(git -C "$ROOT/engine" rev-parse HEAD)"
TOOLS_COMMIT="$(git -C "$TOOLS_DIR" rev-parse HEAD)"
TRAINER_COMMIT="$(git -C "$TRAINER_DIR" rev-parse HEAD)"
COMPILER_ID="unknown"
if [[ -f "$ROOT/build/m1-compiler.txt" ]]; then
  COMPILER_ID="$(tr '\n' ' ' < "$ROOT/build/m1-compiler.txt" | sed 's/[[:space:]]*$//')"
fi
sha256sum "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin" > "$DATA_DIR/dataset.sha256"

cat > "$DATA_DIR/manifest.txt" <<EOF
variant=augmentchess-m1
augchess_commit=$AUGCHESS_COMMIT
engine_submodule_base=$ENGINE_BASE_COMMIT
nnue_tools_commit=$TOOLS_COMMIT
nnue_trainer_commit=$TRAINER_COMMIT
compiler=$COMPILER_ID
piece_types=18
piece_count_max=36
board=8x8
data_size_bits=512
train_count_requested=$TRAIN_COUNT
validation_count_requested=$VAL_COUNT
depth=$DEPTH
threads=$THREADS
train_book=data/m1_train.epd
validation_book=data/m1_validation.epd
EOF

echo "M1 packed data generated and validated:"
ls -lh "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin"
