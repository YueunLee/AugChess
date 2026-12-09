#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:-full}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
DATA_DIR="$ROOT/training_data/m1"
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

# Validate both packed files with the exact patched C++ reader before training.
(
  cd "$TRAINER_DIR"
  "$PYTHON" "$ROOT/scripts/validate_m1_nnue_data.py" \
    "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin" --batch-size 64
)

mkdir -p "$RUN_DIR"
echo "[train] mode=$MODE batch=$BATCH_SIZE epoch_size=$EPOCH_SIZE epochs=$EPOCHS random_fen_skip=$RANDOM_SKIP"

(
  cd "$TRAINER_DIR"
  "$PYTHON" train.py "$DATA_DIR/train.bin" "$DATA_DIR/validation.bin" \
    --threads "$THREADS" \
    --num-workers 1 \
    --gpus 1 \
    --batch-size "$BATCH_SIZE" \
    --epoch-size "$EPOCH_SIZE" \
    --validation-size "$VALIDATION_SIZE" \
    --max_epochs "$EPOCHS" \
    --random-fen-skipping "$RANDOM_SKIP" \
    --default_root_dir "$RUN_DIR"
)

CKPT="$(find "$RUN_DIR" -name last.ckpt -type f -print | head -n 1)"
[[ -n "$CKPT" && -s "$CKPT" ]] || {
  echo "Could not find a non-empty last.ckpt under $RUN_DIR" >&2
  exit 1
}

echo "[serialize] $CKPT -> $NET"
(
  cd "$TRAINER_DIR"
  "$PYTHON" serialize.py "$CKPT" "$NET"
  # A .nnue file stores coalesced real features. Read it back using the
  # non-factorized HalfKAv2 feature set, then require byte-identical output.
  "$PYTHON" serialize.py "$NET" "$DATA_DIR/roundtrip.pt" --features=HalfKAv2
  "$PYTHON" serialize.py "$DATA_DIR/roundtrip.pt" "$DATA_DIR/roundtrip.nnue" --features=HalfKAv2
)
cmp "$NET" "$DATA_DIR/roundtrip.nnue"

echo "[engine] load 18-type net with large-board binary on an 8x8 M1 board"
(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "setoption name EvalFile value training_data/m1/augmentchess-m1.nnue"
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
