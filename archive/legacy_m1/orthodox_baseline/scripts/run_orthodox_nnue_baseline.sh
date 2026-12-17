#!/usr/bin/env bash
set -eo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS_HEAD="f638781c68c532180a791aa61f384721e9f00d19"
TRAINER_HEAD="bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"
TOOLS_DIR="$ORTHODOX_NNUE_TOOLS_DIR"
TRAINER_DIR="$ORTHODOX_NNUE_TRAINER_DIR"
PYTHON="$ORTHODOX_PYTHON"

[[ -n "$TOOLS_DIR" ]] || TOOLS_DIR="$ROOT/build/orthodox-nnue-tools"
[[ -n "$TRAINER_DIR" ]] || TRAINER_DIR="$ROOT/build/orthodox-nnue-pytorch"
[[ -n "$PYTHON" ]] || PYTHON="$ROOT/build/variant-nnue-pytorch/env/bin/python"
TOOLS_BIN="$TOOLS_DIR/src/stockfish"

STAMP="$ORTHODOX_RUN_STAMP"
[[ -n "$STAMP" ]] || STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$$"
[[ "$STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || {
  echo "Invalid ORTHODOX_RUN_STAMP: $STAMP" >&2
  exit 2
}
DATA_DIR="$ORTHODOX_DATA_DIR"
[[ -n "$DATA_DIR" ]] || DATA_DIR="training_data/orthodox/baseline_$STAMP"

TRAIN_COUNT="$TRAIN_COUNT"
VAL_COUNT="$VAL_COUNT"
DEPTH="$DEPTH"
GENERATOR_THREADS="$GENERATOR_THREADS"
HASH_MB="$HASH_MB"
BATCH_SIZE="$BATCH_SIZE"
TORCH_THREADS="$TORCH_THREADS"
EPOCH_SIZE="$EPOCH_SIZE"
VALIDATION_SIZE="$VALIDATION_SIZE"
EPOCHS="$EPOCHS"
RANDOM_FEN_SKIP="$RANDOM_FEN_SKIP"
EVAL_LIMIT="$EVAL_LIMIT"
TRAIN_SEED="$TRAIN_SEED"
VALIDATION_SEED="$VALIDATION_SEED"
RUN_UPSTREAM_CPU_SMOKE="$RUN_UPSTREAM_CPU_SMOKE"

[[ -n "$TRAIN_COUNT" ]] || TRAIN_COUNT=100000000
[[ -n "$VAL_COUNT" ]] || VAL_COUNT=5000000
[[ -n "$DEPTH" ]] || DEPTH=4
[[ -n "$GENERATOR_THREADS" ]] || GENERATOR_THREADS=8
[[ -n "$HASH_MB" ]] || HASH_MB=2048
[[ -n "$BATCH_SIZE" ]] || BATCH_SIZE=8192
[[ -n "$TORCH_THREADS" ]] || TORCH_THREADS=8
[[ -n "$EPOCH_SIZE" ]] || EPOCH_SIZE=20000000
[[ -n "$VALIDATION_SIZE" ]] || VALIDATION_SIZE=1000000
[[ -n "$EPOCHS" ]] || EPOCHS=5
[[ -n "$RANDOM_FEN_SKIP" ]] || RANDOM_FEN_SKIP=3
[[ -n "$EVAL_LIMIT" ]] || EVAL_LIMIT=1000000
[[ -n "$TRAIN_SEED" ]] || TRAIN_SEED="$(date +%s)"
[[ -n "$VALIDATION_SEED" ]] || VALIDATION_SEED=$((TRAIN_SEED + 1))
[[ -n "$RUN_UPSTREAM_CPU_SMOKE" ]] || RUN_UPSTREAM_CPU_SMOKE=1

for value in "$TRAIN_COUNT" "$VAL_COUNT" "$DEPTH" "$GENERATOR_THREADS" "$HASH_MB" \
             "$BATCH_SIZE" "$TORCH_THREADS" "$EPOCH_SIZE" "$VALIDATION_SIZE" \
             "$EPOCHS" "$EVAL_LIMIT" "$TRAIN_SEED" "$VALIDATION_SEED"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || {
    echo "Expected positive integer, got: $value" >&2
    exit 2
  }
done
[[ "$RANDOM_FEN_SKIP" =~ ^[0-9]+$ ]] || {
  echo "RANDOM_FEN_SKIP must be a nonnegative integer." >&2
  exit 2
}
[[ "$RUN_UPSTREAM_CPU_SMOKE" == 0 || "$RUN_UPSTREAM_CPU_SMOKE" == 1 ]] || {
  echo "RUN_UPSTREAM_CPU_SMOKE must be 0 or 1." >&2
  exit 2
}
[[ "$TRAIN_SEED" != "$VALIDATION_SEED" ]] || {
  echo "Train and validation generation seeds must differ." >&2
  exit 2
}
[[ "$DATA_DIR" != /* && "$DATA_DIR" != *[[:space:]]* ]] || {
  echo "ORTHODOX_DATA_DIR must be repository-relative and contain no whitespace." >&2
  exit 2
}
[[ ! -e "$ROOT/$DATA_DIR" ]] || {
  echo "Refusing to overwrite existing data directory: $DATA_DIR" >&2
  exit 1
}
[[ -x "$TOOLS_BIN" && -x "$PYTHON" ]] || {
  echo "Orthodox generator or Python environment missing. Run scripts/setup_orthodox_nnue.sh first." >&2
  exit 1
}
[[ -d "$TRAINER_DIR" && -s "$TRAINER_DIR/variant.h" && -s "$TRAINER_DIR/variant.py" ]] || {
  echo "Orthodox trainer schema missing. Run scripts/setup_orthodox_nnue.sh first." >&2
  exit 1
}
[[ "$(git -C "$TOOLS_DIR" rev-parse HEAD)" == "$TOOLS_HEAD" ]] || {
  echo "Unexpected NNUE-tools revision. Re-run setup_orthodox_nnue.sh." >&2
  exit 1
}
[[ "$(git -C "$TRAINER_DIR" rev-parse HEAD)" == "$TRAINER_HEAD" ]] || {
  echo "Unexpected NNUE trainer revision. Re-run setup_orthodox_nnue.sh." >&2
  exit 1
}
grep -Fqx '#define PIECE_TYPES 6' "$TRAINER_DIR/variant.h"
grep -Fqx '#define PIECE_COUNT 32' "$TRAINER_DIR/variant.h"
grep -Fqx 'PIECE_TYPES = 6' "$TRAINER_DIR/variant.py"

mkdir -p "$ROOT/$DATA_DIR"
DATA_ABS="$ROOT/$DATA_DIR"

echo "[preflight] Checking that CUDA is available before generating the full dataset."
"$PYTHON" - <<'PY'
import torch
print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
if not torch.cuda.is_available():
    raise SystemExit("CUDA is unavailable; refusing to generate the full orthodox dataset.")
print("GPU:", torch.cuda.get_device_name(0))
PY

echo "========== UPSTREAM ORTHODOX CPU END-TO-END SMOKE TEST =========="
if [[ "$RUN_UPSTREAM_CPU_SMOKE" == 1 ]]; then
  PYTHON="$PYTHON" "$TRAINER_DIR/scripts/cpu_smoke_test.sh" \
    "$TOOLS_BIN" "$DATA_ABS/upstream_cpu_smoke" \
    2>&1 | tee "$DATA_ABS/upstream_cpu_smoke.log"
else
  echo "[smoke] skipped by RUN_UPSTREAM_CPU_SMOKE=0"
fi

generate_one() {
  local label="$1" count="$2" seed="$3"
  local base="$DATA_DIR/$label"
  local log="$DATA_ABS/generate_$label.log"
  echo "[data] split=$label variant=chess count=$count depth=$DEPTH seed=$seed"
  (
    cd "$ROOT"
    {
      echo "uci"
      echo "setoption name UCI_Variant value chess"
      echo "setoption name Threads value $GENERATOR_THREADS"
      echo "setoption name Hash value $HASH_MB"
      echo "setoption name Use NNUE value false"
      echo "setoption name PruneAtShallowDepth value false"
      echo "isready"
      echo "generate_training_data depth $DEPTH count $count random_multi_pv 4 random_multi_pv_diff 100 random_move_count 8 random_move_max_ply 20 write_min_ply 5 eval_limit 10000 seed $seed set_recommended_uci_options data_format bin output_file_name $base"
      echo "quit"
    } | "$TOOLS_BIN" 2>&1 | tee "$log"
  )
  [[ -s "$DATA_ABS/$label.bin" ]] || {
    echo "Generated $label.bin is missing or empty." >&2
    exit 1
  }
  local expected_bytes=$((count * 72))
  local actual_bytes
  actual_bytes="$(stat -c %s "$DATA_ABS/$label.bin")"
  [[ "$actual_bytes" -eq "$expected_bytes" ]] || {
    echo "$label.bin size mismatch: actual=$actual_bytes expected=$expected_bytes ($count × 72)." >&2
    exit 1
  }
}

echo "========== GENERATE ORTHODOX CLASSICAL-SEARCH DATA =========="
generate_one train "$TRAIN_COUNT" "$TRAIN_SEED"
generate_one validation "$VAL_COUNT" "$VALIDATION_SEED"

echo "========== VALIDATE BOTH DATASETS WITH THE ORTHODOX C++ DATALOADER =========="
"$PYTHON" "$ROOT/scripts/validate_orthodox_nnue_data.py" \
  --trainer-dir "$TRAINER_DIR" \
  --batch-size 64 \
  "$DATA_ABS/train.bin" "$DATA_ABS/validation.bin" \
  2>&1 | tee "$DATA_ABS/data_loader_preflight.log"


TOOLS_COMMIT="$(git -C "$TOOLS_DIR" rev-parse HEAD)"
TRAINER_COMMIT="$(git -C "$TRAINER_DIR" rev-parse HEAD)"
AUGCHESS_COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
TRAIN_SHA256="$(sha256sum "$DATA_ABS/train.bin" | awk '{print $1}')"
VALIDATION_SHA256="$(sha256sum "$DATA_ABS/validation.bin" | awk '{print $1}')"
VARIANT_H_SHA256="$(sha256sum "$TRAINER_DIR/variant.h" | awk '{print $1}')"
VARIANT_PY_SHA256="$(sha256sum "$TRAINER_DIR/variant.py" | awk '{print $1}')"

cat > "$DATA_ABS/manifest.txt" <<EOF
experiment=orthodox_fairy_stockfish_nnue_baseline
variant=chess
board=8x8
piece_types=6
piece_count_max=32
pockets=false
castling=standard_chess
feature_set=HalfKAv2^
serialized_feature_set=HalfKAv2
data_size_bits=512
packed_record_bytes=72
augchess_commit=$AUGCHESS_COMMIT
nnue_tools_commit=$TOOLS_COMMIT
nnue_trainer_commit=$TRAINER_COMMIT
trainer_variant_h_sha256=$VARIANT_H_SHA256
trainer_variant_py_sha256=$VARIANT_PY_SHA256
train_count=$TRAIN_COUNT
validation_count=$VAL_COUNT
train_seed=$TRAIN_SEED
validation_seed=$VALIDATION_SEED
search_policy=Fairy-Stockfish classical evaluation; Use NNUE=false
start_position=standard chess startpos
random_multi_pv=4
random_multi_pv_diff=100
random_move_count=8
random_move_max_ply=20
write_min_ply=5
eval_limit=10000
depth=$DEPTH
generator_threads=$GENERATOR_THREADS
hash_mb=$HASH_MB
lambda=1.0
batch_size=$BATCH_SIZE
torch_threads=$TORCH_THREADS
epoch_size=$EPOCH_SIZE
validation_size=$VALIDATION_SIZE
epochs=$EPOCHS
random_fen_skipping=$RANDOM_FEN_SKIP
evaluation_limit_per_split=$EVAL_LIMIT
train_bin_bytes=$(stat -c %s "$DATA_ABS/train.bin")
validation_bin_bytes=$(stat -c %s "$DATA_ABS/validation.bin")
train_bin_sha256=$TRAIN_SHA256
validation_bin_sha256=$VALIDATION_SHA256
bootstrap_or_outcome_finetuning=none
EOF
sha256sum "$DATA_ABS/train.bin" "$DATA_ABS/validation.bin" > "$DATA_ABS/dataset.sha256"

echo "========== TRAIN ORTHODOX NNUE FROM SCRATCH =========="
RUN_DIR="$DATA_ABS/training_run"
mkdir -p "$RUN_DIR"
(
  cd "$TRAINER_DIR"
  "$PYTHON" train.py "$DATA_ABS/train.bin" "$DATA_ABS/validation.bin" \
    --threads "$TORCH_THREADS" \
    --num-workers 1 \
    --gpus 1 \
    --batch-size "$BATCH_SIZE" \
    --epoch-size "$EPOCH_SIZE" \
    --validation-size "$VALIDATION_SIZE" \
    --max_epochs "$EPOCHS" \
    --lambda 1.0 \
    --seed 42 \
    --features "HalfKAv2^" \
    --random-fen-skipping "$RANDOM_FEN_SKIP" \
    --default_root_dir "$RUN_DIR"
) 2>&1 | tee "$DATA_ABS/train.log"

echo "========== SELECT VALIDATION-BEST CHECKPOINT =========="
CHECKPOINT="$("$PYTHON" "$ROOT/scripts/select_m1_best_checkpoint.py" "$RUN_DIR")"
[[ -s "$CHECKPOINT" ]] || {
  echo "Validation-best checkpoint could not be selected." >&2
  exit 1
}
printf '%s\n' "$CHECKPOINT" > "$DATA_ABS/selected_checkpoint.txt"

echo "========== SERIALIZE AND CHECK ROUND-TRIP =========="
NETWORK="$DATA_ABS/chess-orthodox-baseline.nnue"
ROUNDTRIP="$DATA_ABS/chess-orthodox-roundtrip.nnue"
(
  cd "$TRAINER_DIR"
  "$PYTHON" serialize.py "$CHECKPOINT" "$NETWORK"
  "$PYTHON" serialize.py "$NETWORK" "$DATA_ABS/roundtrip.pt" --features=HalfKAv2
  "$PYTHON" serialize.py "$DATA_ABS/roundtrip.pt" "$ROUNDTRIP" --features=HalfKAv2
)
cmp "$NETWORK" "$ROUNDTRIP"
NETWORK_SHA256="$(sha256sum "$NETWORK" | awk '{print $1}')"

echo "========== EVALUATE SEARCH-SCORE FIT =========="
"$PYTHON" "$ROOT/scripts/evaluate_orthodox_nnue.py" \
  --trainer-dir "$TRAINER_DIR" \
  --checkpoint "$CHECKPOINT" \
  --network "$NETWORK" \
  --train-bin "$DATA_ABS/train.bin" \
  --validation-bin "$DATA_ABS/validation.bin" \
  --limit "$EVAL_LIMIT" \
  --batch-size "$BATCH_SIZE" \
  --workers 1 \
  --device auto \
  --output "$DATA_ABS/metrics.json" \
  2>&1 | tee "$DATA_ABS/evaluation.log"

echo "========== LOAD AND SEARCH WITH THE TRAINED NETWORK =========="
NETWORK_BASENAME="$(basename "$NETWORK")"
(
  cd "$DATA_ABS"
  {
    echo "uci"
    echo "setoption name UCI_Variant value chess"
    echo "setoption name EvalFile value $NETWORK_BASENAME"
    echo "setoption name Use NNUE value true"
    echo "isready"
    echo "position startpos"
    echo "go depth 8"
    sleep 10
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$DATA_ABS/nnue_inference_test.log"
)
grep -q "NNUE evaluation using $NETWORK_BASENAME enabled" "$DATA_ABS/nnue_inference_test.log"
grep -q "^bestmove " "$DATA_ABS/nnue_inference_test.log"

cat >> "$DATA_ABS/manifest.txt" <<EOF
selected_checkpoint=$CHECKPOINT
serialized_network=$NETWORK
serialized_network_sha256=$NETWORK_SHA256
serialization_roundtrip=byte_identical
inference_engine=$TOOLS_BIN
inference_variant=chess
inference_test=NNUE loaded and depth-8 bestmove produced
EOF
sha256sum "$DATA_ABS/manifest.txt" "$NETWORK" > "$DATA_ABS/final_artifacts.sha256"

ARCHIVE="$ROOT/orthodox_nnue_$STAMP-diagnostics.tar.gz"
tar -czf "$ARCHIVE" \
  --exclude='*.bin' --exclude='*.ckpt' --exclude='*.nnue' --exclude='*.pt' \
  -C "$ROOT" "$DATA_DIR"

echo
echo "Orthodox Fairy-Stockfish NNUE baseline completed."
echo "Data directory: $DATA_DIR"
echo "Train/validation data: $DATA_DIR/train.bin / $DATA_DIR/validation.bin"
echo "Checkpoint: $CHECKPOINT"
echo "Network: $NETWORK ($NETWORK_SHA256)"
echo "Metrics: $DATA_DIR/metrics.json"
echo "Diagnostics archive: $ARCHIVE"
echo "This validates search-score fitting and engine-load correctness; playing-strength promotion still requires an engine match."
