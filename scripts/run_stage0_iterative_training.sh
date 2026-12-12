#!/usr/bin/env bash
# Stage 0 sequential NNUE self-play: Gen0 (scratch) through Gen5.
# Every generation is trained with lambda=0.5; GenN becomes GenN+1's parent.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MODE="${1:-full}"
readonly TARGET_GENERATION=5 TRAIN_LAMBDA=0.5
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
PYTHON="${PYTHON:-$TRAINER_DIR/env/bin/python}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
GENERATOR_THREADS="${GENERATOR_THREADS:-8}" TORCH_THREADS="${TORCH_THREADS:-8}"
EVAL_BATCH_SIZE="${EVAL_BATCH_SIZE:-1024}"
case "$MODE" in
 smoke)
  TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-4}" OOD_LAYOUTS="${OOD_LAYOUTS:-2}"
  GEN0_TRAIN_COUNT="${GEN0_TRAIN_COUNT:-20000}" GEN0_VAL_COUNT="${GEN0_VAL_COUNT:-5000}"
  GEN_TRAIN_COUNT="${GEN_TRAIN_COUNT:-20000}" GEN_VAL_COUNT="${GEN_VAL_COUNT:-5000}"
  OOD_VAL_COUNT="${OOD_VAL_COUNT:-5000}" DEPTH="${DEPTH:-4}"
  BATCH_SIZE="${BATCH_SIZE:-256}" GEN0_EPOCH_SIZE="${GEN0_EPOCH_SIZE:-4096}"
  GEN_EPOCH_SIZE="${GEN_EPOCH_SIZE:-4096}" EPOCHS="${EPOCHS:-1}" TRAIN_MODE=smoke ;;
 full)
  TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-128}" OOD_LAYOUTS="${OOD_LAYOUTS:-32}"
  GEN0_TRAIN_COUNT="${GEN0_TRAIN_COUNT:-2000000}" GEN0_VAL_COUNT="${GEN0_VAL_COUNT:-200000}"
  GEN_TRAIN_COUNT="${GEN_TRAIN_COUNT:-5000000}" GEN_VAL_COUNT="${GEN_VAL_COUNT:-500000}"
  OOD_VAL_COUNT="${OOD_VAL_COUNT:-500000}" DEPTH="${DEPTH:-8}"
  BATCH_SIZE="${BATCH_SIZE:-2048}" GEN0_EPOCH_SIZE="${GEN0_EPOCH_SIZE:-2000000}"
  GEN_EPOCH_SIZE="${GEN_EPOCH_SIZE:-5000000}" EPOCHS="${EPOCHS:-5}" TRAIN_MODE=full ;;
 *) echo "Usage: $0 [smoke|full]" >&2; exit 2 ;;
