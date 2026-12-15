#!/usr/bin/env bash
# Stage 1 NNUE self-training: Stage 0 transfer initializes Gen0; Gen0 teacher remains Classical.
# Every generation uses lambda=0.5. Train layouts change by generation;
# validation layouts are fixed within a run and never overlap train layouts.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODE="${1:-full}"
readonly TARGET_GENERATION=5 TRAIN_LAMBDA=0.5 PIPELINE_SCHEMA=6
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch-stage1}"
PYTHON="${PYTHON:-$TRAINER_DIR/env/bin/python}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools-stage1}/src/stockfish}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-${STAGE1_NNUE_ENGINE_BUILD_DIR:-$ROOT/build/fairy-stockfish-stage0-stage1-nnue}/engine/src/stockfish}"
GENERATOR_THREADS="${GENERATOR_THREADS:-20}" GENERATOR_HASH_MB="${GENERATOR_HASH_MB:-1024}" TORCH_THREADS="${TORCH_THREADS:-8}"
EVAL_BATCH_SIZE="${EVAL_BATCH_SIZE:-1024}"
case "$MODE" in
 smoke)
  TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-4}" VALIDATION_LAYOUTS="${VALIDATION_LAYOUTS:-2}"
  GEN0_TRAIN_COUNT="${GEN0_TRAIN_COUNT:-20000}" GEN0_VAL_COUNT="${GEN0_VAL_COUNT:-5000}"
  GEN_TRAIN_COUNT="${GEN_TRAIN_COUNT:-20000}" GEN_VAL_COUNT="${GEN_VAL_COUNT:-5000}"
  DEPTH="${DEPTH:-4}" BATCH_SIZE="${BATCH_SIZE:-256}"
  GEN0_EPOCH_SIZE="${GEN0_EPOCH_SIZE:-4096}" GEN_EPOCH_SIZE="${GEN_EPOCH_SIZE:-4096}"
  EPOCHS="${EPOCHS:-1}" TRAIN_MODE=smoke ;;
 full)
  TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-256}" VALIDATION_LAYOUTS="${VALIDATION_LAYOUTS:-64}"
  GEN0_TRAIN_COUNT="${GEN0_TRAIN_COUNT:-2000000}" GEN0_VAL_COUNT="${GEN0_VAL_COUNT:-200000}"
  GEN_TRAIN_COUNT="${GEN_TRAIN_COUNT:-5000000}" GEN_VAL_COUNT="${GEN_VAL_COUNT:-500000}"
  DEPTH="${DEPTH:-6}" BATCH_SIZE="${BATCH_SIZE:-2048}"
  GEN0_EPOCH_SIZE="${GEN0_EPOCH_SIZE:-2000000}" GEN_EPOCH_SIZE="${GEN_EPOCH_SIZE:-5000000}"
  EPOCHS="${EPOCHS:-5}" TRAIN_MODE=full ;;
 *) echo "Usage: $0 [smoke|full]" >&2; exit 2 ;;
