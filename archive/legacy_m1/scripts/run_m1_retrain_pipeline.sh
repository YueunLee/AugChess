#!/usr/bin/env bash
# Rebuild M1 bootstrap/outcome NNUE on diverse, engine-validated M1 layouts.
# Primary validation uses independent games over the same layout pool.
# A separate unseen-layout book is evaluated only after training.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STAMP=${M1_PIPELINE_STAMP:-}
if [[ -z "$STAMP" ]]; then STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID"; fi
[[ "$STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid M1_PIPELINE_STAMP: $STAMP" >&2; exit 2; }

TRAIN_BOOK=${TRAIN_BOOK:-data/m1_train.epd}
VALIDATION_BOOK=${VALIDATION_BOOK:-$TRAIN_BOOK}
OOD_TEST_BOOK=${OOD_TEST_BOOK:-data/m1_validation.epd}
BOOTSTRAP_DATA_DIR=${BOOTSTRAP_DATA_DIR:-training_data/m1/retrain_$STAMP-bootstrap}
OUTCOME_DATA_DIR=${OUTCOME_DATA_DIR:-training_data/m1/retrain_$STAMP-outcome}
OOD_DATA_DIR=${OOD_DATA_DIR:-training_data/m1/retrain_$STAMP-ood}
LAYOUT_BOOK_MANIFEST=${LAYOUT_BOOK_MANIFEST:-}

BOOTSTRAP_TRAIN_COUNT=${BOOTSTRAP_TRAIN_COUNT:-1000000}
BOOTSTRAP_VAL_COUNT=${BOOTSTRAP_VAL_COUNT:-100000}
OUTCOME_TRAIN_COUNT=${OUTCOME_TRAIN_COUNT:-1000000}
OUTCOME_VAL_COUNT=${OUTCOME_VAL_COUNT:-100000}
OUTCOME_OOD_TRAIN_COUNT=${OUTCOME_OOD_TRAIN_COUNT:-100000}
OUTCOME_OOD_VAL_COUNT=${OUTCOME_OOD_VAL_COUNT:-100000}
BOOTSTRAP_DEPTH=${BOOTSTRAP_DEPTH:-6}
OUTCOME_DEPTH=${OUTCOME_DEPTH:-6}
BATCH_SIZE=${BATCH_SIZE:-2048}
EPOCHS=${EPOCHS:-5}
GENERATOR_THREADS=${GENERATOR_THREADS:-8}
TORCH_THREADS=${TORCH_THREADS:-8}
MIN_TRAIN_LAYOUTS=${MIN_TRAIN_LAYOUTS:-64}
MIN_OOD_LAYOUTS=${MIN_OOD_LAYOUTS:-32}
PYTHON=${PYTHON:-$ROOT/build/variant-nnue-pytorch/env/bin/python}

for value in "$BOOTSTRAP_TRAIN_COUNT" "$BOOTSTRAP_VAL_COUNT" "$OUTCOME_TRAIN_COUNT" \
             "$OUTCOME_VAL_COUNT" "$OUTCOME_OOD_TRAIN_COUNT" "$OUTCOME_OOD_VAL_COUNT" \
             "$BOOTSTRAP_DEPTH" "$OUTCOME_DEPTH" "$BATCH_SIZE" "$EPOCHS" \
             "$GENERATOR_THREADS" "$TORCH_THREADS" "$MIN_TRAIN_LAYOUTS" "$MIN_OOD_LAYOUTS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done

for path in "$TRAIN_BOOK" "$VALIDATION_BOOK" "$OOD_TEST_BOOK" "$BOOTSTRAP_DATA_DIR" \
            "$OUTCOME_DATA_DIR" "$OOD_DATA_DIR"; do
  [[ "$path" != /* && "$path" != *[[:space:]]* ]] || {
    echo "Paths must be repository-relative and contain no whitespace: $path" >&2; exit 2;
  }
done
[[ "$VALIDATION_BOOK" == "$TRAIN_BOOK" ]] || {
  echo "Primary validation must use the same diverse layout book as training." >&2
  exit 2
}
[[ "$OOD_TEST_BOOK" != "$TRAIN_BOOK" ]] || {
  echo "OOD_TEST_BOOK must be a distinct, unseen-layout book." >&2
  exit 2
}
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON. Run scripts/setup_m1_nnue_python.sh first." >&2; exit 1; }
for path in "$BOOTSTRAP_DATA_DIR" "$OUTCOME_DATA_DIR" "$OOD_DATA_DIR"; do
  [[ ! -e "$ROOT/$path" ]] || { echo "Refusing to overwrite $path" >&2; exit 1; }
done
[[ -f "$ROOT/$TRAIN_BOOK" && -f "$ROOT/$OOD_TEST_BOOK" ]] || {
  echo "M1 layout books are missing: train=$TRAIN_BOOK OOD=$OOD_TEST_BOOK" >&2
  exit 1
}
if [[ -n "$LAYOUT_BOOK_MANIFEST" ]]; then
  [[ -s "$ROOT/$LAYOUT_BOOK_MANIFEST" ]] || {
    echo "Layout generation manifest missing: $LAYOUT_BOOK_MANIFEST" >&2; exit 1;
  }
fi

mkdir -p "$ROOT/training_data/m1"
PIPELINE_LOG="$ROOT/training_data/m1/pipeline_$STAMP.log"
exec > >(tee -a "$PIPELINE_LOG") 2>&1

echo "[pipeline] M1 diverse retraining: $STAMP"
echo "[pipeline] train/primary-validation book=$TRAIN_BOOK (independent seeds)"
echo "[pipeline] held-out OOD book=$OOD_TEST_BOOK (not used for checkpoint selection)"
echo "[pipeline] bootstrap=$BOOTSTRAP_DATA_DIR; outcome=$OUTCOME_DATA_DIR; OOD=$OOD_DATA_DIR"
echo "[pipeline] layouts minimum train=$MIN_TRAIN_LAYOUTS OOD=$MIN_OOD_LAYOUTS"
echo "[pipeline] counts bootstrap=$BOOTSTRAP_TRAIN_COUNT/$BOOTSTRAP_VAL_COUNT, outcome=$OUTCOME_TRAIN_COUNT/$OUTCOME_VAL_COUNT, OOD=$OUTCOME_OOD_TRAIN_COUNT/$OUTCOME_OOD_VAL_COUNT"
echo "[pipeline] depth bootstrap=$BOOTSTRAP_DEPTH, outcome=$OUTCOME_DEPTH, batch=$BATCH_SIZE, epochs=$EPOCHS"

python3 scripts/check_m1_epd_split.py \
  --min-train-layouts "$MIN_TRAIN_LAYOUTS" \
  --min-validation-layouts "$MIN_OOD_LAYOUTS" \
  "$ROOT/$TRAIN_BOOK" "$ROOT/$OOD_TEST_BOOK"
TRAIN_BOOK_SHA256="$(sha256sum "$ROOT/$TRAIN_BOOK" | awk '{print $1}')"
OOD_TEST_BOOK_SHA256="$(sha256sum "$ROOT/$OOD_TEST_BOOK" | awk '{print $1}')"
TRAIN_LAYOUT_FAMILIES="$(python3 - "$ROOT/$TRAIN_BOOK" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
from check_m1_epd_split import load_layout_families
print(len(load_layout_families(Path(sys.argv[1]))))
PY
)"
OOD_LAYOUT_FAMILIES="$(python3 - "$ROOT/$OOD_TEST_BOOK" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
from check_m1_epd_split import load_layout_families
print(len(load_layout_families(Path(sys.argv[1]))))
PY
)"

echo "========== STAGE 1: DIVERSE M1 CLASSICAL-SEARCH BOOTSTRAP DATA =========="
M1_DATA_DIR="$BOOTSTRAP_DATA_DIR" \
TRAIN_BOOK="$TRAIN_BOOK" VALIDATION_BOOK="$TRAIN_BOOK" LAYOUT_SPLIT_MODE=same_book_independent_games \
TRAIN_COUNT="$BOOTSTRAP_TRAIN_COUNT" VAL_COUNT="$BOOTSTRAP_VAL_COUNT" \
DEPTH="$BOOTSTRAP_DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="$STAMP-bootstrap" SEARCH_USE_NNUE=false \
bash scripts/generate_m1_nnue_data.sh

M1_DATA_DIR="$BOOTSTRAP_DATA_DIR" LAMBDA=1.0 RESUME_FROM_NET= \
BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$BOOTSTRAP_TRAIN_COUNT" \
VALIDATION_SIZE="$BOOTSTRAP_VAL_COUNT" EPOCHS="$EPOCHS" \
TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
bash scripts/train_m1_nnue.sh full

BOOTSTRAP_NET="$BOOTSTRAP_DATA_DIR/augmentchess-m1.nnue"
[[ -s "$ROOT/$BOOTSTRAP_NET" ]] || { echo "Bootstrap network missing: $BOOTSTRAP_NET" >&2; exit 1; }
BOOTSTRAP_RUN_COUNT="$(find "$ROOT/$BOOTSTRAP_DATA_DIR/logs" -mindepth 1 -maxdepth 1 -type d -name '*-full-*' | wc -l)"
[[ "$BOOTSTRAP_RUN_COUNT" -eq 1 ]] || {
  echo "Expected exactly one bootstrap training run under $BOOTSTRAP_DATA_DIR/logs" >&2; exit 1;
}
BOOTSTRAP_RUN="$(find "$ROOT/$BOOTSTRAP_DATA_DIR/logs" -mindepth 1 -maxdepth 1 -type d -name '*-full-*' -print -quit)"
BOOTSTRAP_SHA256="$(sha256sum "$ROOT/$BOOTSTRAP_NET" | awk '{print $1}')"
echo "[pipeline] diverse bootstrap SHA-256=$BOOTSTRAP_SHA256"
bash scripts/verify_m1_nnue_file.sh "$BOOTSTRAP_NET"

echo "========== STAGE 1B: BOOTSTRAP TARGET-FIT AUDIT =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$BOOTSTRAP_RUN" --network "$BOOTSTRAP_NET" \
  --train-bin "$BOOTSTRAP_DATA_DIR/train.bin" \
  --validation-bin "$BOOTSTRAP_DATA_DIR/validation.bin" \
  --train-limit "$BOOTSTRAP_TRAIN_COUNT" --validation-limit "$BOOTSTRAP_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --model both \
  | tee "$BOOTSTRAP_DATA_DIR/bootstrap_teacher_metrics.log"

echo "========== STAGE 2: DIVERSE M1-NNUE SELF-PLAY OUTCOME DATA =========="
M1_DATA_DIR="$OUTCOME_DATA_DIR" \
TRAIN_BOOK="$TRAIN_BOOK" VALIDATION_BOOK="$VALIDATION_BOOK" LAYOUT_SPLIT_MODE=same_book_independent_games \
TRAIN_COUNT="$OUTCOME_TRAIN_COUNT" VAL_COUNT="$OUTCOME_VAL_COUNT" \
DEPTH="$OUTCOME_DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="$STAMP-outcome" SEARCH_USE_NNUE=true \
SEARCH_EVAL_FILE="$BOOTSTRAP_NET" \
bash scripts/generate_m1_nnue_data.sh

OUTCOME_TRAIN_BIN="$OUTCOME_DATA_DIR/train.bin"
OUTCOME_VALIDATION_BIN="$OUTCOME_DATA_DIR/validation.bin"
cp "$ROOT/$TRAIN_BOOK" "$ROOT/$OUTCOME_DATA_DIR/train_layouts.epd"
cp "$ROOT/$OOD_TEST_BOOK" "$ROOT/$OUTCOME_DATA_DIR/ood_layouts.epd"
if [[ -n "$LAYOUT_BOOK_MANIFEST" ]]; then
  cp "$ROOT/$LAYOUT_BOOK_MANIFEST" "$ROOT/$OUTCOME_DATA_DIR/layout_books.json"
fi

echo "========== STAGE 3: FROZEN BOOTSTRAP ON DIVERSE IN-DOMAIN VALIDATION =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$BOOTSTRAP_RUN" --network "$BOOTSTRAP_NET" --model both \
  --train-bin "$OUTCOME_TRAIN_BIN" --validation-bin "$OUTCOME_VALIDATION_BIN" \
  --train-limit "$OUTCOME_TRAIN_COUNT" --validation-limit "$OUTCOME_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --random-fen-skipping 0 \
  | tee "$OUTCOME_DATA_DIR/bootstrap_outcome_metrics.log"

echo "========== STAGE 4: DIVERSE OUTCOME-ONLY RETRAINING =========="
M1_DATA_DIR="$OUTCOME_DATA_DIR" LAMBDA=0.0 RESUME_FROM_NET="$BOOTSTRAP_NET" \
BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$OUTCOME_TRAIN_COUNT" \
VALIDATION_SIZE="$OUTCOME_VAL_COUNT" EPOCHS="$EPOCHS" \
TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
bash scripts/train_m1_nnue.sh full

OUTCOME_NET="$OUTCOME_DATA_DIR/augmentchess-m1.nnue"
[[ -s "$ROOT/$OUTCOME_NET" ]] || { echo "Outcome network missing: $OUTCOME_NET" >&2; exit 1; }
OUTCOME_RUN_COUNT="$(find "$ROOT/$OUTCOME_DATA_DIR/logs" -mindepth 1 -maxdepth 1 -type d -name '*-full-*' | wc -l)"
[[ "$OUTCOME_RUN_COUNT" -eq 1 ]] || {
  echo "Expected exactly one outcome training run under $OUTCOME_DATA_DIR/logs" >&2; exit 1;
}
OUTCOME_RUN="$(find "$ROOT/$OUTCOME_DATA_DIR/logs" -mindepth 1 -maxdepth 1 -type d -name '*-full-*' -print -quit)"
OUTCOME_SHA256="$(sha256sum "$ROOT/$OUTCOME_NET" | awk '{print $1}')"

echo "========== STAGE 5: OUTCOME MODEL IN-DOMAIN VALIDATION =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$OUTCOME_RUN" --network "$OUTCOME_NET" \
  --train-bin "$OUTCOME_TRAIN_BIN" --validation-bin "$OUTCOME_VALIDATION_BIN" \
  --train-limit "$OUTCOME_TRAIN_COUNT" --validation-limit "$OUTCOME_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --random-fen-skipping 0 \
  --model both \
  | tee "$OUTCOME_DATA_DIR/outcome_model_metrics.log"

echo "========== STAGE 6: HELD-OUT DIVERSE OOD DATA =========="
M1_DATA_DIR="$OOD_DATA_DIR" \
TRAIN_BOOK="$OOD_TEST_BOOK" VALIDATION_BOOK="$OOD_TEST_BOOK" \
LAYOUT_SPLIT_MODE=same_book_independent_games \
TRAIN_COUNT="$OUTCOME_OOD_TRAIN_COUNT" VAL_COUNT="$OUTCOME_OOD_VAL_COUNT" \
DEPTH="$OUTCOME_DEPTH" THREADS="$GENERATOR_THREADS" \
DATASET_SEED_TAG="$STAMP-ood" SEARCH_USE_NNUE=true \
SEARCH_EVAL_FILE="$BOOTSTRAP_NET" \
bash scripts/generate_m1_nnue_data.sh

echo "========== STAGE 7A: FROZEN BOOTSTRAP ON OOD LAYOUTS =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$BOOTSTRAP_RUN" --network "$BOOTSTRAP_NET" --model both \
  --train-bin "$OOD_DATA_DIR/train.bin" --validation-bin "$OOD_DATA_DIR/validation.bin" \
  --train-limit "$OUTCOME_OOD_TRAIN_COUNT" --validation-limit "$OUTCOME_OOD_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --random-fen-skipping 0 \
  | tee "$OOD_DATA_DIR/bootstrap_ood_metrics.log"

echo "========== STAGE 7B: OUTCOME MODEL ON OOD LAYOUTS =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --run-dir "$OUTCOME_RUN" --network "$OUTCOME_NET" \
  --train-bin "$OOD_DATA_DIR/train.bin" --validation-bin "$OOD_DATA_DIR/validation.bin" \
  --train-limit "$OUTCOME_OOD_TRAIN_COUNT" --validation-limit "$OUTCOME_OOD_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --random-fen-skipping 0 \
  --model both \
  | tee "$OOD_DATA_DIR/outcome_ood_metrics.log"

OOD_VALIDATION_SHA256="$(sha256sum "$ROOT/$OOD_DATA_DIR/validation.bin" | awk '{print $1}')"
cat > "$ROOT/$OUTCOME_DATA_DIR/pipeline_manifest.txt" <<EOF
pipeline_stamp=$STAMP
train_book=$TRAIN_BOOK
train_book_sha256=$TRAIN_BOOK_SHA256
train_layout_families=$TRAIN_LAYOUT_FAMILIES
validation_book=$VALIDATION_BOOK
validation_layout_split_mode=same_book_independent_games
primary_validation_layout_families=$TRAIN_LAYOUT_FAMILIES
ood_test_book=$OOD_TEST_BOOK
ood_test_book_sha256=$OOD_TEST_BOOK_SHA256
ood_test_layout_families=$OOD_LAYOUT_FAMILIES
ood_test_generated=true
layout_book_manifest=$LAYOUT_BOOK_MANIFEST
bootstrap_data_dir=$BOOTSTRAP_DATA_DIR
bootstrap_run_dir=$BOOTSTRAP_RUN
bootstrap_network=$BOOTSTRAP_NET
bootstrap_network_sha256=$BOOTSTRAP_SHA256
outcome_data_dir=$OUTCOME_DATA_DIR
outcome_run_dir=$OUTCOME_RUN
outcome_network=$OUTCOME_NET
outcome_network_sha256=$OUTCOME_SHA256
ood_data_dir=$OOD_DATA_DIR
ood_validation_sha256=$OOD_VALIDATION_SHA256
bootstrap_train_count=$BOOTSTRAP_TRAIN_COUNT
bootstrap_validation_count=$BOOTSTRAP_VAL_COUNT
outcome_train_count=$OUTCOME_TRAIN_COUNT
outcome_validation_count=$OUTCOME_VAL_COUNT
ood_train_count=$OUTCOME_OOD_TRAIN_COUNT
ood_validation_count=$OUTCOME_OOD_VAL_COUNT
bootstrap_depth=$BOOTSTRAP_DEPTH
outcome_depth=$OUTCOME_DEPTH
batch_size=$BATCH_SIZE
epochs=$EPOCHS
lambda_bootstrap=1.0
lambda_outcome=0.0
bootstrap_search_use_nnue=false
outcome_search_use_nnue=true
ood_search_use_nnue=true
EOF

sha256sum \
  "$ROOT/$OUTCOME_DATA_DIR/pipeline_manifest.txt" \
  "$ROOT/$OUTCOME_DATA_DIR/train.bin" "$ROOT/$OUTCOME_DATA_DIR/validation.bin" \
  "$ROOT/$OOD_DATA_DIR/train.bin" "$ROOT/$OOD_DATA_DIR/validation.bin" \
  "$ROOT/$BOOTSTRAP_NET" "$ROOT/$OUTCOME_NET" \
  > "$ROOT/$OUTCOME_DATA_DIR/pipeline_artifacts.sha256"

echo "========== M1 DIVERSE RETRAIN PIPELINE COMPLETE =========="
echo "Train/primary-validation layout families: $TRAIN_LAYOUT_FAMILIES"
echo "Held-out OOD layout families: $OOD_LAYOUT_FAMILIES"
echo "Bootstrap network: $BOOTSTRAP_NET ($BOOTSTRAP_SHA256)"
echo "Outcome network: $OUTCOME_NET ($OUTCOME_SHA256)"
echo "In-domain metrics: $OUTCOME_DATA_DIR/outcome_model_metrics.log"
echo "OOD metrics: $OOD_DATA_DIR/outcome_ood_metrics.log"
echo "Manifest: $OUTCOME_DATA_DIR/pipeline_manifest.txt"
echo "Full log: training_data/m1/pipeline_$STAMP.log"
echo "[promotion] Do not promote unless in-domain result_MSE beats both its constant-mean and frozen-bootstrap baselines; report OOD separately and run matched-color engine matches."
