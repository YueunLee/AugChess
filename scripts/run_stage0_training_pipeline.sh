#!/usr/bin/env bash
# Bootstrap (classical search targets) -> outcome-only retraining -> OOD evaluation.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODE="${1:-full}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
PYTHON="${PYTHON:-$TRAINER_DIR/env/bin/python}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
STAMP="${STAGE0_RUN_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID}"
LAYOUT_SEED="${STAGE0_LAYOUT_SEED:-20261212}"
GENERATOR_THREADS="${GENERATOR_THREADS:-8}"
TORCH_THREADS="${TORCH_THREADS:-8}"
EVAL_BATCH_SIZE="${EVAL_BATCH_SIZE:-1024}"
TRAINER_EPOCHS="${EPOCHS:-5}"

case "$MODE" in
  smoke)
    TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-4}"
    OOD_LAYOUTS="${OOD_LAYOUTS:-2}"
    BOOT_TRAIN_COUNT="${BOOT_TRAIN_COUNT:-20000}"
    BOOT_VAL_COUNT="${BOOT_VAL_COUNT:-5000}"
    OUTCOME_TRAIN_COUNT="${OUTCOME_TRAIN_COUNT:-20000}"
    OUTCOME_VAL_COUNT="${OUTCOME_VAL_COUNT:-5000}"
    OOD_VAL_COUNT="${OOD_VAL_COUNT:-5000}"
    DEPTH="${DEPTH:-4}"
    BATCH_SIZE="${BATCH_SIZE:-256}"
    BOOT_EPOCH_SIZE="${BOOT_EPOCH_SIZE:-4096}"
    OUTCOME_EPOCH_SIZE="${OUTCOME_EPOCH_SIZE:-4096}"
    TRAINER_EPOCHS="${EPOCHS:-1}"
    TRAIN_MODE=smoke
    ;;
  full)
    TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-128}"
    OOD_LAYOUTS="${OOD_LAYOUTS:-32}"
    BOOT_TRAIN_COUNT="${BOOT_TRAIN_COUNT:-2000000}"
    BOOT_VAL_COUNT="${BOOT_VAL_COUNT:-200000}"
    OUTCOME_TRAIN_COUNT="${OUTCOME_TRAIN_COUNT:-5000000}"
    OUTCOME_VAL_COUNT="${OUTCOME_VAL_COUNT:-500000}"
    OOD_VAL_COUNT="${OOD_VAL_COUNT:-500000}"
    DEPTH="${DEPTH:-8}"
    BATCH_SIZE="${BATCH_SIZE:-2048}"
    BOOT_EPOCH_SIZE="${BOOT_EPOCH_SIZE:-2000000}"
    OUTCOME_EPOCH_SIZE="${OUTCOME_EPOCH_SIZE:-5000000}"
    TRAIN_MODE=full
    ;;
  *)
    echo "Usage: $0 [smoke|full]" >&2
    exit 2
    ;;
esac

[[ "$STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid STAGE0_RUN_STAMP." >&2; exit 2; }
for value in "$TRAIN_LAYOUTS" "$OOD_LAYOUTS" "$BOOT_TRAIN_COUNT" "$BOOT_VAL_COUNT" \
  "$OUTCOME_TRAIN_COUNT" "$OUTCOME_VAL_COUNT" "$OOD_VAL_COUNT" "$DEPTH" \
  "$BATCH_SIZE" "$BOOT_EPOCH_SIZE" "$OUTCOME_EPOCH_SIZE" "$GENERATOR_THREADS" "$TORCH_THREADS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got $value" >&2; exit 2; }
done
[[ "$TRAIN_LAYOUTS" -ge 2 && "$OOD_LAYOUTS" -ge 2 ]] || {
  echo "At least two train and two OOD layout families are required." >&2; exit 2;
}
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON" >&2; exit 1; }
[[ -x "$TOOLS_BIN" && -x "$ENGINE_BIN" ]] || {
  echo "Run scripts/setup_stage0_nnue.sh first; Stage 0 generator/runtime binary is missing." >&2
  exit 1
}
[[ ! -e "$ROOT/training_data/stage0/pipelines/$STAMP" ]] || {
  echo "Pipeline output already exists; choose a new STAGE0_RUN_STAMP." >&2; exit 1;
}

PIPELINE_REL="training_data/stage0/pipelines/$STAMP"
LAYOUT_REL="$PIPELINE_REL/layouts"
BOOT_DATA_REL="$PIPELINE_REL/bootstrap"
OUTCOME_DATA_REL="$PIPELINE_REL/outcome"
OOD_DATA_REL="$PIPELINE_REL/ood"
mkdir -p "$ROOT/$PIPELINE_REL"
LOG="$PIPELINE_REL/pipeline.log"
exec > >(tee -a "$ROOT/$LOG") 2>&1