esac
RANDOM_MULTIPV_DEPTH="${RANDOM_MULTIPV_DEPTH:-$DEPTH}"
RANDOM_MOVE_COUNT="${RANDOM_MOVE_COUNT:-8}"
RANDOM_MULTIPV_COUNT="${RANDOM_MULTIPV_COUNT:-4}"
RANDOM_MULTIPV_DIFF="${RANDOM_MULTIPV_DIFF:-100}"
for v in "$TRAIN_LAYOUTS" "$VALIDATION_LAYOUTS" "$GEN0_TRAIN_COUNT" "$GEN0_VAL_COUNT" "$GEN_TRAIN_COUNT" "$GEN_VAL_COUNT" "$DEPTH" "$BATCH_SIZE" "$GEN0_EPOCH_SIZE" "$GEN_EPOCH_SIZE" "$EPOCHS" "$GENERATOR_THREADS" "$GENERATOR_HASH_MB" "$RANDOM_MULTIPV_DEPTH" "$RANDOM_MOVE_COUNT" "$RANDOM_MULTIPV_COUNT" "$RANDOM_MULTIPV_DIFF" "$TORCH_THREADS" "$EVAL_BATCH_SIZE"; do
 [[ "$v" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got $v" >&2; exit 2; }
done
[[ "$RANDOM_MULTIPV_DEPTH" -le "$DEPTH" ]] || {
 echo "RANDOM_MULTIPV_DEPTH must be <= DEPTH." >&2; exit 2;
}
[[ "$TRAIN_LAYOUTS" -ge 2 && "$VALIDATION_LAYOUTS" -ge 2 ]] || {
 echo "Need at least two disjoint Train/Validation layout families." >&2; exit 2;
}
[[ -x "$PYTHON" && -x "$TOOLS_BIN" && -x "$ENGINE_BIN" ]] || {
 echo "Run Stage 1 setup scripts first; trainer/generator/runtime missing." >&2; exit 1;
}
[[ "$PYTHON" == /* ]] || PYTHON="$ROOT/$PYTHON"

RESUME_ID="${STAGE1_ITERATIVE_RUN_ID:-}"
if [[ -n "$RESUME_ID" ]]; then
 [[ "$RESUME_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid STAGE1_ITERATIVE_RUN_ID." >&2; exit 2; }
 RUN_ID="$RESUME_ID"
else
 RUN_ID="${STAGE1_RUN_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID}"
 [[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid STAGE1_RUN_STAMP." >&2; exit 2; }
fi
EXPERIMENT_SEED_TAG="${STAGE1_EXPERIMENT_SEED_TAG:-$RUN_ID}"
[[ "$EXPERIMENT_SEED_TAG" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid STAGE1_EXPERIMENT_SEED_TAG." >&2; exit 2; }
RUN_REL="training_data/stage1/iterative_runs/$RUN_ID"
LAYOUT_BASE="training_data/stage1/layout_books/$RUN_ID"
DATA_BASE="training_data/stage1/iterative/$RUN_ID"
VALIDATION_LAYOUT_DIR="$LAYOUT_BASE/validation"
VALIDATION_BOOK="$VALIDATION_LAYOUT_DIR/validation.epd"
HISTORY="$ROOT/$RUN_REL/history.tsv"
SUMMARY="$ROOT/$RUN_REL/summary.json"

STAGE0_NNUE_SOURCE="${STAGE0_NNUE_SOURCE:-$ROOT/training_data/stage0/augmentchess-stage0.nnue}"
if [[ "$STAGE0_NNUE_SOURCE" != /* ]]; then
 STAGE0_NNUE_SOURCE="$ROOT/$STAGE0_NNUE_SOURCE"
fi
STAGE1_INITIAL_NETWORK_REL="${STAGE1_INITIAL_NETWORK_REL:-training_data/stage1/initialization/augmentchess-stage1-from-stage0.nnue}"
[[ "$STAGE1_INITIAL_NETWORK_REL" != /* && "$STAGE1_INITIAL_NETWORK_REL" != *[[:space:]]* ]] || {
 echo "STAGE1_INITIAL_NETWORK_REL must be repository-relative without whitespace." >&2; exit 2;
}
STAGE1_INITIAL_NETWORK="$ROOT/$STAGE1_INITIAL_NETWORK_REL"
mkdir -p "$(dirname "$STAGE1_INITIAL_NETWORK")"

STAGE0_SOURCE_SHA256="$(sha256sum "$STAGE0_NNUE_SOURCE" | awk '{print $1}')"
echo "Transfer Stage 0 NNUE into the Stage 1 24-type feature schema."
"$PYTHON" "$ROOT/scripts/transfer_stage0_nnue_to_stage1.py" \
 --source "$STAGE0_NNUE_SOURCE" --output "$STAGE1_INITIAL_NETWORK" \
 --trainer-dir "$TRAINER_DIR" \
 --stage0-config "$ROOT/variants/augmentchess_stage0_nnue.ini" \
 --stage1-config "$ROOT/variants/augmentchess_stage1_nnue.ini"
bash scripts/verify_stage1_nnue_file.sh "$STAGE1_INITIAL_NETWORK_REL" \
 "$ROOT/build/stage1_stage0_transfer_preflight.log"
[[ "$(sha256sum "$STAGE0_NNUE_SOURCE" | awk '{print $1}')" == "$STAGE0_SOURCE_SHA256" ]] || {
 echo "Stage 0 source network changed while the Stage 1 transfer was running." >&2; exit 1;
}
STAGE1_INITIAL_NETWORK_SHA256="$(sha256sum "$STAGE1_INITIAL_NETWORK" | awk '{print $1}')"

if [[ -n "$RESUME_ID" ]]; then
 [[ -s "$HISTORY" && -s "$SUMMARY" ]] || { echo "Cannot resume: missing history/summary in $RUN_REL." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("pipeline_schema",0))' "$SUMMARY")" == "$PIPELINE_SCHEMA" ]] || {
  echo "This run uses an older pipeline schema and cannot be resumed with the disjoint-layout pipeline." >&2; exit 1;
 }
 COMPLETED="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["completed_generation"])' "$SUMMARY")"
 PARENT_NAME="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("final_model_name") or "none")' "$SUMMARY")"
 PARENT_NET="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("final_network") or "")' "$SUMMARY")"
  [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("stage0_source_sha256") or "")' "$SUMMARY")" == "$STAGE0_SOURCE_SHA256" ]] || {
   echo "Stage 0 source network SHA-256 differs from the original run." >&2; exit 1;
  }
  [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("stage1_initial_network_sha256") or "")' "$SUMMARY")" == "$STAGE1_INITIAL_NETWORK_SHA256" ]] || {
   echo "Transferred Stage 1 initialization SHA-256 differs from the original run." >&2; exit 1;
  }
  [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("stage1_initial_network") or "")' "$SUMMARY")" == "$STAGE1_INITIAL_NETWORK_REL" ]] || {
   echo "Transferred Stage 1 initialization path differs from the original run." >&2; exit 1;
  }
 [[ "$COMPLETED" =~ ^-1$|^[0-5]$ ]] || { echo "Bad completed_generation: $COMPLETED" >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["target_generation"])' "$SUMMARY")" == 5 ]] || { echo "Resume target is not Gen5." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["lambda"])' "$SUMMARY")" == 0.5 ]] || { echo "Resume lambda is not 0.5." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["mode"])' "$SUMMARY")" == "$MODE" ]] || { echo "Resume mode differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["generator_threads"])' "$SUMMARY")" == "$GENERATOR_THREADS" ]] || { echo "Resume generator threads differ from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["generator_hash_mb"])' "$SUMMARY")" == "$GENERATOR_HASH_MB" ]] || { echo "Resume generator Hash differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["search_depth"])' "$SUMMARY")" == "$DEPTH" ]] || { echo "Resume teacher depth differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["random_multipv_depth"])' "$SUMMARY")" == "$RANDOM_MULTIPV_DEPTH" ]] || { echo "Resume Random MultiPV depth differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["random_move_count"])' "$SUMMARY")" == "$RANDOM_MOVE_COUNT" ]] || { echo "Resume random move count differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["random_multipv_count"])' "$SUMMARY")" == "$RANDOM_MULTIPV_COUNT" ]] || { echo "Resume MultiPV count differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["random_multipv_diff"])' "$SUMMARY")" == "$RANDOM_MULTIPV_DIFF" ]] || { echo "Resume MultiPV score window differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("experiment_seed_tag",sys.argv[2]))' "$SUMMARY" "$RUN_ID")" == "$EXPERIMENT_SEED_TAG" ]] || { echo "Resume experiment seed tag differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["train_layout_families_per_generation"])' "$SUMMARY")" == "$TRAIN_LAYOUTS" ]] || { echo "Train layout count differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["validation_layout_families"])' "$SUMMARY")" == "$VALIDATION_LAYOUTS" ]] || { echo "Validation layout count differs from the original run." >&2; exit 1; }
 [[ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["validation_layout_book"])' "$SUMMARY")" == "$VALIDATION_BOOK" ]] || { echo "Validation layout path differs from the original run." >&2; exit 1; }
 if [[ "$COMPLETED" -ge 0 ]]; then
  [[ -s "$ROOT/$PARENT_NET" ]] || { echo "Missing resume network: $PARENT_NET" >&2; exit 1; }
 else
  PARENT_NAME=Stage0-Gen5 PARENT_NET="$STAGE1_INITIAL_NETWORK_REL"
  [[ -s "$ROOT/$PARENT_NET" ]] || { echo "Missing transferred Stage 0 initialization: $PARENT_NET" >&2; exit 1; }
 fi
 grep -q '^generation[[:space:]]' "$HISTORY" || { echo "Invalid history header." >&2; exit 1; }
 [[ -s "$ROOT/$VALIDATION_BOOK" ]] || { echo "Missing fixed validation layout book: $VALIDATION_BOOK" >&2; exit 1; }
 EXPECTED_VALIDATION_SHA="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("validation_layout_book_sha256") or "")' "$SUMMARY")"
 ACTUAL_VALIDATION_SHA="$(sha256sum "$ROOT/$VALIDATION_BOOK" | awk '{print $1}')"
 [[ -n "$EXPECTED_VALIDATION_SHA" && "$EXPECTED_VALIDATION_SHA" == "$ACTUAL_VALIDATION_SHA" ]] || {
  echo "Fixed validation layout book SHA-256 differs from the original run." >&2; exit 1;
 }
else
 [[ ! -e "$ROOT/$RUN_REL" ]] || { echo "Run exists; use STAGE1_ITERATIVE_RUN_ID=$RUN_ID to resume." >&2; exit 1; }
 mkdir -p "$ROOT/$RUN_REL"
 printf 'generation\tmodel\tnetwork\tsha256\tparent_model\tparent_network\tparent_sha256\tdata_dir\ttrain_layout_book\tvalidation_layout_book\tvalidation_layout_sha256\tlambda\n' > "$HISTORY"
 COMPLETED=-1 PARENT_NAME=Stage0-Gen5 PARENT_NET="$STAGE1_INITIAL_NETWORK_REL"
fi

exec > >(tee -a "$ROOT/$RUN_REL/iterative_loop.log") 2>&1
STOP_REASON=in_progress
sha() { sha256sum "$ROOT/$1" | awk '{print $1}'; }

dataset_ready() {
 local rel="$1" nt="$2" nv="$3" tag="$4" use="$5" eval="$6" evalsha="$7"
 local train_layout_sha="$8" validation_layout_sha="$9" d="$ROOT/$1"
 local depth="${10}" threads="${11}" hash_mb="${12}" multipv_depth="${13}" move_count="${14}" multipv_count="${15}" multipv_diff="${16}"
 [[ -s "$d/train.bin" && -s "$d/validation.bin" && -s "$d/manifest.txt" && -s "$d/dataset.sha256" ]] || return 1
 [[ "$(stat -c %s "$d/train.bin")" -eq "$((nt*136))" && "$(stat -c %s "$d/validation.bin")" -eq "$((nv*136))" ]] || return 1
 (cd "$ROOT" && sha256sum -c "$rel/dataset.sha256" >/dev/null 2>&1) || return 1
 grep -Fxq "dataset_seed_tag=$tag" "$d/manifest.txt" &&
 grep -Fxq "search_use_nnue=$use" "$d/manifest.txt" &&
 grep -Fxq "search_eval_file=$eval" "$d/manifest.txt" &&
 grep -Fxq "search_eval_sha256=$evalsha" "$d/manifest.txt" &&
 grep -Fxq "train_book_sha256=$train_layout_sha" "$d/manifest.txt" &&
 grep -Fxq "validation_book_sha256=$validation_layout_sha" "$d/manifest.txt" &&
 grep -Fxq "depth=$depth" "$d/manifest.txt" &&
 grep -Fxq "threads=$threads" "$d/manifest.txt" &&
 grep -Fxq "hash_mb=$hash_mb" "$d/manifest.txt" &&
 grep -Fxq "random_multi_pv_depth=$multipv_depth" "$d/manifest.txt" &&
 grep -Fxq "random_move_count=$move_count" "$d/manifest.txt" &&
 grep -Fxq "random_multi_pv=$multipv_count" "$d/manifest.txt" &&
 grep -Fxq "random_multi_pv_diff=$multipv_diff" "$d/manifest.txt"
}

write_summary() {
 python3 - "$RUN_ID" "$MODE" "$COMPLETED" "$PARENT_NAME" "$PARENT_NET" "$STOP_REASON" "$RUN_REL" "$HISTORY" "$VALIDATION_BOOK" "$VALIDATION_LAYOUTS" "$TRAIN_LAYOUTS" "$GENERATOR_THREADS" "$GENERATOR_HASH_MB" "$RANDOM_MULTIPV_DEPTH" "$DEPTH" "$RANDOM_MOVE_COUNT" "$RANDOM_MULTIPV_COUNT" "$RANDOM_MULTIPV_DIFF" "$EXPERIMENT_SEED_TAG" "$STAGE0_NNUE_SOURCE" "$STAGE0_SOURCE_SHA256" "$STAGE1_INITIAL_NETWORK_REL" "$STAGE1_INITIAL_NETWORK_SHA256" <<'PY'
import csv,hashlib,json,sys
from pathlib import Path
rid,mode,done,name,net,reason,run_dir,hist,val_book,val_layouts,train_layouts,gen_threads,gen_hash,multipv_depth,search_depth,move_count,multipv_count,multipv_diff,experiment_seed_tag,stage0_source,stage0_source_sha,initial_network,initial_network_sha=sys.argv[1:]
with open(hist,newline="",encoding="utf-8") as f:
    rows=list(csv.DictReader(f,delimiter="\t"))
validation_path=Path(val_book)
validation_sha256=(
    hashlib.sha256(validation_path.read_bytes()).hexdigest()
    if validation_path.is_file() else None
)
obj={
 "pipeline_schema":6,"run_id":rid,"mode":mode,"target_generation":5,"lambda":0.5,
 "piece_types":24,"max_pieces":48,"data_size_bits":1024,"packed_record_bytes":136,
 "gen0_teacher":"stage0-gen5-transfer","gen0_initialization":"stage0-gen5-transfer","stage0_network_used_as_gen0_teacher":True,
 "stage0_source_network":stage0_source,
 "stage0_source_sha256":stage0_source_sha,"stage1_initial_network":initial_network,
 "stage1_initial_network_sha256":initial_network_sha,
 "generator_threads":int(gen_threads),"generator_hash_mb":int(gen_hash),
 "search_depth":int(search_depth),"random_multipv_depth":int(multipv_depth),
 "random_move_count":int(move_count),"random_multipv_count":int(multipv_count),
 "random_multipv_diff":int(multipv_diff),"experiment_seed_tag":experiment_seed_tag,
 "completed_generation":int(done),"final_model_name":name if net else None,
 "final_network":net or None,
 "canonical_network":"training_data/stage1/augmentchess-stage1.nnue" if int(done)==5 else None,
 "validation_layout_book":val_book,"validation_layout_book_sha256":validation_sha256,
 "validation_layout_families":int(val_layouts),
 "train_layout_families_per_generation":int(train_layouts),
 "stop_reason":reason,"strength_comparisons_performed":0,
 "strength_based_promotion":False,"early_stopping_on_strength":False,"history":rows}
with open(f"{run_dir}/summary.json","w",encoding="utf-8") as f:
    json.dump(obj,f,indent=2); f.write("\n")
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

echo "Stage 1 NNUE iterative training: Stage 0 Gen5 transfer is both Gen0 teacher and initialization; then Gen1..Gen5; lambda=0.5."
echo "Gen0 teacher=Stage0-Gen5 transferred NNUE; initialization=the same Stage 1-compatible network."
echo "Train layouts are regenerated per generation; a disjoint validation layout set is fixed for this run."
echo "No separate OOD dataset. Validation is the held-out-layout evaluation."
echo "No strength match/promotion gate; successfully trained models are passed forward."
echo "Generator: threads=$GENERATOR_THREADS hash_mb=$GENERATOR_HASH_MB teacher_depth=$DEPTH random_multipv_depth=$RANDOM_MULTIPV_DEPTH random_move_count=$RANDOM_MOVE_COUNT multipv_count=$RANDOM_MULTIPV_COUNT multipv_diff=$RANDOM_MULTIPV_DIFF experiment_seed_tag=$EXPERIMENT_SEED_TAG"
bash scripts/verify_stage1_nnue_runtime.sh

if [[ ! -s "$ROOT/$VALIDATION_BOOK" ]]; then
 [[ ! -e "$ROOT/$VALIDATION_LAYOUT_DIR" ]] || { echo "Incomplete validation layout folder: $VALIDATION_LAYOUT_DIR" >&2; exit 1; }
 validation_seed="$(python3 - "$EXPERIMENT_SEED_TAG-validation-layouts" <<'PYSEED'
import hashlib,sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8],"big"))
PYSEED
)"
 python3 scripts/generate_stage1_layout_books.py --mode validation-only --output-dir "$VALIDATION_LAYOUT_DIR" \
  --train-layouts 0 --validation-layouts "$VALIDATION_LAYOUTS" --seed "$validation_seed" \
  --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" --variant-config variants/augmentchess_stage1_nnue.ini
fi
write_summary

for ((g=COMPLETED+1; g<=TARGET_GENERATION; g++)); do
 name="Gen$g" tag="$EXPERIMENT_SEED_TAG-gen$g"
 layout="$LAYOUT_BASE/gen$g" train_data="$DATA_BASE/gen$g-data"
 from_name="$PARENT_NAME" from_net="$PARENT_NET"
 if [[ "$g" -eq 0 ]]; then
  ntrain="$GEN0_TRAIN_COUNT" nval="$GEN0_VAL_COUNT" epoch_size="$GEN0_EPOCH_SIZE"
  # Stage 0 Gen5 is the predecessor of Stage 1 Gen0; use its transferred NNUE as teacher.
  teacher_use_nnue=true teacher_eval_file="$from_net" teacher_sha="$(sha "$from_net")"
 else
  ntrain="$GEN_TRAIN_COUNT" nval="$GEN_VAL_COUNT" epoch_size="$GEN_EPOCH_SIZE"
  # From Gen1 onward, the preceding Stage 1 NNUE is both teacher and initializer.
  teacher_use_nnue=true teacher_eval_file="$from_net" teacher_sha="$(sha "$from_net")"
 fi
 # Stage 0 Gen5 has been transferred into the Stage 1 feature schema. The resulting
 # Stage 1-compatible network is used as both the Gen0 teacher and initialization.
 parent_sha="$(sha "$from_net")"
 bash scripts/verify_stage1_nnue_file.sh "$from_net" "$RUN_REL/gen$g-initialization-preflight.log"

 seed="$(python3 - "$tag-train-layouts" <<'PYSEED'
import hashlib,sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8],"big"))
PYSEED
)"
 if [[ ! -s "$ROOT/$layout/train.epd" || ! -s "$ROOT/$layout/layout_books.json" ]]; then
  [[ ! -e "$ROOT/$layout" ]] || { echo "Incomplete train layout folder: $layout" >&2; exit 1; }
  python3 scripts/generate_stage1_layout_books.py --mode train-only --output-dir "$layout" \
   --train-layouts "$TRAIN_LAYOUTS" --validation-layouts 0 --exclude-book "$VALIDATION_BOOK" --seed "$seed" \
   --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" --variant-config variants/augmentchess_stage1_nnue.ini
 fi

 train_book="$layout/train.epd"
 train_layout_sha="$(sha "$train_book")"
 validation_layout_sha="$(sha "$VALIDATION_BOOK")"
 if ! dataset_ready "$train_data" "$ntrain" "$nval" "$tag" "$teacher_use_nnue" "$teacher_eval_file" "$teacher_sha" "$train_layout_sha" "$validation_layout_sha" "$DEPTH" "$GENERATOR_THREADS" "$GENERATOR_HASH_MB" "$RANDOM_MULTIPV_DEPTH" "$RANDOM_MOVE_COUNT" "$RANDOM_MULTIPV_COUNT" "$RANDOM_MULTIPV_DIFF"; then
  STAGE1_DATA_DIR="$train_data" TRAIN_BOOK="$train_book" VALIDATION_BOOK="$VALIDATION_BOOK" LAYOUT_SPLIT_MODE=disjoint \
  TRAIN_COUNT="$ntrain" VAL_COUNT="$nval" DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" GENERATOR_THREADS="$GENERATOR_THREADS" \
  GENERATOR_HASH_MB="$GENERATOR_HASH_MB" RANDOM_MULTIPV_DEPTH="$RANDOM_MULTIPV_DEPTH" \
  RANDOM_MOVE_COUNT="$RANDOM_MOVE_COUNT" RANDOM_MULTIPV_COUNT="$RANDOM_MULTIPV_COUNT" RANDOM_MULTIPV_DIFF="$RANDOM_MULTIPV_DIFF" \
  DATASET_SEED_TAG="$tag" SEARCH_USE_NNUE="$teacher_use_nnue" SEARCH_EVAL_FILE="$teacher_eval_file" bash scripts/generate_stage1_nnue_data.sh
 fi

 candidate="$train_data/augmentchess-stage1.nnue"
 rm -f "$ROOT/$candidate"
 STAGE1_DATA_DIR="$train_data" LAMBDA="$TRAIN_LAMBDA" RESUME_FROM_NET="$from_net" BATCH_SIZE="$BATCH_SIZE" \
 EPOCH_SIZE="$epoch_size" VALIDATION_SIZE="$nval" EPOCHS="$EPOCHS" TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
 VALIDATE_EVERY_N_EPOCHS=0 \
 bash scripts/train_stage1_nnue.sh "$TRAIN_MODE"
 [[ -s "$ROOT/$candidate" ]] || { echo "Candidate missing: $candidate" >&2; exit 1; }
 bash scripts/verify_stage1_nnue_file.sh "$candidate" "$RUN_REL/gen$g-candidate-preflight.log"

 "$PYTHON" scripts/evaluate_stage1_nnue_targets.py --model serialized --only-validation --network "$candidate" \
  --validation-bin "$train_data/validation.bin" \
  --validation-limit "$nval" --batch-size "$EVAL_BATCH_SIZE" --trainer-dir "$TRAINER_DIR" \
  | tee "$ROOT/$train_data/heldout_validation_metrics.log"

 cat > "$ROOT/$RUN_REL/gen$g-manifest.txt" <<EOF_GEN
generation=$name
lambda=$TRAIN_LAMBDA
parent_model=$from_name
parent_network=$from_net
parent_network_sha256=$parent_sha
search_use_nnue=$teacher_use_nnue
search_eval_file=$teacher_eval_file
search_eval_sha256=$teacher_sha
train_data=$train_data
train_layout_book=$train_book
train_layout_sha256=$train_layout_sha
validation_layout_book=$VALIDATION_BOOK
validation_layout_sha256=$validation_layout_sha
candidate_network=$candidate
candidate_network_sha256=$(sha "$candidate")
train_records=$ntrain
validation_records=$nval
train_layout_families=$TRAIN_LAYOUTS
validation_layout_families=$VALIDATION_LAYOUTS
generator_threads=$GENERATOR_THREADS
generator_hash_mb=$GENERATOR_HASH_MB
search_depth=$DEPTH
random_multipv_depth=$RANDOM_MULTIPV_DEPTH
random_move_count=$RANDOM_MOVE_COUNT
random_multipv_count=$RANDOM_MULTIPV_COUNT
random_multipv_diff=$RANDOM_MULTIPV_DIFF
experiment_seed_tag=$EXPERIMENT_SEED_TAG
EOF_GEN
 printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$g" "$name" "$candidate" "$(sha "$candidate")" \
  "$from_name" "$from_net" "$parent_sha" "$train_data" "$train_book" "$VALIDATION_BOOK" "$validation_layout_sha" "$TRAIN_LAMBDA" >> "$HISTORY"
 PARENT_NAME="$name" PARENT_NET="$candidate" COMPLETED="$g"
 write_summary
 echo "$name complete; forwarded as next generation's evaluator and initialization."
done

[[ "$COMPLETED" -eq "$TARGET_GENERATION" && -s "$ROOT/$PARENT_NET" ]] || { echo "Gen5 not completed." >&2; exit 1; }
mkdir -p "$ROOT/training_data/stage1"
cp "$ROOT/$PARENT_NET" "$ROOT/training_data/stage1/augmentchess-stage1.nnue"
FINAL="training_data/stage1/augmentchess-stage1.nnue"
cat > "$ROOT/$RUN_REL/pipeline_manifest.txt" <<EOF_FINAL
variant=augmentchess-stage1
run_id=$RUN_ID
pipeline_schema=$PIPELINE_SCHEMA
piece_types=24
max_pieces=48
data_size_bits=1024
packed_record_bytes=136
generator_threads=$GENERATOR_THREADS
generator_hash_mb=$GENERATOR_HASH_MB
search_depth=$DEPTH
random_multipv_depth=$RANDOM_MULTIPV_DEPTH
experiment_seed_tag=$EXPERIMENT_SEED_TAG
gen0_teacher=Stage0-Gen5-transferred-NNUE
gen0_initialization=Stage0-Gen5-transferred-NNUE
stage0_source_network=$STAGE0_NNUE_SOURCE
stage0_source_sha256=$STAGE0_SOURCE_SHA256
stage1_initial_network=$STAGE1_INITIAL_NETWORK_REL
stage1_initial_network_sha256=$STAGE1_INITIAL_NETWORK_SHA256
stage0_source_network=$STAGE0_NNUE_SOURCE
stage0_source_sha256=$STAGE0_SOURCE_SHA256
stage1_initial_network=$STAGE1_INITIAL_NETWORK_REL
stage1_initial_network_sha256=$STAGE1_INITIAL_NETWORK_SHA256
target_generation=Gen5
completed_generation=Gen$COMPLETED
lambda=$TRAIN_LAMBDA
final_model=$PARENT_NAME
final_network=$PARENT_NET
final_network_sha256=$(sha "$PARENT_NET")
canonical_network=$FINAL
canonical_network_sha256=$(sha "$FINAL")
train_layout_families_per_generation=$TRAIN_LAYOUTS
validation_layout_families=$VALIDATION_LAYOUTS
validation_layout_book=$VALIDATION_BOOK
strength_comparisons_performed=0
strength_based_promotion=false
EOF_FINAL
sha256sum "$ROOT/$RUN_REL/pipeline_manifest.txt" "$ROOT/$FINAL" > "$ROOT/$RUN_REL/artifacts.sha256"
bash scripts/verify_stage1_nnue_file.sh "$FINAL" "$RUN_REL/final_preflight.log"
echo "STAGE 1 Gen0..Gen5 training complete: $FINAL"
