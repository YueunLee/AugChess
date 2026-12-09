#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
M1_DATA_DIR="${M1_DATA_DIR:-training_data/m1}"
[[ "$M1_DATA_DIR" != /* && "$M1_DATA_DIR" != *[[:space:]]* ]] || {
  echo "M1_DATA_DIR must be a repository-relative path without whitespace." >&2
  exit 1
}
DATA_DIR="$ROOT/$M1_DATA_DIR"
THREADS="${THREADS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 8)}"
DEPTH="${DEPTH:-8}"
TRAIN_COUNT="${TRAIN_COUNT:-100000000}"
VAL_COUNT="${VAL_COUNT:-5000000}"
DATASET_SEED_TAG="${DATASET_SEED_TAG:-m1-outcome-$(date +%Y%m%d-%H%M%S)}"
SEARCH_USE_NNUE="${SEARCH_USE_NNUE:-false}"
SEARCH_EVAL_FILE="${SEARCH_EVAL_FILE:-$M1_DATA_DIR/augmentchess-m1.nnue}"
WRITE_MAX_PLY="${WRITE_MAX_PLY:-400}"
EVAL_LIMIT="${EVAL_LIMIT:-10000}"
KEEP_DRAWS="${KEEP_DRAWS:-1}"
ADJUDICATE_DRAWS_BY_SCORE="${ADJUDICATE_DRAWS_BY_SCORE:-0}"
ADJUDICATE_DRAWS_BY_INSUFFICIENT_MATERIAL="${ADJUDICATE_DRAWS_BY_INSUFFICIENT_MATERIAL:-0}"
FILTER_CAPTURES="${FILTER_CAPTURES:-0}"
TRAIN_BOOK="${TRAIN_BOOK:-data/m1_train.epd}"
VALIDATION_BOOK="${VALIDATION_BOOK:-data/m1_validation.epd}"
LAYOUT_SPLIT_MODE="${LAYOUT_SPLIT_MODE:-disjoint}"
case "$SEARCH_USE_NNUE" in
  true|false) ;;
  *) echo "SEARCH_USE_NNUE must be true or false." >&2; exit 2 ;;
esac
for flag in "$KEEP_DRAWS" "$ADJUDICATE_DRAWS_BY_SCORE" "$ADJUDICATE_DRAWS_BY_INSUFFICIENT_MATERIAL" "$FILTER_CAPTURES"; do
  [[ "$flag" == 0 || "$flag" == 1 ]] || { echo "Generator boolean options must be 0 or 1." >&2; exit 2; }
done
SEARCH_EVAL_SHA256=none
if [[ "$SEARCH_USE_NNUE" == true ]]; then
  [[ "$SEARCH_EVAL_FILE" != /* && "$SEARCH_EVAL_FILE" != *[[:space:]]* ]] || { echo "SEARCH_EVAL_FILE must be a repository-relative path without whitespace." >&2; exit 2; }
  [[ -s "$ROOT/$SEARCH_EVAL_FILE" ]] || { echo "SEARCH_EVAL_FILE not found: $SEARCH_EVAL_FILE" >&2; exit 1; }
  SEARCH_EVAL_SHA256="$(sha256sum "$ROOT/$SEARCH_EVAL_FILE" | awk '{print $1}')"
fi

[[ -x "$TOOLS_BIN" ]] || {
  echo "Generator missing. Run bash scripts/setup_m1_nnue.sh first." >&2
  exit 1
}
[[ -f "$ROOT/$TRAIN_BOOK" && -f "$ROOT/$VALIDATION_BOOK" ]] || {
  echo "M1 opening book is missing: train=$TRAIN_BOOK validation=$VALIDATION_BOOK" >&2
  exit 1
}
case "$LAYOUT_SPLIT_MODE" in
  disjoint)
    python3 "$ROOT/scripts/check_m1_epd_split.py" "$ROOT/$TRAIN_BOOK" "$ROOT/$VALIDATION_BOOK"
    ;;
  same_book_independent_games|same_family_internal)
    [[ "$TRAIN_BOOK" == "$VALIDATION_BOOK" ]] || {
      echo "same_book_independent_games requires the exact same training and validation book path." >&2
      exit 2
    }
    echo "[m1-split] Same multi-layout book; training and validation use independent game-generation seed tags."
    ;;
  *)
    echo "LAYOUT_SPLIT_MODE must be disjoint or same_book_independent_games." >&2
    exit 2
    ;;
esac
TRAIN_BOOK_SHA256="$(sha256sum "$ROOT/$TRAIN_BOOK" | awk '{print $1}')"
VALIDATION_BOOK_SHA256="$(sha256sum "$ROOT/$VALIDATION_BOOK" | awk '{print $1}')"
mkdir -p "$DATA_DIR"

# Relative UCI paths avoid tokenization issues if the repository's absolute
# path contains spaces (for example under a Windows user directory).
cd "$ROOT"

# Fail before writing either dataset if EvalFile exists but is not a usable
# 18-type M1 network for this exact generator/variant build.
if [[ "$SEARCH_USE_NNUE" == true ]]; then
  bash "$ROOT/scripts/verify_m1_nnue_file.sh" \
    "$SEARCH_EVAL_FILE" "$DATA_DIR/nnue_preflight.log"
fi

generate_one() {
  local label="$1" count="$2" seed="$3" book="$4" output="$5"
  echo "[data] $label: count=$count depth=$DEPTH seed=$seed"
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "setoption name Threads value $THREADS"
    if [[ "$SEARCH_USE_NNUE" == true ]]; then
      echo "setoption name EvalFile value $SEARCH_EVAL_FILE"
    fi
    echo "setoption name Use NNUE value $SEARCH_USE_NNUE"
    echo "setoption name PruneAtShallowDepth value false"
    echo "isready"
    echo "generate_training_data set_recommended_uci_options depth $DEPTH count $count book $book random_move_min_ply 1 random_move_max_ply 32 random_move_count 8 random_multi_pv 4 random_multi_pv_diff 100 write_min_ply 5 write_max_ply $WRITE_MAX_PLY eval_limit $EVAL_LIMIT keep_draws $KEEP_DRAWS adjudicate_draws_by_score $ADJUDICATE_DRAWS_BY_SCORE adjudicate_draws_by_insufficient_material $ADJUDICATE_DRAWS_BY_INSUFFICIENT_MATERIAL filter_captures $FILTER_CAPTURES seed $seed output_file_name $output"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$DATA_DIR/generate_$label.log"

  [[ -s "$ROOT/$output.bin" ]] || {
    echo "Expected generated file not found: $ROOT/$output.bin" >&2
    exit 1
  }
  [[ "$count" =~ ^[1-9][0-9]*$ ]] || {
    echo "Invalid requested record count: $count" >&2
    exit 2
  }
  local expected_bytes=$((count * 72))
  local actual_bytes
  actual_bytes="$(stat -c %s "$ROOT/$output.bin")"
  [[ "$actual_bytes" -eq "$expected_bytes" ]] || {
    echo "Generated $label dataset has $actual_bytes bytes; expected $expected_bytes bytes ($count records × 72 bytes)." >&2
    exit 1
  }
  if [[ "$SEARCH_USE_NNUE" == true ]]; then
    grep -q "NNUE evaluation using" "$DATA_DIR/generate_$label.log" || {
      echo "SEARCH_USE_NNUE=true but generator log does not confirm NNUE evaluation; refusing this dataset." >&2
      exit 1
    }
  fi
  echo "[data] $label file exists; C++ DataLoader decoding is checked by train_m1_nnue.sh."
}

generate_one train "$TRAIN_COUNT" "${DATASET_SEED_TAG}-train" \
  "$TRAIN_BOOK" "$M1_DATA_DIR/train"
generate_one validation "$VAL_COUNT" "${DATASET_SEED_TAG}-validation" \
  "$VALIDATION_BOOK" "$M1_DATA_DIR/validation"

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
if [[ "$SEARCH_USE_NNUE" == true ]]; then
  SEARCH_EVAL_SHA256_AFTER="$(sha256sum "$ROOT/$SEARCH_EVAL_FILE" | awk '{print $1}')"
  [[ "$SEARCH_EVAL_SHA256_AFTER" == "$SEARCH_EVAL_SHA256" ]] || {
    echo "Search NNUE file changed while train/validation data were being generated." >&2
    exit 1
  }
fi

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
train_count_actual=$(($(stat -c %s "$DATA_DIR/train.bin") / 72))
validation_count_requested=$VAL_COUNT
validation_count_actual=$(($(stat -c %s "$DATA_DIR/validation.bin") / 72))
packed_record_bytes=72
depth=$DEPTH
threads=$THREADS
train_book=$TRAIN_BOOK
train_book_sha256=$TRAIN_BOOK_SHA256
validation_book=$VALIDATION_BOOK
validation_book_sha256=$VALIDATION_BOOK_SHA256
layout_split_mode=$LAYOUT_SPLIT_MODE
dataset_seed_tag=$DATASET_SEED_TAG
train_generation_seed=${DATASET_SEED_TAG}-train
validation_generation_seed=${DATASET_SEED_TAG}-validation
search_policy_use_nnue=$SEARCH_USE_NNUE
search_eval_file=$SEARCH_EVAL_FILE
search_eval_sha256=$SEARCH_EVAL_SHA256
write_max_ply=$WRITE_MAX_PLY
eval_limit=$EVAL_LIMIT
keep_draws=$KEEP_DRAWS
adjudicate_draws_by_score=$ADJUDICATE_DRAWS_BY_SCORE
adjudicate_draws_by_insufficient_material=$ADJUDICATE_DRAWS_BY_INSUFFICIENT_MATERIAL
filter_captures=$FILTER_CAPTURES
write_min_ply=5
random_move_min_ply=1
random_move_max_ply=32
random_move_count=8
random_multi_pv=4
random_multi_pv_diff=100
EOF

echo "M1 packed data generated and validated:"
ls -lh "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin"
