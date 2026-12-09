#!/usr/bin/env bash
# Rebuild a traceable M1 bootstrap network from scratch, then train it on
# M1-NNUE-driven self-play outcomes using disjoint train/validation layout books.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

STAMP="${M1_PIPELINE_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)-$$}"
[[ "$STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid M1_PIPELINE_STAMP: $STAMP" >&2; exit 2; }

TRAIN_BOOK="${TRAIN_BOOK:-data/m1_train.epd}"
VALIDATION_BOOK="${VALIDATION_BOOK:-$TRAIN_BOOK}"
OOD_TEST_BOOK="${OOD_TEST_BOOK:-data/m1_validation.epd}"
BOOTSTRAP_DATA_DIR="${BOOTSTRAP_DATA_DIR:-training_data/m1/retrain_${STAMP}_bootstrap}"
OUTCOME_DATA_DIR="${OUTCOME_DATA_DIR:-training_data/m1/retrain_${STAMP}_outcome}"

BOOTSTRAP_TRAIN_COUNT="${BOOTSTRAP_TRAIN_COUNT:-1000000}"
BOOTSTRAP_VAL_COUNT="${BOOTSTRAP_VAL_COUNT:-100000}"
OUTCOME_TRAIN_COUNT="${OUTCOME_TRAIN_COUNT:-1000000}"
OUTCOME_VAL_COUNT="${OUTCOME_VAL_COUNT:-100000}"
BOOTSTRAP_DEPTH="${BOOTSTRAP_DEPTH:-6}"
OUTCOME_DEPTH="${OUTCOME_DEPTH:-6}"
BATCH_SIZE="${BATCH_SIZE:-2048}"
EPOCHS="${EPOCHS:-5}"
GENERATOR_THREADS="${GENERATOR_THREADS:-8}"
TORCH_THREADS="${TORCH_THREADS:-8}"
PYTHON="${PYTHON:-$ROOT/build/variant-nnue-pytorch/env/bin/python}"

for value in "$BOOTSTRAP_TRAIN_COUNT" "$BOOTSTRAP_VAL_COUNT" "$OUTCOME_TRAIN_COUNT" \
             "$OUTCOME_VAL_COUNT" "$BOOTSTRAP_DEPTH" "$OUTCOME_DEPTH" "$BATCH_SIZE" \
             "$EPOCHS" "$GENERATOR_THREADS" "$TORCH_THREADS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done
for path in "$TRAIN_BOOK" "$VALIDATION_BOOK" "$OOD_TEST_BOOK" "$BOOTSTRAP_DATA_DIR" "$OUTCOME_DATA_DIR"; do
  [[ "$path" != /* && "$path" != *[[:space:]]* ]] || {
    echo "Paths must be repository-relative and contain no whitespace: $path" >&2; exit 2;
  }
done
[[ "$VALIDATION_BOOK" == "$TRAIN_BOOK" ]] || {
  echo "Primary outcome validation must use the same opening book as training. Use OOD_TEST_BOOK for a different layout." >&2
  exit 2
}
[[ "$OOD_TEST_BOOK" != "$TRAIN_BOOK" ]] || {
  echo "OOD_TEST_BOOK must be a distinct layout book from TRAIN_BOOK." >&2
  exit 2
}
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON. Run scripts/setup_m1_nnue_python.sh first." >&2; exit 1; }
[[ ! -e "$ROOT/$BOOTSTRAP_DATA_DIR" ]] || { echo "Refusing to overwrite $BOOTSTRAP_DATA_DIR" >&2; exit 1; }
[[ ! -e "$ROOT/$OUTCOME_DATA_DIR" ]] || { echo "Refusing to overwrite $OUTCOME_DATA_DIR" >&2; exit 1; }

mkdir -p "$ROOT/training_data/m1"
PIPELINE_LOG="$ROOT/training_data/m1/pipeline_${STAMP}.log"
exec > >(tee -a "$PIPELINE_LOG") 2>&1

echo "[pipeline] M1 clean retraining pipeline: $STAMP"
echo "[pipeline] in-domain train/validation book=$TRAIN_BOOK; OOD test book=$OOD_TEST_BOOK (reserved, not used for checkpoint selection)"
echo "[pipeline] bootstrap=$BOOTSTRAP_DATA_DIR; outcome=$OUTCOME_DATA_DIR"
echo "[pipeline] counts bootstrap=${BOOTSTRAP_TRAIN_COUNT}/${BOOTSTRAP_VAL_COUNT}, outcome=${OUTCOME_TRAIN_COUNT}/${OUTCOME_VAL_COUNT}"
echo "[pipeline] depth bootstrap=$BOOTSTRAP_DEPTH, outcome=$OUTCOME_DEPTH, batch=$BATCH_SIZE, epochs=$EPOCHS"

# Prove layout-family separation before spending time generating any data.
python3 scripts/check_m1_epd_split.py "$ROOT/$TRAIN_BOOK" "$ROOT/$OOD_TEST_BOOK"
OOD_TEST_BOOK_SHA256="$(sha256sum "$ROOT/$OOD_TEST_BOOK" | awk '{print $1}')"

# Stage 1: train a fresh M1-specific bootstrap from random initialization.
# Its internal validation uses only the training layout family; the final held-out
# validation book is not touched until Stage 2. No pre-existing .nnue is loaded.
echo "========== STAGE 1: CLEAN M1 CLASSICAL-SEARCH BOOTSTRAP =========="
M1_DATA_DIR="$BOOTSTRAP_DATA_DIR" \
TRAIN_BOOK="$TRAIN_BOOK" VALIDATION_BOOK="$TRAIN_BOOK" LAYOUT_SPLIT_MODE=same_family_internal \
TRAIN_COUNT="$BOOTSTRAP_TRAIN_COUNT" VAL_COUNT="$BOOTSTRAP_VAL_COUNT" \
DEPTH="$BOOTSTRAP_DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="${STAMP}-bootstrap" SEARCH_USE_NNUE=false \
bash scripts/generate_m1_nnue_data.sh

M1_DATA_DIR="$BOOTSTRAP_DATA_DIR" LAMBDA=1.0 RESUME_FROM_NET= \
BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$BOOTSTRAP_TRAIN_COUNT" \
VALIDATION_SIZE="$BOOTSTRAP_VAL_COUNT" EPOCHS="$EPOCHS" \
TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
bash scripts/train_m1_nnue.sh full

BOOTSTRAP_NET="$BOOTSTRAP_DATA_DIR/augmentchess-m1.nnue"
[[ -s "$ROOT/$BOOTSTRAP_NET" ]] || { echo "Bootstrap network missing: $BOOTSTRAP_NET" >&2; exit 1; }
BOOTSTRAP_RUNS=("$ROOT/$BOOTSTRAP_DATA_DIR"/logs/*-full-*)
[[ "${#BOOTSTRAP_RUNS[@]}" -eq 1 && -d "${BOOTSTRAP_RUNS[0]}" ]] || {
  echo "Expected exactly one bootstrap training run under $BOOTSTRAP_DATA_DIR/logs" >&2; exit 1;
}
BOOTSTRAP_RUN="${BOOTSTRAP_RUNS[0]}"
BOOTSTRAP_SHA256="$(sha256sum "$ROOT/$BOOTSTRAP_NET" | awk '{print $1}')"
echo "[pipeline] clean bootstrap SHA-256=$BOOTSTRAP_SHA256"
bash scripts/verify_m1_nnue_file.sh "$BOOTSTRAP_NET"

echo "========== STAGE 1B: BOOTSTRAP TARGET-FIT AUDIT =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$BOOTSTRAP_RUN" --network "$BOOTSTRAP_NET" \
  --train-bin "$BOOTSTRAP_DATA_DIR/train.bin" \
  --validation-bin "$BOOTSTRAP_DATA_DIR/validation.bin" \
  --train-limit "$BOOTSTRAP_TRAIN_COUNT" --validation-limit "$BOOTSTRAP_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --model both \
  | tee "$BOOTSTRAP_DATA_DIR/bootstrap_teacher_metrics.log"

# Stage 2: use the frozen bootstrap for independent games from the deployment layout.
# Train and primary validation share the start-layout family but use distinct seed tags.
echo "========== STAGE 2: M1-NNUE SELF-PLAY OUTCOME DATA =========="
M1_DATA_DIR="$OUTCOME_DATA_DIR" \
TRAIN_BOOK="$TRAIN_BOOK" VALIDATION_BOOK="$VALIDATION_BOOK" LAYOUT_SPLIT_MODE=same_family_internal \
TRAIN_COUNT="$OUTCOME_TRAIN_COUNT" VAL_COUNT="$OUTCOME_VAL_COUNT" \
DEPTH="$OUTCOME_DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="${STAMP}-outcome" SEARCH_USE_NNUE=true \
SEARCH_EVAL_FILE="$BOOTSTRAP_NET" \
bash scripts/generate_m1_nnue_data.sh

OUTCOME_TRAIN_BIN="$OUTCOME_DATA_DIR/train.bin"
OUTCOME_VALIDATION_BIN="$OUTCOME_DATA_DIR/validation.bin"

# Baseline and candidate are evaluated on the exact same held-out outcome records.
echo "========== STAGE 3: FROZEN BOOTSTRAP ON OUTCOME VALIDATION SET =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --model serialized --network "$BOOTSTRAP_NET" \
  --train-bin "$OUTCOME_TRAIN_BIN" --validation-bin "$OUTCOME_VALIDATION_BIN" \
  --train-limit "$OUTCOME_TRAIN_COUNT" --validation-limit "$OUTCOME_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" | tee "$OUTCOME_DATA_DIR/bootstrap_outcome_metrics.log"

# Stage 4: outcome-only fine-tuning. lambda=0 makes the game-result loss the
# complete objective; the fixed bootstrap is the explicit weight initialization.
echo "========== STAGE 4: M1 OUTCOME-ONLY RETRAINING =========="
M1_DATA_DIR="$OUTCOME_DATA_DIR" LAMBDA=0.0 RESUME_FROM_NET="$BOOTSTRAP_NET" \
BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$OUTCOME_TRAIN_COUNT" \
VALIDATION_SIZE="$OUTCOME_VAL_COUNT" EPOCHS="$EPOCHS" \
TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
bash scripts/train_m1_nnue.sh full

OUTCOME_NET="$OUTCOME_DATA_DIR/augmentchess-m1.nnue"
[[ -s "$ROOT/$OUTCOME_NET" ]] || { echo "Outcome network missing: $OUTCOME_NET" >&2; exit 1; }
OUTCOME_RUNS=("$ROOT/$OUTCOME_DATA_DIR"/logs/*-full-*)
[[ "${#OUTCOME_RUNS[@]}" -eq 1 && -d "${OUTCOME_RUNS[0]}" ]] || {
  echo "Expected exactly one outcome training run under $OUTCOME_DATA_DIR/logs" >&2; exit 1;
}
OUTCOME_RUN="${OUTCOME_RUNS[0]}"
OUTCOME_SHA256="$(sha256sum "$ROOT/$OUTCOME_NET" | awk '{print $1}')"

# Report checkpoint and serialized model against the same complete validation split.
echo "========== STAGE 5: OUTCOME MODEL EVALUATION =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$OUTCOME_RUN" --network "$OUTCOME_NET" \
  --train-bin "$OUTCOME_TRAIN_BIN" --validation-bin "$OUTCOME_VALIDATION_BIN" \
  --train-limit "$OUTCOME_TRAIN_COUNT" --validation-limit "$OUTCOME_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --model both \
  | tee "$OUTCOME_DATA_DIR/outcome_model_metrics.log"

cat > "$ROOT/$OUTCOME_DATA_DIR/pipeline_manifest.txt" <<EOF
pipeline_stamp=$STAMP
train_book=$TRAIN_BOOK
validation_book=$VALIDATION_BOOK
validation_layout_split_mode=same_family_internal
ood_test_book=$OOD_TEST_BOOK
ood_test_book_sha256=$OOD_TEST_BOOK_SHA256
ood_test_generated=false
bootstrap_data_dir=$BOOTSTRAP_DATA_DIR
bootstrap_run_dir=${BOOTSTRAP_RUN#"$ROOT/"}
bootstrap_network=$BOOTSTRAP_NET
bootstrap_network_sha256=$BOOTSTRAP_SHA256
outcome_data_dir=$OUTCOME_DATA_DIR
outcome_run_dir=${OUTCOME_RUN#"$ROOT/"}
outcome_network=$OUTCOME_NET
outcome_network_sha256=$OUTCOME_SHA256
bootstrap_train_count=$BOOTSTRAP_TRAIN_COUNT
bootstrap_validation_count=$BOOTSTRAP_VAL_COUNT
outcome_train_count=$OUTCOME_TRAIN_COUNT
outcome_validation_count=$OUTCOME_VAL_COUNT
bootstrap_depth=$BOOTSTRAP_DEPTH
outcome_depth=$OUTCOME_DEPTH
batch_size=$BATCH_SIZE
epochs=$EPOCHS
lambda_bootstrap=1.0
lambda_outcome=0.0
bootstrap_search_use_nnue=false
outcome_search_use_nnue=true
EOF
sha256sum "$ROOT/$OUTCOME_DATA_DIR"/pipeline_manifest.txt "$ROOT/$OUTCOME_DATA_DIR"/train.bin \
  "$ROOT/$OUTCOME_DATA_DIR"/validation.bin "$ROOT/$BOOTSTRAP_NET" "$ROOT/$OUTCOME_NET" \
  > "$ROOT/$OUTCOME_DATA_DIR/pipeline_artifacts.sha256"

echo "========== M1 RETRAIN PIPELINE COMPLETE =========="
echo "Bootstrap network: $BOOTSTRAP_NET ($BOOTSTRAP_SHA256)"
echo "Bootstrap run: ${BOOTSTRAP_RUN#"$ROOT/"}"
echo "Outcome network: $OUTCOME_NET ($OUTCOME_SHA256)"
echo "Outcome run: ${OUTCOME_RUN#"$ROOT/"}"
echo "Metrics: $OUTCOME_DATA_DIR/bootstrap_outcome_metrics.log and $OUTCOME_DATA_DIR/outcome_model_metrics.log"
echo "Primary validation uses the deployment layout; OOD book is reserved and was not used for checkpoint selection: $OOD_TEST_BOOK"
echo "Manifest: $OUTCOME_DATA_DIR/pipeline_manifest.txt"
echo "Full log: ${PIPELINE_LOG#"$ROOT/"}"
echo "[promotion] Do not promote unless outcome validation MSE improves over both the frozen bootstrap and constant-mean baselines; then run matched-color engine matches."
