#!/usr/bin/env bash
# Sequentially fine-tune M1 NNUE from Gen1 through Gen20 without strength gates.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
SOURCE_STAMP="${1:-}"
if [[ -z "$SOURCE_STAMP" ]]; then
  echo "Usage: $0 <initial-diverse-run-stamp>" >&2
  echo "Example: $0 20261210T062418Z-409647" >&2
  exit 2
fi
[[ "$SOURCE_STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid source stamp: $SOURCE_STAMP" >&2; exit 2; }

# Gen1 is the already-trained lambda=0.50 ablation network. Continue it through Gen20.
readonly TARGET_GENERATION=20
readonly TRAIN_LAMBDA="0.50"
TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-256}"
OOD_LAYOUTS="${OOD_LAYOUTS:-64}"
TRAIN_COUNT="${ITER_TRAIN_COUNT:-1000000}"
VALIDATION_COUNT="${ITER_VALIDATION_COUNT:-100000}"
OOD_COUNT="${ITER_OOD_COUNT:-100000}"
DEPTH="${ITER_DEPTH:-6}"
BATCH_SIZE="${BATCH_SIZE:-2048}"
EPOCHS="${EPOCHS:-5}"
GENERATOR_THREADS="${GENERATOR_THREADS:-8}"
TORCH_THREADS="${TORCH_THREADS:-8}"
PYTHON="${PYTHON:-$ROOT/build/variant-nnue-pytorch/env/bin/python}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
VARIANT_CONFIG="variants/augmentchess_m1_nnue.ini"

for value in "$TRAIN_LAYOUTS" "$OOD_LAYOUTS" "$TRAIN_COUNT" "$VALIDATION_COUNT" \
             "$OOD_COUNT" "$DEPTH" "$BATCH_SIZE" "$EPOCHS" \
             "$GENERATOR_THREADS" "$TORCH_THREADS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done