esac
for v in "$TRAIN_LAYOUTS" "$OOD_LAYOUTS" "$GEN0_TRAIN_COUNT" "$GEN0_VAL_COUNT" "$GEN_TRAIN_COUNT" "$GEN_VAL_COUNT" "$OOD_VAL_COUNT" "$DEPTH" "$BATCH_SIZE" "$GEN0_EPOCH_SIZE" "$GEN_EPOCH_SIZE" "$EPOCHS" "$GENERATOR_THREADS" "$TORCH_THREADS" "$EVAL_BATCH_SIZE"; do
 [[ "$v" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got $v" >&2; exit 2; }
done
[[ "$TRAIN_LAYOUTS" -ge 2 && "$OOD_LAYOUTS" -ge 2 ]] || { echo "Need at least two Train/OOD layout families." >&2; exit 2; }
[[ -x "$PYTHON" && -x "$TOOLS_BIN" && -x "$ENGINE_BIN" ]] || { echo "Run Stage 0 setup scripts first; trainer/generator/runtime missing." >&2; exit 1; }
[[ "$PYTHON" == /* ]] || PYTHON="$ROOT/$PYTHON"
RESUME_ID="${STAGE0_ITERATIVE_RUN_ID:-}"
if [[ -n "$RESUME_ID" ]]; then
 [[ "$RESUME_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid STAGE0_ITERATIVE_RUN_ID." >&2; exit 2; }
 RUN_ID="$RESUME_ID"
else
 RUN_ID="${STAGE0_RUN_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID}"
 [[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid STAGE0_RUN_STAMP." >&2; exit 2; }
fi
RUN_REL="training_data/stage0/iterative_runs/$RUN_ID"
LAYOUT_BASE="training_data/stage0/layout_books/$RUN_ID"
DATA_BASE="training_data/stage0/iterative/$RUN_ID"
HISTORY="$ROOT/$RUN_REL/history.tsv" SUMMARY="$ROOT/$RUN_REL/summary.json"
if [[ -n "$RESUME_ID" ]]; then
 [[ -s "$HISTORY" && -s "$SUMMARY" ]] || { echo "Cannot resume: missing history/summary in $RUN_REL." >&2; exit 1; }
 COMPLETED="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["completed_generation"])' "$SUMMARY")"
 PARENT_NAME="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("final_model_name") or "none")' "$SUMMARY")"
 PARENT_NET="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("final_network") or "")' "$SUMMARY")"
 [[ "$COMPLETED" =~ ^-1$|^[0-5]$ ]] || { echo "Bad completed_generation: $COMPLETED" >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["target_generation"])' "$SUMMARY")" == 5 ]] || { echo "Resume target is not Gen5." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["lambda"])' "$SUMMARY")" == 0.5 ]] || { echo "Resume lambda is not 0.5." >&2; exit 1; }
 if [[ "$COMPLETED" -ge 0 ]]; then [[ -s "$ROOT/$PARENT_NET" ]] || { echo "Missing resume network: $PARENT_NET" >&2; exit 1; }; else PARENT_NAME=none; PARENT_NET=""; fi
 grep -q '^generation[[:space:]]' "$HISTORY" || { echo "Invalid history header." >&2; exit 1; }
else
 [[ ! -e "$ROOT/$RUN_REL" ]] || { echo "Run exists; use STAGE0_ITERATIVE_RUN_ID=$RUN_ID to resume." >&2; exit 1; }
 mkdir -p "$ROOT/$RUN_REL"
 printf 'generation\tmodel\tnetwork\tsha256\tparent_model\tparent_network\tparent_sha256\tdata_dir\tood_dir\tlambda\n' > "$HISTORY"
 COMPLETED=-1 PARENT_NAME=none PARENT_NET=""
fi
exec > >(tee -a "$ROOT/$RUN_REL/iterative_loop.log") 2>&1
STOP_REASON=in_progress
sha() { sha256sum "$ROOT/$1" | awk '{print $1}'; }
dataset_ready() {
 local rel="$1" nt="$2" nv="$3" tag="$4" use="$5" eval="$6" evalsha="$7" d="$ROOT/$1"
 [[ -s "$d/train.bin" && -s "$d/validation.bin" && -s "$d/manifest.txt" && -s "$d/dataset.sha256" ]] || return 1
 [[ "$(stat -c %s "$d/train.bin")" -eq "$((nt*72))" && "$(stat -c %s "$d/validation.bin")" -eq "$((nv*72))" ]] || return 1
 (cd "$ROOT" && sha256sum -c "$rel/dataset.sha256" >/dev/null 2>&1) || return 1
 grep -Fxq "dataset_seed_tag=$tag" "$d/manifest.txt" &&
 grep -Fxq "search_use_nnue=$use" "$d/manifest.txt" &&
 grep -Fxq "search_eval_file=$eval" "$d/manifest.txt" &&
 grep -Fxq "search_eval_sha256=$evalsha" "$d/manifest.txt"
}
write_summary() {
 python3 - "$RUN_ID" "$MODE" "$COMPLETED" "$PARENT_NAME" "$PARENT_NET" "$STOP_REASON" "$RUN_REL" "$HISTORY" <<'PY'
import csv,json,sys
rid,mode,done,name,net,reason,run_dir,hist=sys.argv[1:]
with open(hist,newline="",encoding="utf-8") as f: rows=list(csv.DictReader(f,delimiter="\t"))
obj={"run_id":rid,"mode":mode,"target_generation":5,"lambda":0.5,
 "completed_generation":int(done),"final_model_name":name if net else None,
 "final_network":net or None,
 "canonical_network":"training_data/stage0/augmentchess-stage0.nnue" if int(done)==5 else None,
 "stop_reason":reason,"strength_comparisons_performed":0,
 "strength_based_promotion":False,"early_stopping_on_strength":False,"history":rows}
with open(f"{run_dir}/summary.json","w",encoding="utf-8") as f: json.dump(obj,f,indent=2); f.write("\n")
PY
}
on_exit() {
 local rc=$?; trap - EXIT
 if [[ "$rc" -eq 0 ]]; then STOP_REASON=target_generation_5_completed; else STOP_REASON="technical_error_exit_$rc"; fi
 write_summary || echo "WARNING: failed to update summary." >&2
 echo "Last completed generation: Gen$COMPLETED"
 echo "Last completed network: ${PARENT_NET:-none}"
 echo "Summary: $RUN_REL/summary.json"
 exit "$rc"
}
trap on_exit EXIT
echo "Stage 0 NNUE iterative training: Gen0..Gen5; lambda=0.5 for all six generations."
echo "Gen0 classical-search data + scratch training; Gen1..5 use previous NNUE for data and initialization."
echo "No strength match/promotion gate; successfully trained models are passed forward."
bash scripts/verify_stage0_runtime.sh
write_summary
for ((g=COMPLETED+1; g<=TARGET_GENERATION; g++)); do
 name="Gen$g" tag="$RUN_ID-gen$g"
 layout="$LAYOUT_BASE/gen$g" train_data="$DATA_BASE/gen$g-data" ood_data="$DATA_BASE/gen$g-ood"
 from_name="$PARENT_NAME" from_net="$PARENT_NET"
 if [[ "$g" -eq 0 ]]; then
  ntrain="$GEN0_TRAIN_COUNT" nval="$GEN0_VAL_COUNT" epoch_size="$GEN0_EPOCH_SIZE"
  use_nnue=false eval_file=none parent_sha=none
 else
  ntrain="$GEN_TRAIN_COUNT" nval="$GEN_VAL_COUNT" epoch_size="$GEN_EPOCH_SIZE"
  use_nnue=true parent_sha="$(sha "$PARENT_NET")" eval_file="$PARENT_NET"
  bash scripts/verify_stage0_nnue_file.sh "$PARENT_NET" "$RUN_REL/gen$g-parent-preflight.log"
 fi
 seed="$(python3 - "$tag" <<'PYSEED'
import hashlib,sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8],"big"))
PYSEED
)"
 if [[ ! -s "$ROOT/$layout/train.epd" || ! -s "$ROOT/$layout/ood.epd" || ! -s "$ROOT/$layout/layout_books.json" ]]; then
  [[ ! -e "$ROOT/$layout" ]] || { echo "Incomplete layout folder: $layout" >&2; exit 1; }
  python3 scripts/generate_stage0_layout_books.py --output-dir "$layout" --train-layouts "$TRAIN_LAYOUTS" --ood-layouts "$OOD_LAYOUTS" --seed "$seed" \
   --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" --variant-config variants/augmentchess_stage0_nnue.ini
 fi
 train_book="$layout/train.epd" ood_book="$layout/ood.epd"
 if ! dataset_ready "$train_data" "$ntrain" "$nval" "$tag" "$use_nnue" "$eval_file" "$parent_sha"; then
  STAGE0_DATA_DIR="$train_data" TRAIN_BOOK="$train_book" VALIDATION_BOOK="$train_book" LAYOUT_SPLIT_MODE=same_book_independent_games \
  TRAIN_COUNT="$ntrain" VAL_COUNT="$nval" DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" DATASET_SEED_TAG="$tag" \
  SEARCH_USE_NNUE="$use_nnue" SEARCH_EVAL_FILE="$eval_file" bash scripts/generate_stage0_nnue_data.sh
 fi
 ood_tag="$tag-ood"
 if ! dataset_ready "$ood_data" 1 "$OOD_VAL_COUNT" "$ood_tag" "$use_nnue" "$eval_file" "$parent_sha"; then
  STAGE0_DATA_DIR="$ood_data" TRAIN_BOOK="$ood_book" VALIDATION_BOOK="$ood_book" LAYOUT_SPLIT_MODE=same_book_independent_games \
  TRAIN_COUNT=1 VAL_COUNT="$OOD_VAL_COUNT" DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" DATASET_SEED_TAG="$ood_tag" \
  SEARCH_USE_NNUE="$use_nnue" SEARCH_EVAL_FILE="$eval_file" bash scripts/generate_stage0_nnue_data.sh
 fi
 candidate="$train_data/augmentchess-stage0.nnue"
 rm -f "$ROOT/$candidate"
 STAGE0_DATA_DIR="$train_data" LAMBDA="$TRAIN_LAMBDA" RESUME_FROM_NET="$from_net" BATCH_SIZE="$BATCH_SIZE" \
 EPOCH_SIZE="$epoch_size" VALIDATION_SIZE="$nval" EPOCHS="$EPOCHS" TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
 bash scripts/train_stage0_nnue.sh "$TRAIN_MODE"
 [[ -s "$ROOT/$candidate" ]] || { echo "Candidate missing: $candidate" >&2; exit 1; }
 bash scripts/verify_stage0_nnue_file.sh "$candidate" "$RUN_REL/gen$g-candidate-preflight.log"
 "$PYTHON" scripts/evaluate_stage0_nnue_targets.py --model serialized --network "$candidate" \
  --train-bin "$train_data/train.bin" --validation-bin "$train_data/validation.bin" \
  --train-limit "$ntrain" --validation-limit "$nval" --batch-size "$EVAL_BATCH_SIZE" --trainer-dir "$TRAINER_DIR" \
  | tee "$ROOT/$train_data/target_fit_metrics.log"
 "$PYTHON" scripts/evaluate_stage0_nnue_targets.py --model serialized --network "$candidate" \
  --train-bin "$ood_data/train.bin" --validation-bin "$ood_data/validation.bin" \
  --train-limit 1 --validation-limit "$OOD_VAL_COUNT" --batch-size "$EVAL_BATCH_SIZE" --trainer-dir "$TRAINER_DIR" \
  | tee "$ROOT/$ood_data/ood_metrics.log"
 cat > "$ROOT/$RUN_REL/gen$g-manifest.txt" <<EOF_GEN
generation=$name
lambda=$TRAIN_LAMBDA
parent_model=$from_name
parent_network=$from_net
parent_network_sha256=$parent_sha
search_use_nnue=$use_nnue
search_eval_file=$eval_file
search_eval_sha256=$parent_sha
train_data=$train_data
ood_data=$ood_data
candidate_network=$candidate
candidate_network_sha256=$(sha "$candidate")
train_records=$ntrain
validation_records=$nval
ood_validation_records=$OOD_VAL_COUNT
EOF_GEN
 printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$g" "$name" "$candidate" "$(sha "$candidate")" \
  "$from_name" "$from_net" "$parent_sha" "$train_data" "$ood_data" "$TRAIN_LAMBDA" >> "$HISTORY"
 PARENT_NAME="$name" PARENT_NET="$candidate" COMPLETED="$g"
 write_summary
 echo "$name complete; forwarded as next generation's evaluator and initialization."
done
[[ "$COMPLETED" -eq "$TARGET_GENERATION" && -s "$ROOT/$PARENT_NET" ]] || { echo "Gen5 not completed." >&2; exit 1; }
mkdir -p "$ROOT/training_data/stage0"
cp "$ROOT/$PARENT_NET" "$ROOT/training_data/stage0/augmentchess-stage0.nnue"
FINAL="training_data/stage0/augmentchess-stage0.nnue"
cat > "$ROOT/$RUN_REL/pipeline_manifest.txt" <<EOF_FINAL
variant=augmentchess-stage0
run_id=$RUN_ID
target_generation=Gen5
completed_generation=Gen$COMPLETED
lambda=$TRAIN_LAMBDA
final_model=$PARENT_NAME
final_network=$PARENT_NET
final_network_sha256=$(sha "$PARENT_NET")
canonical_network=$FINAL
canonical_network_sha256=$(sha "$FINAL")
strength_comparisons_performed=0
strength_based_promotion=false
EOF_FINAL
sha256sum "$ROOT/$RUN_REL/pipeline_manifest.txt" "$ROOT/$FINAL" > "$ROOT/$RUN_REL/artifacts.sha256"
bash scripts/verify_stage0_nnue_file.sh "$FINAL" "$RUN_REL/final_preflight.log"
echo "STAGE 0 Gen0..Gen5 training complete: $FINAL"
