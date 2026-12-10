#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:-full}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
TOOLS_DIR="${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools}"
M1_DATA_DIR="${M1_DATA_DIR:-training_data/m1}"
[[ "$M1_DATA_DIR" != /* && "$M1_DATA_DIR" != *[[:space:]]* ]] || {
  echo "M1_DATA_DIR must be a repository-relative path without whitespace." >&2
  exit 1
}
DATA_DIR="$ROOT/$M1_DATA_DIR"
PYTHON="${PYTHON:-$TRAINER_DIR/env/bin/python}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
LOG_DIR="$DATA_DIR/logs"
RUN_DIR="$LOG_DIR/$(date +%Y%m%d-%H%M%S)-$MODE-${BASHPID}"
NET="$DATA_DIR/augmentchess-m1.nnue"

[[ -f "$DATA_DIR/train.bin" && -f "$DATA_DIR/validation.bin" ]] || {
  echo "M1 datasets missing. Run scripts/generate_m1_nnue_data.sh first." >&2
  exit 1
}
[[ -x "$PYTHON" ]] || { echo "Trainer Python not found: $PYTHON" >&2; exit 1; }
[[ -x "$ENGINE_BIN" ]] || { echo "AugChess engine not found: $ENGINE_BIN" >&2; exit 1; }

case "$MODE" in
  smoke)
    BATCH_SIZE="${BATCH_SIZE:-256}"
    EPOCH_SIZE="${EPOCH_SIZE:-4096}"
    VALIDATION_SIZE="${VALIDATION_SIZE:-1024}"
    EPOCHS="${EPOCHS:-1}"
    THREADS="${TORCH_THREADS:-4}"
    RANDOM_SKIP="${RANDOM_FEN_SKIP:-0}"
    ;;
  full)
    BATCH_SIZE="${BATCH_SIZE:-8192}"
    EPOCH_SIZE="${EPOCH_SIZE:-20000000}"
    VALIDATION_SIZE="${VALIDATION_SIZE:-1000000}"
    EPOCHS="${EPOCHS:-5}"
    THREADS="${TORCH_THREADS:-8}"
    RANDOM_SKIP="${RANDOM_FEN_SKIP:-3}"
    ;;
  *)
    echo "Usage: $0 [smoke|full]" >&2
    exit 2
    ;;
esac

LAMBDA="${LAMBDA:-0.0}"
if ! awk -v v="$LAMBDA" 'BEGIN { if (v !~ /^[0-9]+([.][0-9]+)?$/ || v+0 < 0 || v+0 > 1) exit 1 }' ; then
  echo "LAMBDA must be a numeric value in [0, 1]." >&2
  exit 2
fi
RESUME_FROM_NET="${RESUME_FROM_NET:-}"
RESUME_FROM_NET_SHA256=none
if [[ -n "$RESUME_FROM_NET" ]]; then
  [[ "$RESUME_FROM_NET" != *[[:space:]]* ]] || { echo "RESUME_FROM_NET must not contain whitespace." >&2; exit 2; }
  [[ "$RESUME_FROM_NET" == /* ]] || RESUME_FROM_NET="$ROOT/$RESUME_FROM_NET"
  [[ -s "$RESUME_FROM_NET" ]] || { echo "RESUME_FROM_NET does not exist or is empty: $RESUME_FROM_NET" >&2; exit 1; }
  RESUME_FROM_NET_SHA256="$(sha256sum "$RESUME_FROM_NET" | awk '{print $1}')"
fi

# Validate both packed files with the exact patched C++ reader before training.
(
  cd "$TRAINER_DIR"
  "$PYTHON" "$ROOT/scripts/validate_m1_nnue_data.py" \
    "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin" --batch-size 64
)

mkdir -p "$RUN_DIR"

AUGCHESS_COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
ENGINE_COMMIT="$(git -C "$ROOT/engine" rev-parse HEAD)"
TOOLS_COMMIT="$(git -C "$TOOLS_DIR" rev-parse HEAD)"
TRAINER_COMMIT="$(git -C "$TRAINER_DIR" rev-parse HEAD)"
TRAIN_SHA256="$(sha256sum "$DATA_DIR/train.bin" | awk '{print $1}')"
VALIDATION_SHA256="$(sha256sum "$DATA_DIR/validation.bin" | awk '{print $1}')"
VARIANT_SHA256="$(sha256sum "$ROOT/variants/augmentchess_m1_nnue.ini" | awk '{print $1}')"

cat > "$RUN_DIR/run_manifest.txt" <<EOF
run_mode=$MODE
created_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)
augchess_commit=$AUGCHESS_COMMIT
engine_commit=$ENGINE_COMMIT
nnue_tools_commit=$TOOLS_COMMIT
nnue_trainer_commit=$TRAINER_COMMIT
variant_config_sha256=$VARIANT_SHA256
train_bin_sha256=$TRAIN_SHA256
validation_bin_sha256=$VALIDATION_SHA256
train_bin_bytes=$(stat -Lc %s "$DATA_DIR/train.bin")
validation_bin_bytes=$(stat -Lc %s "$DATA_DIR/validation.bin")
feature_set=HalfKAv2^
lambda=$LAMBDA
torch_seed=42
batch_size=$BATCH_SIZE
epoch_size=$EPOCH_SIZE
validation_size=$VALIDATION_SIZE
epochs=$EPOCHS
torch_threads=$THREADS
random_fen_skipping=$RANDOM_SKIP
resume_from_net=$RESUME_FROM_NET
resume_from_net_sha256=$RESUME_FROM_NET_SHA256
smart_fen_skipping=true
num_workers=1
gpus=1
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

echo "[train] mode=$MODE lambda=$LAMBDA batch=$BATCH_SIZE epoch_size=$EPOCH_SIZE epochs=$EPOCHS random_fen_skip=$RANDOM_SKIP"
echo "[train] run metadata: $RUN_DIR/run_manifest.txt"

(
  cd "$TRAINER_DIR"
  TRAIN_ARGS=(train.py "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin" \
    --threads "$THREADS" \
    --num-workers 1 \
    --gpus 1 \
    --batch-size "$BATCH_SIZE" \
    --epoch-size "$EPOCH_SIZE" \
    --validation-size "$VALIDATION_SIZE" \
    --max_epochs "$EPOCHS" \
    --lambda "$LAMBDA" \
    --seed 42 \
    --features "HalfKAv2^" \
    --random-fen-skipping "$RANDOM_SKIP" \
    --default_root_dir "$RUN_DIR")
  if [[ -n "$RESUME_FROM_NET" ]]; then
    echo "[resume] converting $RESUME_FROM_NET to trainer model format"
    "$PYTHON" serialize.py --features=HalfKAv2 "$RESUME_FROM_NET" "$RUN_DIR/resume_from_net.pt"
    TRAIN_ARGS+=(--resume-from-model "$RUN_DIR/resume_from_net.pt")
  fi
  "$PYTHON" "${TRAIN_ARGS[@]}"
) 2>&1 | tee "$RUN_DIR/train.log"

CKPT="$("$PYTHON" "$ROOT/scripts/select_m1_best_checkpoint.py" "$RUN_DIR")"
[[ -n "$CKPT" && -s "$CKPT" ]] || {
  echo "Could not select a non-empty validation-best checkpoint under $RUN_DIR" >&2
  exit 1
}
BEST_CKPT_REL="${CKPT#"$RUN_DIR"/}"
[[ "$BEST_CKPT_REL" != "$CKPT" ]] || {
  echo "Selected checkpoint is outside the run directory: $CKPT" >&2
  exit 1
}
printf '%s\n' "$BEST_CKPT_REL" > "$RUN_DIR/best_checkpoint_path.txt"

echo "[serialize] validation-best checkpoint $CKPT -> $NET"
(
  cd "$TRAINER_DIR"
  "$PYTHON" serialize.py "$CKPT" "$NET"
  # A .nnue file stores coalesced real features. Read it back using the
  # non-factorized HalfKAv2 feature set, then require byte-identical output.
  "$PYTHON" serialize.py "$NET" "$DATA_DIR/roundtrip.pt" --features=HalfKAv2
  "$PYTHON" serialize.py "$DATA_DIR/roundtrip.pt" "$DATA_DIR/roundtrip.nnue" --features=HalfKAv2
)
cmp "$NET" "$DATA_DIR/roundtrip.nnue"
cp "$NET" "$RUN_DIR/augmentchess-m1.nnue"
sha256sum "$CKPT" "$RUN_DIR/augmentchess-m1.nnue" > "$RUN_DIR/artifacts.sha256"

echo "[artifacts] preserved checkpoint and serialized network under $RUN_DIR"
echo "[engine] load 18-type net with large-board binary on an 8x8 M1 board"
(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "setoption name EvalFile value $M1_DATA_DIR/augmentchess-m1.nnue"
    echo "isready"
    echo "position fen rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1"
    echo "go depth 3"
    sleep 5
    echo "quit"
  } | "$ENGINE_BIN" 2>&1 | tee "$DATA_DIR/inference_test.log"
)
grep -q "NNUE evaluation using" "$DATA_DIR/inference_test.log"
grep -q "^bestmove" "$DATA_DIR/inference_test.log"

echo
echo "M1 training, .nnue serialization round-trip and large-board 8x8 inference test passed."
echo "Network: $NET"