[[ "$TRAIN_LAYOUTS" -ge 64 && "$OOD_LAYOUTS" -ge 32 ]] || {
  echo "Use at least 64 train and 32 OOD layout families." >&2; exit 2;
}
[[ "$PYTHON" == /* ]] || PYTHON="$ROOT/$PYTHON"
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON" >&2; exit 1; }
[[ -x "$TOOLS_BIN" && -x "$ENGINE_BIN" ]] || {
  echo "M1 generator/runtime binaries are missing; run scripts/setup_m1_nnue.sh first." >&2; exit 1;
}

INITIAL_ROOT="training_data/m1/retrain_${SOURCE_STAMP}"
GEN1_NET="$INITIAL_ROOT-lambda-ablation/lambda_0p5/augmentchess-m1.nnue"
[[ -s "$ROOT/$GEN1_NET" ]] || {
  echo "Required Gen1 lambda=0.50 network missing: $GEN1_NET" >&2
  exit 1
}

REQUESTED_RUN_ID="${M1_ITERATIVE_RUN_ID:-}"
if [[ -n "$REQUESTED_RUN_ID" ]]; then
  [[ "$REQUESTED_RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid M1_ITERATIVE_RUN_ID" >&2; exit 2; }
  RUN_ID="$REQUESTED_RUN_ID"
else
  RUN_ID="${SOURCE_STAMP}-gen1_to_gen20-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID"
fi
RUN_DIR="training_data/m1/iterative_runs/$RUN_ID"
mkdir -p "$ROOT/training_data/m1/iterative_runs"
if [[ -n "$REQUESTED_RUN_ID" ]]; then
  [[ -d "$ROOT/$RUN_DIR" && -s "$ROOT/$RUN_DIR/history.tsv" && -s "$ROOT/$RUN_DIR/summary.json" ]] || {
    echo "Cannot resume: RUN_ID directory must contain history.tsv and summary.json: $RUN_DIR" >&2
    exit 1
  }
else
  [[ ! -e "$ROOT/$RUN_DIR" ]] || { echo "Refusing to overwrite $RUN_DIR" >&2; exit 1; }
  mkdir -p "$ROOT/$RUN_DIR"
fi
LOG="$RUN_DIR/iterative_loop.log"
exec > >(tee -a "$ROOT/$LOG") 2>&1

HISTORY="$ROOT/$RUN_DIR/history.tsv"
sha() { sha256sum "$ROOT/$1" | awk '{print $1}'; }
if [[ -n "$REQUESTED_RUN_ID" ]]; then
  RESUME_STATE="$(python3 - "$ROOT/$RUN_DIR/summary.json" <<'PYRESUME'
import json, sys
with open(sys.argv[1], encoding="utf-8") as handle:
    state = json.load(handle)
print(f"{int(state['completed_generation'])}\t{state['final_model_name']}\t{state['final_network']}")
PYRESUME
)"
  IFS=
write_summary() {
  "$PYTHON" - "$RUN_ID" "$SOURCE_STAMP" "$TARGET_GENERATION" "$TRAIN_LAMBDA" \
    "$EPOCHS" "$COMPLETED_GENERATION" "$CHAMPION_NAME" "$CHAMPION_NET" \
    "$STOP_REASON" "$HISTORY" "$RUN_DIR" <<'PY'
import csv, json, sys
(run_id, source_stamp, target_generation, lam, epochs, completed_generation,
 champion_name, champion_net, stop_reason, history_path, run_dir) = sys.argv[1:]
with open(history_path, newline="", encoding="utf-8") as handle:
    history = list(csv.DictReader(handle, delimiter="\t"))
summary = {
    "run_id": run_id,
    "source_stamp": source_stamp,
    "target_generation": int(target_generation),
    "lambda": float(lam),
    "epochs_per_generation": int(epochs),
    "completed_generation": int(completed_generation),
    "final_model_name": champion_name,
    "final_network": champion_net,
    "stop_reason": stop_reason,
    "strength_comparisons_performed": 0,
    "early_stopping_on_strength": False,
    "history": history,
}
with open(f"{run_dir}/summary.json", "w", encoding="utf-8") as handle:
    json.dump(summary, handle, indent=2)
    handle.write("\n")
PY
}

on_exit() {
  local status=$?
  trap - EXIT
  if [[ "$status" -eq 0 ]]; then
    STOP_REASON="target_generation_${TARGET_GENERATION}_completed"
  else
    STOP_REASON="technical_error_exit_${status}"
  fi
  write_summary || echo "[warning] Could not update summary.json" >&2
  if [[ "$status" -eq 0 ]]; then
    echo "========== ITERATIVE M1 TRAINING FINISHED =========="
    echo "Final generation: Gen${COMPLETED_GENERATION}"
    echo "Final model: $CHAMPION_NAME"
    echo "Final network: $CHAMPION_NET"
    echo "Summary: $RUN_DIR/summary.json"
    echo "History: $RUN_DIR/history.tsv"
  else
    echo "========== ITERATIVE M1 TRAINING INTERRUPTED (exit=$status) ==========" >&2
    echo "Last completed generation: Gen${COMPLETED_GENERATION}" >&2
    echo "Last completed network: $CHAMPION_NET" >&2
    echo "Partial summary: $RUN_DIR/summary.json" >&2
  fi
  exit "$status"
}
trap on_exit EXIT

cat <<EOF_BANNER
[iterative] source stamp: $SOURCE_STAMP
[iterative] starting model: Gen1 ($GEN1_NET)
[iterative] target: Gen${TARGET_GENERATION} (Gen2..Gen${TARGET_GENERATION} will be trained sequentially)
[iterative] lambda: $TRAIN_LAMBDA (fixed for every generation)
[iterative] training: $TRAIN_COUNT train / $VALIDATION_COUNT validation / $OOD_COUNT OOD records per generation
[iterative] layouts: $TRAIN_LAYOUTS train / $OOD_LAYOUTS OOD families per generation
[iterative] search depth: $DEPTH; batch size: $BATCH_SIZE; epochs: $EPOCHS
[iterative] no head-to-head matches, strength comparisons, promotion gates, or strength-based early stopping
[iterative] result directory: $RUN_DIR
EOF_BANNER

echo "========== VERIFY PINNED M1 GENERATOR/RUNTIME =========="
bash scripts/verify_m1_runtime.sh
bash scripts/verify_m1_nnue_file.sh "$CHAMPION_NET" "$RUN_DIR/resume_preflight.log"
if [[ "$COMPLETED_GENERATION" -eq 0 ]]; then
  COMPLETED_GENERATION=1
  printf 'Gen1\t%s\t%s\t%s\t%s\t%s\n' \
    "$CHAMPION_NAME" "$CHAMPION_NET" "$(sha "$CHAMPION_NET")" \
    "$INITIAL_ROOT-lambda-ablation" "existing_gen1_lambda05_no_new_calibration" >> "$HISTORY"
  write_summary
fi

for ((GENERATION=COMPLETED_GENERATION+1; GENERATION<=TARGET_GENERATION; GENERATION++)); do
  GEN_NAME="Gen${GENERATION}"
  GEN_TAG="${RUN_ID}-gen${GENERATION}"
  LAYOUT_DIR="training_data/m1/layout_books/$GEN_TAG"
  DATA_DIR="training_data/m1/iterative/$RUN_ID/gen${GENERATION}-data"
  OOD_DIR="training_data/m1/iterative/$RUN_ID/gen${GENERATION}-ood"
  CANDIDATE_NET="$DATA_DIR/augmentchess-m1.nnue"

  echo "========== $GEN_NAME: GENERATE FRESH TRAIN/OOD LAYOUT BOOKS =========="
  LAYOUT_SEED="$(python3 - "$GEN_TAG" <<'PYSEED'
import hashlib, sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8], "big"))
PYSEED
)"
  if [[ -s "$ROOT/$LAYOUT_DIR/train.epd" && -s "$ROOT/$LAYOUT_DIR/ood.epd" && -s "$ROOT/$LAYOUT_DIR/layout_books.json" ]]; then
    echo "[resume] reusing existing layout books: $LAYOUT_DIR"
  else
    [[ ! -e "$ROOT/$LAYOUT_DIR" ]] || {
      echo "Incomplete layout-book directory exists; inspect/remove it before retry: $LAYOUT_DIR" >&2
      exit 1
    }
    python3 scripts/generate_m1_layout_books.py \
      --output-dir "$LAYOUT_DIR" \
      --train-layouts "$TRAIN_LAYOUTS" --ood-layouts "$OOD_LAYOUTS" \
      --seed "$LAYOUT_SEED" --max-candidates-per-layout 100 \
      --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" \
      --variant-config "$VARIANT_CONFIG"
  fi

  echo "========== $GEN_NAME: GENERATE SELF-PLAY DATA USING $CHAMPION_NAME =========="
  if dataset_ready "$DATA_DIR" "$TRAIN_COUNT" "$VALIDATION_COUNT"; then
    echo "[resume] reusing complete self-play dataset: $DATA_DIR"
  else
    M1_DATA_DIR="$DATA_DIR" \
    TRAIN_BOOK="$LAYOUT_DIR/train.epd" VALIDATION_BOOK="$LAYOUT_DIR/train.epd" \
    LAYOUT_SPLIT_MODE=same_book_independent_games \
    TRAIN_COUNT="$TRAIN_COUNT" VAL_COUNT="$VALIDATION_COUNT" \
    DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
    DATASET_SEED_TAG="$GEN_TAG" SEARCH_USE_NNUE=true \
    SEARCH_EVAL_FILE="$CHAMPION_NET" \
      bash scripts/generate_m1_nnue_data.sh
  fi

  echo "========== $GEN_NAME: GENERATE HELD-OUT OOD VALIDATION DATA =========="
  if dataset_ready "$OOD_DIR" 1 "$OOD_COUNT"; then
    echo "[resume] reusing complete OOD dataset: $OOD_DIR"
  else
    M1_DATA_DIR="$OOD_DIR" \
    TRAIN_BOOK="$LAYOUT_DIR/ood.epd" VALIDATION_BOOK="$LAYOUT_DIR/ood.epd" \
    LAYOUT_SPLIT_MODE=same_book_independent_games \
    TRAIN_COUNT=1 VAL_COUNT="$OOD_COUNT" \
    DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
    DATASET_SEED_TAG="$GEN_TAG-ood" SEARCH_USE_NNUE=true \
    SEARCH_EVAL_FILE="$CHAMPION_NET" \
      bash scripts/generate_m1_nnue_data.sh
  fi

  echo "========== $GEN_NAME: FINE-TUNE FROM $CHAMPION_NAME (lambda=$TRAIN_LAMBDA) =========="
  if [[ -s "$ROOT/$CANDIDATE_NET" ]] && bash scripts/verify_m1_nnue_file.sh "$CANDIDATE_NET" "$RUN_DIR/gen${GENERATION}_resume_preflight.log"; then
    echo "[resume] reusing already serialized candidate network: $CANDIDATE_NET"
  else
    rm -f "$ROOT/$CANDIDATE_NET"
    M1_DATA_DIR="$DATA_DIR" LAMBDA="$TRAIN_LAMBDA" RESUME_FROM_NET="$CHAMPION_NET" \
    BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$TRAIN_COUNT" \
    VALIDATION_SIZE="$VALIDATION_COUNT" EPOCHS="$EPOCHS" \
    TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
      bash scripts/train_m1_nnue.sh full
  fi
  [[ -s "$ROOT/$CANDIDATE_NET" ]] || { echo "Candidate network missing: $CANDIDATE_NET" >&2; exit 1; }
  bash scripts/verify_m1_nnue_file.sh "$CANDIDATE_NET" "$RUN_DIR/gen${GENERATION}_preflight.log"

  echo "========== $GEN_NAME: SINGLE-MODEL OUTCOME CALIBRATION DIAGNOSTIC =========="
  if [[ -s "$ROOT/$DATA_DIR/calibration_metrics.json" ]] && python3 -m json.tool "$ROOT/$DATA_DIR/calibration_metrics.json" >/dev/null 2>&1; then
    echo "[resume] reusing existing calibration diagnostic."
  else
    "$PYTHON" scripts/evaluate_m1_outcome_calibration.py \
      --train-bin "$DATA_DIR/train.bin" \
      --validation-bin "$DATA_DIR/validation.bin" \
      --ood-validation-bin "$OOD_DIR/validation.bin" \
      --train-limit "$TRAIN_COUNT" \
      --validation-limit "$VALIDATION_COUNT" \
      --ood-limit "$OOD_COUNT" \
      --candidate "${GEN_NAME}=$CANDIDATE_NET" \
      --output "$DATA_DIR/calibration_metrics.json" \
      | tee "$DATA_DIR/calibration.log"
  fi

  # Unconditional sequential hand-off: every successfully trained model becomes next Gen's parent.
  CHAMPION_NET="$CANDIDATE_NET"
  CHAMPION_NAME="$GEN_NAME"
  COMPLETED_GENERATION="$GENERATION"
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$GENERATION" "$CHAMPION_NAME" "$CHAMPION_NET" "$(sha "$CHAMPION_NET")" \
    "$DATA_DIR" "$DATA_DIR/calibration_metrics.json" >> "$HISTORY"
  write_summary
  echo "[sequential] $GEN_NAME completed; it will be the starting network for Gen$((GENERATION + 1))."
done

STOP_REASON="target_generation_${TARGET_GENERATION}_completed"
\t' read -r COMPLETED_GENERATION CHAMPION_NAME CHAMPION_NET <<< "$RESUME_STATE"
  [[ "$COMPLETED_GENERATION" =~ ^[1-9][0-9]*$ && "$COMPLETED_GENERATION" -le "$TARGET_GENERATION" ]] || {
    echo "Invalid completed_generation in resume summary: $COMPLETED_GENERATION" >&2; exit 1;
  }
  [[ -s "$ROOT/$CHAMPION_NET" ]] || { echo "Resume champion network is missing: $CHAMPION_NET" >&2; exit 1; }
  [[ "$(head -n 1 "$HISTORY")" == 
write_summary() {
  "$PYTHON" - "$RUN_ID" "$SOURCE_STAMP" "$TARGET_GENERATION" "$TRAIN_LAMBDA" \
    "$EPOCHS" "$COMPLETED_GENERATION" "$CHAMPION_NAME" "$CHAMPION_NET" \
    "$STOP_REASON" "$HISTORY" "$RUN_DIR" <<'PY'
import csv, json, sys
(run_id, source_stamp, target_generation, lam, epochs, completed_generation,
 champion_name, champion_net, stop_reason, history_path, run_dir) = sys.argv[1:]
with open(history_path, newline="", encoding="utf-8") as handle:
    history = list(csv.DictReader(handle, delimiter="\t"))
summary = {
    "run_id": run_id,
    "source_stamp": source_stamp,
    "target_generation": int(target_generation),
    "lambda": float(lam),
    "epochs_per_generation": int(epochs),
    "completed_generation": int(completed_generation),
    "final_model_name": champion_name,
    "final_network": champion_net,
    "stop_reason": stop_reason,
    "strength_comparisons_performed": 0,
    "early_stopping_on_strength": False,
    "history": history,
}
with open(f"{run_dir}/summary.json", "w", encoding="utf-8") as handle:
    json.dump(summary, handle, indent=2)
    handle.write("\n")
PY
}

on_exit() {
  local status=$?
  trap - EXIT
  if [[ "$status" -eq 0 ]]; then
    STOP_REASON="target_generation_${TARGET_GENERATION}_completed"
  else
    STOP_REASON="technical_error_exit_${status}"
  fi
  write_summary || echo "[warning] Could not update summary.json" >&2
  if [[ "$status" -eq 0 ]]; then
    echo "========== ITERATIVE M1 TRAINING FINISHED =========="
    echo "Final generation: Gen${COMPLETED_GENERATION}"
    echo "Final model: $CHAMPION_NAME"
    echo "Final network: $CHAMPION_NET"
    echo "Summary: $RUN_DIR/summary.json"
    echo "History: $RUN_DIR/history.tsv"
  else
    echo "========== ITERATIVE M1 TRAINING INTERRUPTED (exit=$status) ==========" >&2
    echo "Last completed generation: Gen${COMPLETED_GENERATION}" >&2
    echo "Last completed network: $CHAMPION_NET" >&2
    echo "Partial summary: $RUN_DIR/summary.json" >&2
  fi
  exit "$status"
}
trap on_exit EXIT

cat <<EOF_BANNER
[iterative] source stamp: $SOURCE_STAMP
[iterative] starting model: Gen1 ($GEN1_NET)
[iterative] target: Gen${TARGET_GENERATION} (Gen2..Gen${TARGET_GENERATION} will be trained sequentially)
[iterative] lambda: $TRAIN_LAMBDA (fixed for every generation)
[iterative] training: $TRAIN_COUNT train / $VALIDATION_COUNT validation / $OOD_COUNT OOD records per generation
[iterative] layouts: $TRAIN_LAYOUTS train / $OOD_LAYOUTS OOD families per generation
[iterative] search depth: $DEPTH; batch size: $BATCH_SIZE; epochs: $EPOCHS
[iterative] no head-to-head matches, strength comparisons, promotion gates, or strength-based early stopping
[iterative] result directory: $RUN_DIR
EOF_BANNER

echo "========== VERIFY PINNED M1 GENERATOR/RUNTIME =========="
bash scripts/verify_m1_runtime.sh
bash scripts/verify_m1_nnue_file.sh "$GEN1_NET" "$RUN_DIR/gen1_preflight.log"
COMPLETED_GENERATION=1
STOP_REASON="in_progress"
printf 'Gen1\t%s\t%s\t%s\t%s\t%s\n' \
  "$CHAMPION_NAME" "$CHAMPION_NET" "$(sha "$CHAMPION_NET")" \
  "$INITIAL_ROOT-lambda-ablation" "existing_gen1_lambda05_no_new_calibration" >> "$HISTORY"
write_summary

for ((GENERATION=2; GENERATION<=TARGET_GENERATION; GENERATION++)); do
  GEN_NAME="Gen${GENERATION}"
  GEN_TAG="${RUN_ID}-gen${GENERATION}"
  LAYOUT_DIR="training_data/m1/layout_books/$GEN_TAG"
  DATA_DIR="training_data/m1/iterative/$RUN_ID/gen${GENERATION}-data"
  OOD_DIR="training_data/m1/iterative/$RUN_ID/gen${GENERATION}-ood"
  CANDIDATE_NET="$DATA_DIR/augmentchess-m1.nnue"

  echo "========== $GEN_NAME: GENERATE FRESH TRAIN/OOD LAYOUT BOOKS =========="
  LAYOUT_SEED="$(python3 - "$GEN_TAG" <<'PYSEED'
import hashlib, sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8], "big"))
PYSEED
)"
  python3 scripts/generate_m1_layout_books.py \
    --output-dir "$LAYOUT_DIR" \
    --train-layouts "$TRAIN_LAYOUTS" --ood-layouts "$OOD_LAYOUTS" \
    --seed "$LAYOUT_SEED" --max-candidates-per-layout 100 \
    --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" \
    --variant-config "$VARIANT_CONFIG"

  echo "========== $GEN_NAME: GENERATE SELF-PLAY DATA USING $CHAMPION_NAME =========="
  M1_DATA_DIR="$DATA_DIR" \
  TRAIN_BOOK="$LAYOUT_DIR/train.epd" VALIDATION_BOOK="$LAYOUT_DIR/train.epd" \
  LAYOUT_SPLIT_MODE=same_book_independent_games \
  TRAIN_COUNT="$TRAIN_COUNT" VAL_COUNT="$VALIDATION_COUNT" \
  DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
  DATASET_SEED_TAG="$GEN_TAG" SEARCH_USE_NNUE=true \
  SEARCH_EVAL_FILE="$CHAMPION_NET" \
    bash scripts/generate_m1_nnue_data.sh

  echo "========== $GEN_NAME: GENERATE HELD-OUT OOD VALIDATION DATA =========="
  M1_DATA_DIR="$OOD_DIR" \
  TRAIN_BOOK="$LAYOUT_DIR/ood.epd" VALIDATION_BOOK="$LAYOUT_DIR/ood.epd" \
  LAYOUT_SPLIT_MODE=same_book_independent_games \
  TRAIN_COUNT=1 VAL_COUNT="$OOD_COUNT" \
  DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
  DATASET_SEED_TAG="$GEN_TAG-ood" SEARCH_USE_NNUE=true \
  SEARCH_EVAL_FILE="$CHAMPION_NET" \
    bash scripts/generate_m1_nnue_data.sh

  echo "========== $GEN_NAME: FINE-TUNE FROM $CHAMPION_NAME (lambda=$TRAIN_LAMBDA) =========="
  M1_DATA_DIR="$DATA_DIR" LAMBDA="$TRAIN_LAMBDA" RESUME_FROM_NET="$CHAMPION_NET" \
  BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$TRAIN_COUNT" \
  VALIDATION_SIZE="$VALIDATION_COUNT" EPOCHS="$EPOCHS" \
  TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
    bash scripts/train_m1_nnue.sh full
  [[ -s "$ROOT/$CANDIDATE_NET" ]] || { echo "Candidate network missing: $CANDIDATE_NET" >&2; exit 1; }
  bash scripts/verify_m1_nnue_file.sh "$CANDIDATE_NET" "$RUN_DIR/gen${GENERATION}_preflight.log"

  echo "========== $GEN_NAME: SINGLE-MODEL OUTCOME CALIBRATION DIAGNOSTIC =========="
  "$PYTHON" scripts/evaluate_m1_outcome_calibration.py \
    --train-bin "$DATA_DIR/train.bin" \
    --validation-bin "$DATA_DIR/validation.bin" \
    --ood-validation-bin "$OOD_DIR/validation.bin" \
    --train-limit "$TRAIN_COUNT" \
    --validation-limit "$VALIDATION_COUNT" \
    --ood-limit "$OOD_COUNT" \
    --candidate "${GEN_NAME}=$CANDIDATE_NET" \
    --output "$DATA_DIR/calibration_metrics.json" \
    | tee "$DATA_DIR/calibration.log"

  # Unconditional sequential hand-off: every successfully trained model becomes next Gen's parent.
  CHAMPION_NET="$CANDIDATE_NET"
  CHAMPION_NAME="$GEN_NAME"
  COMPLETED_GENERATION="$GENERATION"
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$GENERATION" "$CHAMPION_NAME" "$CHAMPION_NET" "$(sha "$CHAMPION_NET")" \
    "$DATA_DIR" "$DATA_DIR/calibration_metrics.json" >> "$HISTORY"
  write_summary
  echo "[sequential] $GEN_NAME completed; it will be the starting network for Gen$((GENERATION + 1))."
done

STOP_REASON="target_generation_${TARGET_GENERATION}_completed"
generation\tmodel\tnetwork\tsha256\tdata_dir\tcalibration_metrics' ]] || {
    echo "Resume history.tsv has an unexpected header." >&2; exit 1;
  }
  echo "[resume] continuing existing run $RUN_ID from Gen$COMPLETED_GENERATION ($CHAMPION_NET)"
else
  CHAMPION_NET="$GEN1_NET"
  CHAMPION_NAME="Gen1_lambda05"
  COMPLETED_GENERATION=0
  printf 'generation\tmodel\tnetwork\tsha256\tdata_dir\tcalibration_metrics\n' > "$HISTORY"
fi
STOP_REASON="in_progress"

dataset_ready() {
  local directory="$1" train_count="$2" validation_count="$3"
  local train_file="$ROOT/$directory/train.bin"
  local validation_file="$ROOT/$directory/validation.bin"
  [[ -s "$train_file" && -s "$validation_file" && -s "$ROOT/$directory/manifest.txt" && -s "$ROOT/$directory/dataset.sha256" ]] || return 1
  [[ "$(stat -c %s "$train_file")" -eq "$((train_count * 72))" ]] || return 1
  [[ "$(stat -c %s "$validation_file")" -eq "$((validation_count * 72))" ]] || return 1
  return 0
}

write_summary() {
  "$PYTHON" - "$RUN_ID" "$SOURCE_STAMP" "$TARGET_GENERATION" "$TRAIN_LAMBDA" \
    "$EPOCHS" "$COMPLETED_GENERATION" "$CHAMPION_NAME" "$CHAMPION_NET" \
    "$STOP_REASON" "$HISTORY" "$RUN_DIR" <<'PY'
import csv, json, sys
(run_id, source_stamp, target_generation, lam, epochs, completed_generation,
 champion_name, champion_net, stop_reason, history_path, run_dir) = sys.argv[1:]
with open(history_path, newline="", encoding="utf-8") as handle:
    history = list(csv.DictReader(handle, delimiter="\t"))
summary = {
    "run_id": run_id,
    "source_stamp": source_stamp,
    "target_generation": int(target_generation),
    "lambda": float(lam),
    "epochs_per_generation": int(epochs),
    "completed_generation": int(completed_generation),
    "final_model_name": champion_name,
    "final_network": champion_net,
    "stop_reason": stop_reason,
    "strength_comparisons_performed": 0,
    "early_stopping_on_strength": False,
    "history": history,
}
with open(f"{run_dir}/summary.json", "w", encoding="utf-8") as handle:
    json.dump(summary, handle, indent=2)
    handle.write("\n")
PY
}

on_exit() {
  local status=$?
  trap - EXIT
  if [[ "$status" -eq 0 ]]; then
    STOP_REASON="target_generation_${TARGET_GENERATION}_completed"
  else
    STOP_REASON="technical_error_exit_${status}"
  fi
  write_summary || echo "[warning] Could not update summary.json" >&2
  if [[ "$status" -eq 0 ]]; then
    echo "========== ITERATIVE M1 TRAINING FINISHED =========="
    echo "Final generation: Gen${COMPLETED_GENERATION}"
    echo "Final model: $CHAMPION_NAME"
    echo "Final network: $CHAMPION_NET"
    echo "Summary: $RUN_DIR/summary.json"
    echo "History: $RUN_DIR/history.tsv"
  else
    echo "========== ITERATIVE M1 TRAINING INTERRUPTED (exit=$status) ==========" >&2
    echo "Last completed generation: Gen${COMPLETED_GENERATION}" >&2
    echo "Last completed network: $CHAMPION_NET" >&2
    echo "Partial summary: $RUN_DIR/summary.json" >&2
  fi
  exit "$status"
}
trap on_exit EXIT

cat <<EOF_BANNER
[iterative] source stamp: $SOURCE_STAMP
[iterative] starting model: Gen1 ($GEN1_NET)
[iterative] target: Gen${TARGET_GENERATION} (Gen2..Gen${TARGET_GENERATION} will be trained sequentially)
[iterative] lambda: $TRAIN_LAMBDA (fixed for every generation)
[iterative] training: $TRAIN_COUNT train / $VALIDATION_COUNT validation / $OOD_COUNT OOD records per generation
[iterative] layouts: $TRAIN_LAYOUTS train / $OOD_LAYOUTS OOD families per generation
[iterative] search depth: $DEPTH; batch size: $BATCH_SIZE; epochs: $EPOCHS
[iterative] no head-to-head matches, strength comparisons, promotion gates, or strength-based early stopping
[iterative] result directory: $RUN_DIR
EOF_BANNER

echo "========== VERIFY PINNED M1 GENERATOR/RUNTIME =========="
bash scripts/verify_m1_runtime.sh
bash scripts/verify_m1_nnue_file.sh "$GEN1_NET" "$RUN_DIR/gen1_preflight.log"
COMPLETED_GENERATION=1
STOP_REASON="in_progress"
printf 'Gen1\t%s\t%s\t%s\t%s\t%s\n' \
  "$CHAMPION_NAME" "$CHAMPION_NET" "$(sha "$CHAMPION_NET")" \
  "$INITIAL_ROOT-lambda-ablation" "existing_gen1_lambda05_no_new_calibration" >> "$HISTORY"
write_summary

for ((GENERATION=2; GENERATION<=TARGET_GENERATION; GENERATION++)); do
  GEN_NAME="Gen${GENERATION}"
  GEN_TAG="${RUN_ID}-gen${GENERATION}"
  LAYOUT_DIR="training_data/m1/layout_books/$GEN_TAG"
  DATA_DIR="training_data/m1/iterative/$RUN_ID/gen${GENERATION}-data"
  OOD_DIR="training_data/m1/iterative/$RUN_ID/gen${GENERATION}-ood"
  CANDIDATE_NET="$DATA_DIR/augmentchess-m1.nnue"

  echo "========== $GEN_NAME: GENERATE FRESH TRAIN/OOD LAYOUT BOOKS =========="
  LAYOUT_SEED="$(python3 - "$GEN_TAG" <<'PYSEED'
import hashlib, sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8], "big"))
PYSEED
)"
  python3 scripts/generate_m1_layout_books.py \
    --output-dir "$LAYOUT_DIR" \
    --train-layouts "$TRAIN_LAYOUTS" --ood-layouts "$OOD_LAYOUTS" \
    --seed "$LAYOUT_SEED" --max-candidates-per-layout 100 \
    --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" \
    --variant-config "$VARIANT_CONFIG"

  echo "========== $GEN_NAME: GENERATE SELF-PLAY DATA USING $CHAMPION_NAME =========="
  M1_DATA_DIR="$DATA_DIR" \
  TRAIN_BOOK="$LAYOUT_DIR/train.epd" VALIDATION_BOOK="$LAYOUT_DIR/train.epd" \
  LAYOUT_SPLIT_MODE=same_book_independent_games \
  TRAIN_COUNT="$TRAIN_COUNT" VAL_COUNT="$VALIDATION_COUNT" \
  DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
  DATASET_SEED_TAG="$GEN_TAG" SEARCH_USE_NNUE=true \
  SEARCH_EVAL_FILE="$CHAMPION_NET" \
    bash scripts/generate_m1_nnue_data.sh

  echo "========== $GEN_NAME: GENERATE HELD-OUT OOD VALIDATION DATA =========="
  M1_DATA_DIR="$OOD_DIR" \
  TRAIN_BOOK="$LAYOUT_DIR/ood.epd" VALIDATION_BOOK="$LAYOUT_DIR/ood.epd" \
  LAYOUT_SPLIT_MODE=same_book_independent_games \
  TRAIN_COUNT=1 VAL_COUNT="$OOD_COUNT" \
  DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
  DATASET_SEED_TAG="$GEN_TAG-ood" SEARCH_USE_NNUE=true \
  SEARCH_EVAL_FILE="$CHAMPION_NET" \
    bash scripts/generate_m1_nnue_data.sh

  echo "========== $GEN_NAME: FINE-TUNE FROM $CHAMPION_NAME (lambda=$TRAIN_LAMBDA) =========="
  M1_DATA_DIR="$DATA_DIR" LAMBDA="$TRAIN_LAMBDA" RESUME_FROM_NET="$CHAMPION_NET" \
  BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$TRAIN_COUNT" \
  VALIDATION_SIZE="$VALIDATION_COUNT" EPOCHS="$EPOCHS" \
  TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
    bash scripts/train_m1_nnue.sh full
  [[ -s "$ROOT/$CANDIDATE_NET" ]] || { echo "Candidate network missing: $CANDIDATE_NET" >&2; exit 1; }
  bash scripts/verify_m1_nnue_file.sh "$CANDIDATE_NET" "$RUN_DIR/gen${GENERATION}_preflight.log"

  echo "========== $GEN_NAME: SINGLE-MODEL OUTCOME CALIBRATION DIAGNOSTIC =========="
  "$PYTHON" scripts/evaluate_m1_outcome_calibration.py \
    --train-bin "$DATA_DIR/train.bin" \
    --validation-bin "$DATA_DIR/validation.bin" \
    --ood-validation-bin "$OOD_DIR/validation.bin" \
    --train-limit "$TRAIN_COUNT" \
    --validation-limit "$VALIDATION_COUNT" \
    --ood-limit "$OOD_COUNT" \
    --candidate "${GEN_NAME}=$CANDIDATE_NET" \
    --output "$DATA_DIR/calibration_metrics.json" \
    | tee "$DATA_DIR/calibration.log"

  # Unconditional sequential hand-off: every successfully trained model becomes next Gen's parent.
  CHAMPION_NET="$CANDIDATE_NET"
  CHAMPION_NAME="$GEN_NAME"
  COMPLETED_GENERATION="$GENERATION"
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$GENERATION" "$CHAMPION_NAME" "$CHAMPION_NET" "$(sha "$CHAMPION_NET")" \
    "$DATA_DIR" "$DATA_DIR/calibration_metrics.json" >> "$HISTORY"
  write_summary
  echo "[sequential] $GEN_NAME completed; it will be the starting network for Gen$((GENERATION + 1))."
done

STOP_REASON="target_generation_${TARGET_GENERATION}_completed"