echo "========== STAGE 0 PIPELINE =========="
echo "mode=$MODE stamp=$STAMP"
echo "pieces=16 (6 orthodox + 10 Stage 0); maximum_pieces=32"
echo "bootstrap=$BOOT_TRAIN_COUNT/$BOOT_VAL_COUNT; outcome=$OUTCOME_TRAIN_COUNT/$OUTCOME_VAL_COUNT; OOD=$OOD_VAL_COUNT"
echo "lambda: bootstrap=1.0 (search-score targets), outcome=0.0 (game-result targets)"

echo "========== VERIFY ENGINE AND VARIANT =========="
bash scripts/verify_stage0_runtime.sh

echo "========== GENERATE ENGINE-VALIDATED TRAIN/OOD LAYOUT BOOKS =========="
python3 scripts/generate_stage0_layout_books.py \
  --output-dir "$LAYOUT_REL" \
  --train-layouts "$TRAIN_LAYOUTS" --ood-layouts "$OOD_LAYOUTS" \
  --seed "$LAYOUT_SEED" \
  --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" \
  --variant-config variants/augmentchess_stage0_nnue.ini

TRAIN_BOOK="$LAYOUT_REL/train.epd"
OOD_BOOK="$LAYOUT_REL/ood.epd"

echo "========== STAGE 1: GENERATE CLASSICAL-SEARCH BOOTSTRAP TARGETS =========="
STAGE0_DATA_DIR="$BOOT_DATA_REL" \
TRAIN_BOOK="$TRAIN_BOOK" VALIDATION_BOOK="$TRAIN_BOOK" \
LAYOUT_SPLIT_MODE=same_book_independent_games \
TRAIN_COUNT="$BOOT_TRAIN_COUNT" VAL_COUNT="$BOOT_VAL_COUNT" \
DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="$STAMP-bootstrap" SEARCH_USE_NNUE=false \
  bash scripts/generate_stage0_nnue_data.sh

echo "========== STAGE 1: TRAIN BOOTSTRAP NNUE (lambda=1.0) =========="
STAGE0_DATA_DIR="$BOOT_DATA_REL" LAMBDA=1.0 RESUME_FROM_NET= \
BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$BOOT_EPOCH_SIZE" \
VALIDATION_SIZE="$BOOT_VAL_COUNT" EPOCHS="$TRAINER_EPOCHS" \
TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
  bash scripts/train_stage0_nnue.sh "$TRAIN_MODE"
BOOTSTRAP_NET="$BOOT_DATA_REL/augmentchess-stage0.nnue"
[[ -s "$ROOT/$BOOTSTRAP_NET" ]] || { echo "Bootstrap network missing: $BOOTSTRAP_NET" >&2; exit 1; }
bash scripts/verify_stage0_nnue_file.sh "$BOOTSTRAP_NET" "$PIPELINE_REL/bootstrap_preflight.log"

echo "========== STAGE 1B: BOOTSTRAP TARGET-FIT DIAGNOSTICS =========="
"$PYTHON" scripts/evaluate_stage0_nnue_targets.py \
  --model serialized --network "$BOOTSTRAP_NET" \
  --train-bin "$BOOT_DATA_REL/train.bin" --validation-bin "$BOOT_DATA_REL/validation.bin" \
  --train-limit "$BOOT_TRAIN_COUNT" --validation-limit "$BOOT_VAL_COUNT" \
  --batch-size "$EVAL_BATCH_SIZE" --trainer-dir "$TRAINER_DIR" \
  | tee "$ROOT/$BOOT_DATA_REL/bootstrap_metrics.log"

echo "========== STAGE 2: GENERATE NNUE-SELF-PLAY OUTCOME TARGETS =========="
STAGE0_DATA_DIR="$OUTCOME_DATA_REL" \
TRAIN_BOOK="$TRAIN_BOOK" VALIDATION_BOOK="$TRAIN_BOOK" \
LAYOUT_SPLIT_MODE=same_book_independent_games \
TRAIN_COUNT="$OUTCOME_TRAIN_COUNT" VAL_COUNT="$OUTCOME_VAL_COUNT" \
DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="$STAMP-outcome" SEARCH_USE_NNUE=true \
SEARCH_EVAL_FILE="$BOOTSTRAP_NET" \
  bash scripts/generate_stage0_nnue_data.sh

echo "========== STAGE 3: OUTCOME-ONLY RETRAINING (lambda=0.0) =========="
STAGE0_DATA_DIR="$OUTCOME_DATA_REL" LAMBDA=0.0 RESUME_FROM_NET="$BOOTSTRAP_NET" \
BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$OUTCOME_EPOCH_SIZE" \
VALIDATION_SIZE="$OUTCOME_VAL_COUNT" EPOCHS="$TRAINER_EPOCHS" \
TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
  bash scripts/train_stage0_nnue.sh "$TRAIN_MODE"
OUTCOME_NET="$OUTCOME_DATA_REL/augmentchess-stage0.nnue"
[[ -s "$ROOT/$OUTCOME_NET" ]] || { echo "Outcome network missing: $OUTCOME_NET" >&2; exit 1; }
bash scripts/verify_stage0_nnue_file.sh "$OUTCOME_NET" "$PIPELINE_REL/outcome_preflight.log"

