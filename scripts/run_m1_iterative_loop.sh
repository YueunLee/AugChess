#!/usr/bin/env bash
# Promote only matched-colour M1 NNUE improvements, then repeat self-play -> train -> match.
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

# Ten additional rounds means Gen2 through Gen11 at most.
MAX_ROUNDS="${MAX_ROUNDS:-10}"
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
LAMBDA="${ITER_LAMBDA:-0.5}"
MATCH_NODES="${MATCH_NODES:-5000}"
MATCH_FAMILIES="${MATCH_FAMILIES:-64}"
MATCH_MAX_PLIES="${MATCH_MAX_PLIES:-400}"
MATCH_THREADS="${MATCH_THREADS:-1}"
MATCH_TIMEOUT="${MATCH_TIMEOUT:-600}"
PYTHON="${PYTHON:-$ROOT/build/variant-nnue-pytorch/env/bin/python}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
VARIANT_CONFIG="variants/augmentchess_m1_nnue.ini"

[[ "$MAX_ROUNDS" =~ ^(10|[0-9])$ ]] || { echo "MAX_ROUNDS must be an integer in [0,10]." >&2; exit 2; }
for value in "$TRAIN_LAYOUTS" "$OOD_LAYOUTS" "$TRAIN_COUNT" "$VALIDATION_COUNT" "$OOD_COUNT" \
             "$DEPTH" "$BATCH_SIZE" "$EPOCHS" "$GENERATOR_THREADS" "$TORCH_THREADS" \
             "$MATCH_NODES" "$MATCH_FAMILIES" "$MATCH_MAX_PLIES" "$MATCH_THREADS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done
