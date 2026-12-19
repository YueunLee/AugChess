#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODE="${1:-full}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/vendor/variant-nnue-pytorch}"
TOOLS_DIR="${NNUE_TOOLS_DIR:-$ROOT/build/vendor/variant-nnue-tools}"
STAGE0_DATA_DIR="${STAGE0_DATA_DIR:-training_data/stage0}"
PYTHON="${PYTHON:-$TRAINER_DIR/env/bin/python}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
DATA_DIR="$ROOT/$STAGE0_DATA_DIR"
LOG_DIR="$DATA_DIR/logs"
RUN_DIR="$LOG_DIR/$(date +%Y%m%d-%H%M%S)-$MODE-$BASHPID"
NET="$DATA_DIR/augmentchess-stage0.nnue"

[[ "$STAGE0_DATA_DIR" != /* && "$STAGE0_DATA_DIR" != *[[:space:]]* ]] || { echo "STAGE0_DATA_DIR must be relative without whitespace." >&2; exit 2; }
[[ -s "$DATA_DIR/train.bin" && -s "$DATA_DIR/validation.bin" ]] || { echo "Missing Stage 0 datasets; generate them first." >&2; exit 1; }
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON" >&2; exit 1; }
[[ -x "$ENGINE_BIN" ]] || { echo "Stage 0 inference engine missing: $ENGINE_BIN" >&2; exit 1; }
[[ -f "$TOOLS_DIR/UPSTREAM.md" && -f "$TRAINER_DIR/UPSTREAM.md" ]] || {
  echo "Vendored Stage 0 dependencies are not staged; run scripts/setup_stage0_nnue.sh first." >&2
  exit 1
}

case "$MODE" in
  smoke)
    BATCH_SIZE="${BATCH_SIZE:-256}"; EPOCH_SIZE="${EPOCH_SIZE:-4096}"
    VALIDATION_SIZE="${VALIDATION_SIZE:-1024}"; EPOCHS="${EPOCHS:-1}"
    THREADS="${TORCH_THREADS:-4}"; RANDOM_SKIP="${RANDOM_FEN_SKIP:-0}"
    ;;
  full)
    BATCH_SIZE="${BATCH_SIZE:-2048}"; EPOCH_SIZE="${EPOCH_SIZE:-2000000}"
    VALIDATION_SIZE="${VALIDATION_SIZE:-200000}"; EPOCHS="${EPOCHS:-5}"
    THREADS="${TORCH_THREADS:-8}"; RANDOM_SKIP="${RANDOM_FEN_SKIP:-0}"
    ;;
  *) echo "Usage: $0 [smoke|full]" >&2; exit 2 ;;
esac
MATMUL_PRECISION="${NNUE_FLOAT32_MATMUL_PRECISION:-high}"
case "$MATMUL_PRECISION" in
  highest|high|medium) ;;
  *) echo "NNUE_FLOAT32_MATMUL_PRECISION must be highest, high, or medium." >&2; exit 2 ;;
esac
export NNUE_FLOAT32_MATMUL_PRECISION="$MATMUL_PRECISION"
LAMBDA="${LAMBDA:-0.5}"
if ! awk -v value="$LAMBDA" 'BEGIN { if (value !~ /^[0-9]+([.][0-9]+)?$/ || value+0 != 0.5) exit 1 }'; then
  echo "Stage 0 NNUE training fixes LAMBDA=0.5; refusing this run." >&2; exit 2;
fi
VALIDATE_EVERY_N_EPOCHS="${VALIDATE_EVERY_N_EPOCHS:-$EPOCHS}"
[[ "$VALIDATE_EVERY_N_EPOCHS" =~ ^[0-9]+$ ]] && [[ "$VALIDATE_EVERY_N_EPOCHS" -le "$EPOCHS" ]] || {
  echo "VALIDATE_EVERY_N_EPOCHS must be in 0..EPOCHS (0 disables in-training validation)." >&2; exit 2;
}
RESUME_FROM_NET="${RESUME_FROM_NET:-}"
RESUME_SHA256=none
if [[ -n "$RESUME_FROM_NET" ]]; then
  [[ "$RESUME_FROM_NET" != *[[:space:]]* ]] || { echo "Resume path contains whitespace." >&2; exit 2; }
  [[ "$RESUME_FROM_NET" == /* ]] || RESUME_FROM_NET="$ROOT/$RESUME_FROM_NET"
  [[ -s "$RESUME_FROM_NET" ]] || { echo "Resume network missing: $RESUME_FROM_NET" >&2; exit 1; }
  RESUME_SHA256="$(sha256sum "$RESUME_FROM_NET" | awk '{print $1}')"
fi

(
  cd "$TRAINER_DIR"
  "$PYTHON" "$ROOT/scripts/validate_stage0_nnue_data.py" "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin" --batch-size 64
)
mkdir -p "$RUN_DIR"
AUGCHESS_COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
ENGINE_COMMIT="$(sed -n 's/^- Vendored source revision: `\(.*\)`/\1/p' "$ROOT/engine/UPSTREAM.md")"
TOOLS_COMMIT="$(sed -n 's/^- Vendored source revision: `\(.*\)`/\1/p' "$ROOT/vendor/variant-nnue-tools/UPSTREAM.md")"
TRAINER_COMMIT="$(sed -n 's/^- Vendored source revision: `\(.*\)`/\1/p' "$ROOT/vendor/variant-nnue-pytorch/UPSTREAM.md")"
[[ -n "$ENGINE_COMMIT" && -n "$TOOLS_COMMIT" && -n "$TRAINER_COMMIT" ]] || {
  echo "Could not read vendored dependency revisions." >&2; exit 1;
}
TRAIN_SHA256="$(sha256sum "$DATA_DIR/train.bin" | awk '{print $1}')"
VALIDATION_SHA256="$(sha256sum "$DATA_DIR/validation.bin" | awk '{print $1}')"
VARIANT_SHA256="$(sha256sum "$ROOT/variants/augmentchess_stage0_nnue.ini" | awk '{print $1}')"
cat > "$RUN_DIR/run_manifest.txt" <<EOF
variant=augmentchess-stage0
run_mode=$MODE
created_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)
augchess_commit=$AUGCHESS_COMMIT
engine_commit=$ENGINE_COMMIT
nnue_tools_commit=$TOOLS_COMMIT
nnue_trainer_commit=$TRAINER_COMMIT
variant_config_sha256=$VARIANT_SHA256
train_bin_sha256=$TRAIN_SHA256
validation_bin_sha256=$VALIDATION_SHA256
train_bin_bytes=$(stat -c %s "$DATA_DIR/train.bin")
validation_bin_bytes=$(stat -c %s "$DATA_DIR/validation.bin")
feature_set=HalfKAv2^
lambda=$LAMBDA
torch_seed=42
batch_size=$BATCH_SIZE
epoch_size=$EPOCH_SIZE
validation_size=$VALIDATION_SIZE
epochs=$EPOCHS
validation_interval_epochs=$VALIDATE_EVERY_N_EPOCHS
validation_during_training=$([[ "$VALIDATE_EVERY_N_EPOCHS" -gt 0 ]] && echo true || echo false)
checkpoint_selection=last_epoch
final_validation_after_training=true
torch_threads=$THREADS
float32_matmul_precision=$MATMUL_PRECISION
random_fen_skipping=$RANDOM_SKIP
resume_from_net=$RESUME_FROM_NET
resume_from_net_sha256=$RESUME_SHA256
piece_types=16
max_pieces=32
EOF
"$PYTHON" - <<'PY' > "$RUN_DIR/environment.txt"
import sys
import torch
print(f"python={sys.version.replace(chr(10), ' ')}")
print(f"torch={torch.__version__}")
print(f"cuda_available={torch.cuda.is_available()}")
print(f"torch_cuda={torch.version.cuda}")
if torch.cuda.is_available():
    print(f"gpu_name={torch.cuda.get_device_name(0)}")
    print(f"gpu_count={torch.cuda.device_count()}")
PY

echo "[stage0-train] mode=$MODE lambda=$LAMBDA matmul_precision=$MATMUL_PRECISION batch=$BATCH_SIZE epochs=$EPOCHS run=$RUN_DIR"
(
  cd "$TRAINER_DIR"
  TRAIN_ARGS=(train.py "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin"
    --threads "$THREADS" --num-workers 1 --gpus 1
    --batch-size "$BATCH_SIZE" --epoch-size "$EPOCH_SIZE"
    --validation-size "$VALIDATION_SIZE" --max_epochs "$EPOCHS"
    --lambda "$LAMBDA" --seed 42 --features "HalfKAv2^"
    --random-fen-skipping "$RANDOM_SKIP" --default_root_dir "$RUN_DIR")
  if [[ -n "$RESUME_FROM_NET" ]]; then
    "$PYTHON" serialize.py --features=HalfKAv2 "$RESUME_FROM_NET" "$RUN_DIR/resume_from_net.pt"
    TRAIN_ARGS+=(--resume-from-model "$RUN_DIR/resume_from_net.pt")
  fi
  NNUE_VALIDATE_EVERY_N_EPOCHS="$VALIDATE_EVERY_N_EPOCHS" NNUE_FLOAT32_MATMUL_PRECISION="$MATMUL_PRECISION" "$PYTHON" "${TRAIN_ARGS[@]}"
) 2>&1 | tee "$RUN_DIR/train.log"

CKPT="$("$PYTHON" "$ROOT/scripts/select_stage0_best_checkpoint.py" "$RUN_DIR")"
[[ -n "$CKPT" && -s "$CKPT" ]] || { echo "No final-epoch Stage 0 checkpoint found." >&2; exit 1; }
[[ "$CKPT" == "$RUN_DIR/"* ]] || { echo "Selected checkpoint is outside run directory." >&2; exit 1; }
SELECTED_CKPT_REL="${CKPT#"$RUN_DIR"/}"
printf '%s\n' "$SELECTED_CKPT_REL" > "$RUN_DIR/selected_checkpoint_path.txt"

(
  cd "$TRAINER_DIR"
  "$PYTHON" serialize.py "$CKPT" "$NET"
  "$PYTHON" serialize.py "$NET" "$DATA_DIR/roundtrip.pt" --features=HalfKAv2
  "$PYTHON" serialize.py "$DATA_DIR/roundtrip.pt" "$DATA_DIR/roundtrip.nnue" --features=HalfKAv2
)
cmp "$NET" "$DATA_DIR/roundtrip.nnue"
cp "$NET" "$RUN_DIR/augmentchess-stage0.nnue"
sha256sum "$CKPT" "$RUN_DIR/augmentchess-stage0.nnue" > "$RUN_DIR/artifacts.sha256"

(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_stage0_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-stage0"
    echo "setoption name EvalFile value $STAGE0_DATA_DIR/augmentchess-stage0.nnue"
    echo "setoption name Use NNUE value true"
    echo "isready"
    echo "position startpos"
    echo "go depth 3"
    sleep 5
    echo "quit"
  } | "$ENGINE_BIN" 2>&1 | tee "$DATA_DIR/inference_test.log"
)
grep -q "NNUE evaluation using" "$DATA_DIR/inference_test.log"
grep -q "^bestmove " "$DATA_DIR/inference_test.log"
bash "$ROOT/scripts/verify_stage0_nnue_file.sh" "$STAGE0_DATA_DIR/augmentchess-stage0.nnue" "$RUN_DIR/nnue_preflight.log"

echo "Stage 0 training, NNUE serialization round-trip and inference smoke passed."
echo "Network: $NET"
echo "Run: $RUN_DIR"