echo "========== STAGE 3B: IN-DOMAIN OUTCOME MODEL DIAGNOSTICS =========="
"$PYTHON" scripts/evaluate_stage0_nnue_targets.py \
  --model serialized --network "$OUTCOME_NET" \
  --train-bin "$OUTCOME_DATA_REL/train.bin" --validation-bin "$OUTCOME_DATA_REL/validation.bin" \
  --train-limit "$OUTCOME_TRAIN_COUNT" --validation-limit "$OUTCOME_VAL_COUNT" \
  --batch-size "$EVAL_BATCH_SIZE" --trainer-dir "$TRAINER_DIR" \
  | tee "$ROOT/$OUTCOME_DATA_REL/outcome_metrics.log"

echo "========== STAGE 4: GENERATE HELD-OUT OOD TARGETS =========="
STAGE0_DATA_DIR="$OOD_DATA_REL" \
TRAIN_BOOK="$OOD_BOOK" VALIDATION_BOOK="$OOD_BOOK" \
LAYOUT_SPLIT_MODE=same_book_independent_games \
TRAIN_COUNT=1 VAL_COUNT="$OOD_VAL_COUNT" \
DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="$STAMP-ood" SEARCH_USE_NNUE=true \
SEARCH_EVAL_FILE="$BOOTSTRAP_NET" \
  bash scripts/generate_stage0_nnue_data.sh

echo "========== STAGE 5: HELD-OUT OOD EVALUATION =========="
"$PYTHON" scripts/evaluate_stage0_nnue_targets.py \
  --model serialized --network "$BOOTSTRAP_NET" \
  --train-bin "$OOD_DATA_REL/train.bin" --validation-bin "$OOD_DATA_REL/validation.bin" \
  --train-limit 1 --validation-limit "$OOD_VAL_COUNT" \
  --batch-size "$EVAL_BATCH_SIZE" --trainer-dir "$TRAINER_DIR" \
  | tee "$ROOT/$OOD_DATA_REL/bootstrap_ood_metrics.log"
"$PYTHON" scripts/evaluate_stage0_nnue_targets.py \
  --model serialized --network "$OUTCOME_NET" \
  --train-bin "$OOD_DATA_REL/train.bin" --validation-bin "$OOD_DATA_REL/validation.bin" \
  --train-limit 1 --validation-limit "$OOD_VAL_COUNT" \
  --batch-size "$EVAL_BATCH_SIZE" --trainer-dir "$TRAINER_DIR" \
  | tee "$ROOT/$OOD_DATA_REL/outcome_ood_metrics.log"

mkdir -p "$ROOT/training_data/stage0"
cp "$ROOT/$OUTCOME_NET" "$ROOT/training_data/stage0/augmentchess-stage0.nnue"
FINAL_NET="training_data/stage0/augmentchess-stage0.nnue"
FINAL_SHA256="$(sha256sum "$ROOT/$FINAL_NET" | awk '{print $1}')"
cat > "$ROOT/$PIPELINE_REL/pipeline_manifest.txt" <<EOF
variant=augmentchess-stage0
stamp=$STAMP
layout_seed=$LAYOUT_SEED
train_layout_families=$TRAIN_LAYOUTS
ood_layout_families=$OOD_LAYOUTS
bootstrap_data=$BOOT_DATA_REL
bootstrap_network=$BOOTSTRAP_NET
bootstrap_network_sha256=$(sha256sum "$ROOT/$BOOTSTRAP_NET" | awk '{print $1}')
outcome_data=$OUTCOME_DATA_REL
outcome_network=$OUTCOME_NET
outcome_network_sha256=$(sha256sum "$ROOT/$OUTCOME_NET" | awk '{print $1}')
ood_data=$OOD_DATA_REL
ood_validation_sha256=$(sha256sum "$ROOT/$OOD_DATA_REL/validation.bin" | awk '{print $1}')
final_network=$FINAL_NET
final_network_sha256=$FINAL_SHA256
bootstrap_lambda=1.0
outcome_lambda=0.0
bootstrap_search_use_nnue=false
outcome_search_use_nnue=true
ood_search_use_nnue=true
piece_types=16
max_pieces=32
feature_set=HalfKAv2^
EOF
sha256sum "$ROOT/$PIPELINE_REL/pipeline_manifest.txt" "$ROOT/$FINAL_NET" > "$ROOT/$PIPELINE_REL/artifacts.sha256"
bash scripts/verify_stage0_nnue_file.sh "$FINAL_NET" "$PIPELINE_REL/final_preflight.log"

echo "========== STAGE 0 TRAINING PIPELINE COMPLETE =========="
echo "Final network: $FINAL_NET ($FINAL_SHA256)"
echo "Bootstrap diagnostics: $BOOT_DATA_REL/bootstrap_metrics.log"
echo "Outcome diagnostics: $OUTCOME_DATA_REL/outcome_metrics.log"
echo "OOD diagnostics: $OOD_DATA_REL/outcome_ood_metrics.log"
echo "Pipeline manifest: $PIPELINE_REL/pipeline_manifest.txt"