[[ "$TRAIN_LAYOUTS" -ge 64 && "$OOD_LAYOUTS" -ge 32 ]] || {
  echo "Use at least 64 train and 32 OOD layout families." >&2; exit 2;
}
[[ "$MATCH_FAMILIES" -ge 8 && "$MATCH_FAMILIES" -le "$OOD_LAYOUTS" ]] || {
  echo "MATCH_FAMILIES must be between 8 and OOD_LAYOUTS." >&2; exit 2;
}
[[ "$PYTHON" == /* ]] || PYTHON="$ROOT/$PYTHON"
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON" >&2; exit 1; }
[[ -x "$TOOLS_BIN" && -x "$ENGINE_BIN" ]] || {
  echo "M1 generator/runtime binaries are missing; run scripts/setup_m1_nnue.sh first." >&2; exit 1;
}

INITIAL_ROOT="training_data/m1/retrain_${SOURCE_STAMP}"
BOOTSTRAP_NET="$INITIAL_ROOT-bootstrap/augmentchess-m1.nnue"
LAMBDA05_NET="$INITIAL_ROOT-lambda-ablation/lambda_0p5/augmentchess-m1.nnue"
LAMBDA075_NET="$INITIAL_ROOT-lambda-ablation/lambda_0p75/augmentchess-m1.nnue"
for path in "$BOOTSTRAP_NET" "$LAMBDA05_NET" "$LAMBDA075_NET"; do
  [[ -s "$ROOT/$path" ]] || { echo "Required initial artifact missing: $path" >&2; exit 1; }
done

RUN_ID="${SOURCE_STAMP}-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID"
RUN_DIR="training_data/m1/iterative_runs/$RUN_ID"
mkdir -p "$ROOT/training_data/m1/iterative_runs"
[[ ! -e "$ROOT/$RUN_DIR" ]] || { echo "Refusing to overwrite $RUN_DIR" >&2; exit 1; }
mkdir -p "$ROOT/$RUN_DIR/matches"
LOG="$RUN_DIR/iterative_loop.log"
exec > >(tee -a "$ROOT/$LOG") 2>&1

MATCH_SEED_BASE="${MATCH_SEED:-20261210}"
[[ "$MATCH_SEED_BASE" =~ ^[0-9]+$ ]] || { echo "MATCH_SEED must be a nonnegative integer." >&2; exit 2; }
awk -v v="$MATCH_TIMEOUT" 'BEGIN { if (v !~ /^[0-9]+([.][0-9]+)?$/ || v+0 <= 0) exit 1 }' || {
  echo "MATCH_TIMEOUT must be a positive number of seconds." >&2; exit 2;
}
FAMILYWISE_ALPHA="${FAMILYWISE_ALPHA:-0.05}"
awk -v v="$FAMILYWISE_ALPHA" 'BEGIN { if (v !~ /^[0-9]*([.][0-9]+)?$/ || v+0 <= 0 || v+0 >= 1) exit 1 }' || {
  echo "FAMILYWISE_ALPHA must be strictly between 0 and 1." >&2; exit 2;
}
MATCH_CI_LEVEL="$(python3 - "$FAMILYWISE_ALPHA" "$MAX_ROUNDS" <<'PYALPHA'
import sys
alpha = float(sys.argv[1])
max_rounds = int(sys.argv[2])
# Bonferroni correction for the two initial Gen1-vs-Gen0 screens and
# at most one promotion test in each additional generation.
comparisons = 2 + max_rounds
print(f"{1.0 - alpha / comparisons:.12f}")
PYALPHA
)"
awk -v v="$LAMBDA" 'BEGIN { if (v !~ /^[0-9]+([.][0-9]+)?$/ || v+0 < 0 || v+0 > 1) exit 1 }' || {
  echo "ITER_LAMBDA must be numeric in [0,1]." >&2; exit 2;
}
HISTORY="$ROOT/$RUN_DIR/history.tsv"
printf 'generation\tmodel\tnetwork\tsha256\tmatch_summary\tpromoted\n' > "$HISTORY"

match_pair() {
  local name_a="$1" net_a="$2" name_b="$3" net_b="$4" book="$5" out="$6" seed="$7"
  python3 scripts/run_m1_uci_match.py \
    --engine "$ENGINE_BIN" \
    --candidate-a "$net_a" --candidate-b "$net_b" \
    --name-a "$name_a" --name-b "$name_b" \
    --book "$book" --out-dir "$out" \
    --variant-config "$VARIANT_CONFIG" \
    --nodes "$MATCH_NODES" --max-plies "$MATCH_MAX_PLIES" \
    --max-families "$MATCH_FAMILIES" --threads "$MATCH_THREADS" \
    --timeout "$MATCH_TIMEOUT" --seed "$seed" \
    --confidence-level "$MATCH_CI_LEVEL"
}

promote_a() {
  python3 - "$1" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as f:
    print("1" if json.load(f)["promote_a_over_b"] else "0")
PY
}
promote_b() {
  python3 - "$1" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as f:
    print("1" if json.load(f)["promote_b_over_a"] else "0")
PY
}

sha() { sha256sum "$ROOT/$1" | awk '{print $1}'; }

cat <<EOF
[iterative] source stamp: $SOURCE_STAMP
[iterative] maximum additional rounds: $MAX_ROUNDS (Gen2..Gen$((MAX_ROUNDS + 1)))
[iterative] each match: $MATCH_FAMILIES unseen layout families, 4 FENs/family, both colour assignments
[iterative] search: $MATCH_NODES nodes/move, $MATCH_THREADS thread(s), max $MATCH_MAX_PLIES plies
[iterative] each new generation: $TRAIN_COUNT train / $VALIDATION_COUNT validation / $OOD_COUNT OOD records
[iterative] training target lambda=$LAMBDA; resume from current champion
[iterative] promotion: candidate's layout-cluster bootstrap CI lower bound must exceed 0.5
[iterative] family-wise alpha=$FAMILYWISE_ALPHA over at most $((2 + MAX_ROUNDS)) promotion tests; per-match CI=$MATCH_CI_LEVEL
[iterative] result directory: $RUN_DIR
EOF

# Phase A: determine whether either Gen1 candidate beats the original bootstrap.
echo "========== VERIFY PINNED M1 GENERATOR/RUNTIME =========="
bash scripts/verify_m1_runtime.sh
for spec in \
  "bootstrap:$BOOTSTRAP_NET" \
  "lambda05:$LAMBDA05_NET" \
  "lambda075:$LAMBDA075_NET"; do
  label="${spec%%:*}"
  network="${spec#*:}"
  bash scripts/verify_m1_nnue_file.sh "$network" "$RUN_DIR/${label}_preflight.log"
done

echo "========== GEN1 SCREEN: GENERATE FRESH MATCH LAYOUTS =========="
SCREEN_LAYOUT_DIR="training_data/m1/layout_books/${RUN_ID}-gen1-screen"
SCREEN_SEED="$(python3 - "$RUN_ID-gen1-screen" <<'PYSEED'
import hashlib, sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8], "big"))
PYSEED
)"
python3 scripts/generate_m1_layout_books.py \
  --output-dir "$SCREEN_LAYOUT_DIR" \
  --train-layouts "$OOD_LAYOUTS" --ood-layouts "$OOD_LAYOUTS" \
  --seed "$SCREEN_SEED" --max-candidates-per-layout 100 \
  --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" \
  --variant-config "$VARIANT_CONFIG"
SCREEN_MATCH_BOOK="$SCREEN_LAYOUT_DIR/ood.epd"

echo "========== GEN1 SCREEN: lambda=0.50 vs Bootstrap =========="
match_pair "gen1_lambda05" "$LAMBDA05_NET" "gen0_bootstrap" "$BOOTSTRAP_NET" \
  "$SCREEN_MATCH_BOOK" "$RUN_DIR/matches/gen1_lambda05_vs_gen0" "$MATCH_SEED_BASE"
M05_PROMOTES="$(promote_a "$ROOT/$RUN_DIR/matches/gen1_lambda05_vs_gen0/summary.json")"
printf 'Gen1\tlambda=0.50\t%s\t%s\t%s\t%s\n' \
  "$LAMBDA05_NET" "$(sha "$LAMBDA05_NET")" \
  "$RUN_DIR/matches/gen1_lambda05_vs_gen0/summary.json" "$M05_PROMOTES" >> "$HISTORY"

echo "========== GEN1 SCREEN: lambda=0.75 vs Bootstrap =========="
match_pair "gen1_lambda075" "$LAMBDA075_NET" "gen0_bootstrap" "$BOOTSTRAP_NET" \
  "$SCREEN_MATCH_BOOK" "$RUN_DIR/matches/gen1_lambda075_vs_gen0" "$MATCH_SEED_BASE"
M075_PROMOTES="$(promote_a "$ROOT/$RUN_DIR/matches/gen1_lambda075_vs_gen0/summary.json")"
printf 'Gen1\tlambda=0.75\t%s\t%s\t%s\t%s\n' \
  "$LAMBDA075_NET" "$(sha "$LAMBDA075_NET")" \
  "$RUN_DIR/matches/gen1_lambda075_vs_gen0/summary.json" "$M075_PROMOTES" >> "$HISTORY"

CHAMPION_NET=""
CHAMPION_NAME=""
CHAMPION_MATCH_SUMMARY=""
if [[ "$M05_PROMOTES" == 1 && "$M075_PROMOTES" == 1 ]]; then
  echo "========== GEN1 TIE-BREAK: lambda=0.50 vs lambda=0.75 =========="
  match_pair "gen1_lambda05" "$LAMBDA05_NET" "gen1_lambda075" "$LAMBDA075_NET" \
    "$SCREEN_MATCH_BOOK" "$RUN_DIR/matches/gen1_lambda05_vs_lambda075" "$MATCH_SEED_BASE"
  DIRECT="$ROOT/$RUN_DIR/matches/gen1_lambda05_vs_lambda075/summary.json"
  if [[ "$(promote_a "$DIRECT")" == 1 ]]; then
    CHAMPION_NET="$LAMBDA05_NET"; CHAMPION_NAME="gen1_lambda05"
  elif [[ "$(promote_b "$DIRECT")" == 1 ]]; then
    CHAMPION_NET="$LAMBDA075_NET"; CHAMPION_NAME="gen1_lambda075"
  else
    # Predeclared tie-break: lambda=0.50 had the lower calibrated OOD MSE.
    CHAMPION_NET="$LAMBDA05_NET"; CHAMPION_NAME="gen1_lambda05_tiebreak_ood"
    echo "[promotion] Direct match inconclusive; choose lambda=0.50 by predeclared OOD-MSE tie-break."
  fi
  CHAMPION_MATCH_SUMMARY="$RUN_DIR/matches/gen1_lambda05_vs_lambda075/summary.json"
elif [[ "$M05_PROMOTES" == 1 ]]; then
  CHAMPION_NET="$LAMBDA05_NET"; CHAMPION_NAME="gen1_lambda05"
  CHAMPION_MATCH_SUMMARY="$RUN_DIR/matches/gen1_lambda05_vs_gen0/summary.json"
elif [[ "$M075_PROMOTES" == 1 ]]; then
  CHAMPION_NET="$LAMBDA075_NET"; CHAMPION_NAME="gen1_lambda075"
  CHAMPION_MATCH_SUMMARY="$RUN_DIR/matches/gen1_lambda075_vs_gen0/summary.json"
else
  echo "[stop] Neither Gen1 candidate's adjusted cluster-bootstrap CI clears 0.5 against Gen0."
  echo "[stop] Keep Gen0; do not spend compute generating Gen2 from an unpromoted candidate."
fi

STOP_REASON=""
if [[ -n "$CHAMPION_NET" ]]; then
  echo "[promotion] Initial champion: $CHAMPION_NAME ($CHAMPION_NET)"
  printf 'Gen1\t%s\t%s\t%s\t%s\t1\n' "$CHAMPION_NAME" "$CHAMPION_NET" "$(sha "$CHAMPION_NET")" \
    "$CHAMPION_MATCH_SUMMARY" >> "$HISTORY"
else
  STOP_REASON="gen1_not_significantly_stronger_than_gen0"
fi

# Phase B: each accepted champion generates the next round's self-play corpus.
if [[ -n "$CHAMPION_NET" && "$MAX_ROUNDS" -gt 0 ]]; then
  for ((ROUND=2; ROUND<=MAX_ROUNDS+1; ROUND++)); do
    GEN_NAME="gen${ROUND}"
    GEN_TAG="${RUN_ID}-${GEN_NAME}"
    LAYOUT_DIR="training_data/m1/layout_books/$GEN_TAG"
    DATA_DIR="training_data/m1/iterative/$RUN_ID/$GEN_NAME-data"
    OOD_DIR="training_data/m1/iterative/$RUN_ID/$GEN_NAME-ood"
    CANDIDATE_NET="$DATA_DIR/augmentchess-m1.nnue"
    MATCH_DIR="$RUN_DIR/matches/${GEN_NAME}_vs_${CHAMPION_NAME}"

    echo "========== $GEN_NAME: GENERATE FRESH TRAIN/OOD LAYOUT BOOKS =========="
    LAYOUT_SEED="$(python3 - "$GEN_TAG" <<'PY'
import hashlib, sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode()).digest()[:8], "big"))
PY
)"
    python3 scripts/generate_m1_layout_books.py \
      --output-dir "$LAYOUT_DIR" \
      --train-layouts "$TRAIN_LAYOUTS" --ood-layouts "$OOD_LAYOUTS" \
      --seed "$LAYOUT_SEED" \
      --max-candidates-per-layout 100 \
      --engine "$TOOLS_BIN" --engine "$ENGINE_BIN" \
      --variant-config "$VARIANT_CONFIG"

    echo "========== $GEN_NAME: SELF-PLAY DATA FROM $CHAMPION_NAME =========="
    M1_DATA_DIR="$DATA_DIR" \
    TRAIN_BOOK="$LAYOUT_DIR/train.epd" VALIDATION_BOOK="$LAYOUT_DIR/train.epd" \
    LAYOUT_SPLIT_MODE=same_book_independent_games \
    TRAIN_COUNT="$TRAIN_COUNT" VAL_COUNT="$VALIDATION_COUNT" \
    DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
    DATASET_SEED_TAG="$GEN_TAG" SEARCH_USE_NNUE=true \
    SEARCH_EVAL_FILE="$CHAMPION_NET" \
      bash scripts/generate_m1_nnue_data.sh

    echo "========== $GEN_NAME: HELD-OUT OOD OUTCOME DATA =========="
    M1_DATA_DIR="$OOD_DIR" \
    TRAIN_BOOK="$LAYOUT_DIR/ood.epd" VALIDATION_BOOK="$LAYOUT_DIR/ood.epd" \
    LAYOUT_SPLIT_MODE=same_book_independent_games \
    TRAIN_COUNT=1 VAL_COUNT="$OOD_COUNT" \
    DEPTH="$DEPTH" THREADS="$GENERATOR_THREADS" \
    DATASET_SEED_TAG="$GEN_TAG-ood" SEARCH_USE_NNUE=true \
    SEARCH_EVAL_FILE="$CHAMPION_NET" \
      bash scripts/generate_m1_nnue_data.sh

    echo "========== $GEN_NAME: FINE-TUNE FROM CHAMPION =========="
    M1_DATA_DIR="$DATA_DIR" LAMBDA="$LAMBDA" RESUME_FROM_NET="$CHAMPION_NET" \
    BATCH_SIZE="$BATCH_SIZE" EPOCH_SIZE="$TRAIN_COUNT" \
    VALIDATION_SIZE="$VALIDATION_COUNT" EPOCHS="$EPOCHS" \
    TORCH_THREADS="$TORCH_THREADS" RANDOM_FEN_SKIP=0 \
      bash scripts/train_m1_nnue.sh full
    [[ -s "$ROOT/$CANDIDATE_NET" ]] || { echo "Candidate network missing: $CANDIDATE_NET" >&2; exit 1; }
    bash scripts/verify_m1_nnue_file.sh "$CANDIDATE_NET"

    echo "========== $GEN_NAME: TRAIN-FITTED CALIBRATION DIAGNOSTIC =========="
    "$PYTHON" scripts/evaluate_m1_outcome_calibration.py \
      --train-bin "$DATA_DIR/train.bin" \
      --validation-bin "$DATA_DIR/validation.bin" \
      --ood-validation-bin "$OOD_DIR/validation.bin" \
      --train-limit "$TRAIN_COUNT" \
      --validation-limit "$VALIDATION_COUNT" \
      --ood-limit "$OOD_COUNT" \
      --candidate "champion=$CHAMPION_NET" \
      --candidate "candidate=$CANDIDATE_NET" \
      --output "$DATA_DIR/calibration_metrics.json" \
      | tee "$DATA_DIR/calibration.log"

    echo "========== $GEN_NAME: MATCH CANDIDATE AGAINST INCUMBENT ON FRESH OOD LAYOUTS =========="
    MATCH_SEED_ROUND=$((MATCH_SEED_BASE + ROUND))
    match_pair "$GEN_NAME" "$CANDIDATE_NET" "$CHAMPION_NAME" "$CHAMPION_NET" \
      "$LAYOUT_DIR/ood.epd" "$MATCH_DIR" "$MATCH_SEED_ROUND"
    if [[ "$(promote_a "$ROOT/$MATCH_DIR/summary.json")" == 1 ]]; then
      CHAMPION_NET="$CANDIDATE_NET"
      CHAMPION_NAME="$GEN_NAME"
      printf '%s\t%s\t%s\t%s\t%s\t1\n' "$GEN_NAME" "$CHAMPION_NAME" "$CHAMPION_NET" \
        "$(sha "$CHAMPION_NET")" "$MATCH_DIR/summary.json" >> "$HISTORY"
      echo "[promotion] $GEN_NAME becomes the new champion."
    else
      printf '%s\t%s\t%s\t%s\t%s\t0\n' "$GEN_NAME" "$GEN_NAME" "$CANDIDATE_NET" \
        "$(sha "$CANDIDATE_NET")" "$MATCH_DIR/summary.json" >> "$HISTORY"
      STOP_REASON="${GEN_NAME}_did_not_significantly_improve_over_${CHAMPION_NAME}"
      echo "[stop] $GEN_NAME did not clear the family-wise-adjusted cluster-bootstrap promotion gate."
      break
    fi
  done
fi

if [[ -z "$STOP_REASON" ]]; then
  if [[ "$MAX_ROUNDS" -eq 0 ]]; then
    STOP_REASON="max_rounds_zero_after_gen1_screen"
  else
    STOP_REASON="maximum_additional_rounds_reached"
  fi
fi

python3 - "$RUN_ID" "$RUN_DIR" "$SOURCE_STAMP" "$MAX_ROUNDS" "$CHAMPION_NAME" "$CHAMPION_NET" "$STOP_REASON" "$HISTORY" "$FAMILYWISE_ALPHA" "$MATCH_CI_LEVEL" <<'PY'
import csv, json, sys
(run_id, run_dir, source_stamp, max_rounds, champion_name, champion_net,
 stop_reason, history_path, familywise_alpha, match_ci_level) = sys.argv[1:]
rows = []
with open(history_path, newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f, delimiter="\t"):
        rows.append(row)
out = {
    "run_id": run_id,
    "source_stamp": source_stamp,
    "max_additional_rounds": int(max_rounds),
    "max_generation": int(max_rounds) + 1,
    "final_champion_name": champion_name or "Gen0_bootstrap",
    "final_champion_network": champion_net or f"training_data/m1/retrain_{source_stamp}-bootstrap/augmentchess-m1.nnue",
    "stop_reason": stop_reason,
    "familywise_alpha": float(familywise_alpha),
    "familywise_comparisons": 2 + int(max_rounds),
    "per_match_confidence_level": float(match_ci_level),
    "promotion_rule": "candidate wins only when the lower endpoint of the Bonferroni-adjusted layout-family cluster-bootstrap score CI is > 0.5",
    "history": rows,
}
with open(f"{run_dir}/summary.json", "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2)
    f.write("\n")
PY

echo "========== ITERATIVE M1 TRAINING FINISHED =========="
echo "Final champion: ${CHAMPION_NAME:-Gen0_bootstrap}"
echo "Final network: ${CHAMPION_NET:-$BOOTSTRAP_NET}"
echo "Stop reason: $STOP_REASON"
echo "Summary: $RUN_DIR/summary.json"
echo "History: $RUN_DIR/history.tsv"
