#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-$ROOT/build/variant-nnue-pytorch/env/bin/python}"
BASELINE_RUN="${BASELINE_RUN:-training_data/m1/logs/20261209-150546-full-89872}"
NETWORK_REL="${NETWORK_REL:-training_data/m1/augmentchess-m1.nnue}"
STAMP="${SMOKE_STAMP:-$(date +%Y%m%d-%H%M%S)-$$}"
SMOKE_DATA="${SMOKE_DATA:-training_data/m1/outcome_smoke_$STAMP}"
SEED_TAG="${DATASET_SEED_TAG:-m1-outcome-smoke-$STAMP}"

[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON" >&2; exit 1; }

if [[ -s "$ROOT/$NETWORK_REL" ]]; then
  echo "========== INSPECT SERIALIZED M1 NETWORK STRUCTURE =========="
  "$PYTHON" scripts/inspect_m1_nnue_binary.py --network "$NETWORK_REL"
fi

echo "========== VERIFY EXISTING M1 NETWORK =========="
set +e
bash scripts/verify_m1_nnue_file.sh "$NETWORK_REL"
PREFLIGHT_STATUS=$?
set -e

case "$PREFLIGHT_STATUS" in
  0)
    ;;
  10|20)
    echo "[repair] NNUE file was explicitly rejected or missing; rebuilding it from the baseline run."
    bash scripts/restore_m1_nnue_from_run.sh "$BASELINE_RUN" "$NETWORK_REL"
    echo "========== INSPECT RESTORED M1 NETWORK STRUCTURE =========="
    "$PYTHON" scripts/inspect_m1_nnue_binary.py --network "$NETWORK_REL"
    echo "========== VERIFY RESTORED M1 NETWORK =========="
    set +e
    bash scripts/verify_m1_nnue_file.sh "$NETWORK_REL"
    RESTORE_PREFLIGHT_STATUS=$?
    set -e
    if [[ "$RESTORE_PREFLIGHT_STATUS" -ne 0 ]]; then
      echo "[repair] Restored network still failed preflight (status=$RESTORE_PREFLIGHT_STATUS)." >&2
      exit "$RESTORE_PREFLIGHT_STATUS"
    fi
    ;;
  70)
    echo "[stop] Fairy-Stockfish crashed or failed its runtime check. The network will NOT be rewritten." >&2
    bash scripts/diagnose_m1_engine_runtime.sh "$NETWORK_REL" || true
    exit 70
    ;;
  *)
    echo "[stop] Preflight failed for a non-network reason (status=$PREFLIGHT_STATUS). No network restore attempted." >&2
    exit "$PREFLIGHT_STATUS"
    ;;
esac

echo "========== GENERATE M1 NNUE SELF-PLAY DATA =========="
M1_DATA_DIR="$SMOKE_DATA" \
TRAIN_BOOK="${TRAIN_BOOK:-data/m1_train.epd}" \
VALIDATION_BOOK="${VALIDATION_BOOK:-data/m1_validation.epd}" \
DATASET_SEED_TAG="$SEED_TAG" \
TRAIN_COUNT="${TRAIN_COUNT:-20000}" \
VAL_COUNT="${VAL_COUNT:-5000}" \
DEPTH="${DEPTH:-4}" \
THREADS="${GENERATOR_THREADS:-4}" \
SEARCH_USE_NNUE=true \
SEARCH_EVAL_FILE="$NETWORK_REL" \
bash scripts/generate_m1_nnue_data.sh

[[ -s "$SMOKE_DATA/train.bin" && -s "$SMOKE_DATA/validation.bin" ]] || {
  echo "Generator exited without both packed datasets in $SMOKE_DATA." >&2
  exit 1
}

echo "========== FROZEN INITIAL NETWORK ON THE SAME DATA =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --model serialized \
  --network "$NETWORK_REL" \
  --train-bin "$SMOKE_DATA/train.bin" \
  --validation-bin "$SMOKE_DATA/validation.bin" \
  --train-limit "${TRAIN_COUNT:-20000}" \
  --validation-limit "${VAL_COUNT:-5000}" \
  --batch-size "${BATCH_SIZE:-256}" \
  | tee "$SMOKE_DATA/initial_network_eval.log"

echo "========== OUTCOME-ONLY TRAINING SMOKE =========="
M1_DATA_DIR="$SMOKE_DATA" \
LAMBDA=0.0 \
RANDOM_FEN_SKIP=0 \
RESUME_FROM_NET="$NETWORK_REL" \
BATCH_SIZE="${BATCH_SIZE:-256}" \
EPOCH_SIZE="${EPOCH_SIZE:-4096}" \
VALIDATION_SIZE="${VALIDATION_SIZE:-${VAL_COUNT:-5000}}" \
EPOCHS="${EPOCHS:-1}" \
TORCH_THREADS="${TORCH_THREADS:-4}" \
bash scripts/train_m1_nnue.sh smoke

echo "========== LOCATE THIS SMOKE RUN =========="
mapfile -t RUNS < <(find "$SMOKE_DATA/logs" -mindepth 1 -maxdepth 1 -type d -name '*-smoke-*' -print | sort)
if [[ "${#RUNS[@]}" -ne 1 ]]; then
  echo "Expected exactly one smoke run under $SMOKE_DATA/logs; found ${#RUNS[@]}." >&2
  printf '  %s\n' "${RUNS[@]}" >&2
  exit 1
fi
RUN_SMOKE="${RUNS[0]}"
[[ -d "$RUN_SMOKE" ]] || { echo "Smoke run directory missing: $RUN_SMOKE" >&2; exit 1; }

echo "========== SMOKE RUN INSPECTION =========="
"$PYTHON" scripts/inspect_m1_training_run.py --run-dir "$RUN_SMOKE"

echo "========== OUTCOME TARGET EVALUATION =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$RUN_SMOKE" \
  --network "$SMOKE_DATA/augmentchess-m1.nnue" \
  --train-bin "$SMOKE_DATA/train.bin" \
  --validation-bin "$SMOKE_DATA/validation.bin" \
  --train-limit "${TRAIN_COUNT:-20000}" \
  --validation-limit "${VAL_COUNT:-5000}" \
  --batch-size "${BATCH_SIZE:-256}" \
  --model both \
  | tee "$SMOKE_DATA/fine_tuned_network_eval.log"

echo "SMOKE_DATA=$SMOKE_DATA"
echo "RUN_SMOKE=$RUN_SMOKE"
