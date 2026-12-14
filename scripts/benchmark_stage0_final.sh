#!/usr/bin/env bash
# One-shot final Stage 0 generator optimization benchmark.
# Runs NNUE resource comparison, depth 8-vs-6 throughput (Classical + NNUE),
# fixed-position depth fidelity, and analysis of the existing MultiPV 4-vs-2 bins.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

RUN_ID="${STAGE0_FINAL_BENCH_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID}"
OUT_DIR="training_data/stage0/final_benchmarks/$RUN_ID"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
COUNT="${STAGE0_FINAL_BENCH_COUNT:-20000}"
DEPTH_HIGH="${STAGE0_FINAL_BENCH_DEPTH_HIGH:-8}"
DEPTH_LOW="${STAGE0_FINAL_BENCH_DEPTH_LOW:-6}"
REPEATS="${STAGE0_FINAL_BENCH_REPEATS:-3}"
FIXED_POSITIONS="${STAGE0_FINAL_FIXED_POSITIONS:-64}"
THREADS="${STAGE0_FINAL_BENCH_THREADS:-20}"
HASH_MB="${STAGE0_FINAL_BENCH_HASH_MB:-1024}"
NNUE_FILE="${STAGE0_FINAL_BENCH_EVAL_NET:-}"
BOOK="${BENCH_BOOK:-}"
SOURCE_MULTIPV_DIR="${BENCH_SOURCE_MULTIPV_RUN_DIR:-}"

for value in "$COUNT" "$DEPTH_HIGH" "$DEPTH_LOW" "$REPEATS" "$FIXED_POSITIONS" "$THREADS" "$HASH_MB"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done
[[ "$DEPTH_LOW" -lt "$DEPTH_HIGH" ]] || { echo "Depth low must be less than depth high." >&2; exit 2; }
[[ "$DEPTH_HIGH" -eq 8 && "$DEPTH_LOW" -eq 6 ]] || {
  echo "This final comparison is defined for teacher depth 8 vs 6." >&2; exit 2;
}
[[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid STAGE0_FINAL_BENCH_ID." >&2; exit 2; }
[[ ! -e "$ROOT/$OUT_DIR" ]] || { echo "Benchmark output already exists: $OUT_DIR" >&2; exit 1; }
[[ -x "$TOOLS_BIN" ]] || { echo "Missing Stage 0 generator: $TOOLS_BIN. Run scripts/setup_stage0_nnue.sh first." >&2; exit 1; }

mkdir -p "$ROOT/$OUT_DIR"
exec > >(tee -a "$ROOT/$OUT_DIR/final_benchmark.log") 2>&1

echo "[final-benchmark] run_id=$RUN_ID"
echo "[final-benchmark] output=$OUT_DIR"

# Auto-select the latest Stage 0 Train EPD book unless explicitly supplied.
if [[ -z "$BOOK" ]]; then
  BOOK="$(find "$ROOT/training_data/stage0/layout_books" -type f -path '*/gen*/train.epd' \
    -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -n 1 | cut -d' ' -f2- || true)"
fi
if [[ "$BOOK" == "$ROOT/"* ]]; then BOOK="${BOOK#"$ROOT/"}"; fi
[[ -n "$BOOK" && -s "$ROOT/$BOOK" ]] || {
  echo "No existing Stage 0 Train EPD book was found. Set BENCH_BOOK to a repository-relative .epd file." >&2
  exit 2
}
[[ "$BOOK" != /* && "$BOOK" != *[[:space:]]* ]] || {
  echo "BENCH_BOOK must be repository-relative and contain no whitespace." >&2; exit 2;
}

# Match the selected book's generation to the network used to generate it:
# GenN data is searched with the Gen(N-1) network. For a Gen0 book, use the
# first available Stage 0 NNUE from the same run as a representative evaluator.
BOOK_RUN_ID=""
BOOK_GENERATION=""
if [[ "$BOOK" =~ ^training_data/stage0/layout_books/([^/]+)/gen([0-9]+)/train[.]epd$ ]]; then
  BOOK_RUN_ID="${BASH_REMATCH[1]}"
  BOOK_GENERATION="${BASH_REMATCH[2]}"
elif [[ "$BOOK" =~ ^training_data/stage0/layout_books/([^/]+)/ ]]; then
  BOOK_RUN_ID="${BASH_REMATCH[1]}"
fi

NNUE_EVALUATOR_GENERATION="user-specified"
NNUE_EVALUATOR_MATCH="user-specified"
if [[ -z "$NNUE_FILE" && -n "$BOOK_RUN_ID" ]]; then
  if [[ -n "$BOOK_GENERATION" && "$BOOK_GENERATION" -ge 1 ]]; then
    TARGET_EVAL_GENERATION=$((BOOK_GENERATION - 1))
  else
    TARGET_EVAL_GENERATION=0
  fi
  for ((candidate_generation=TARGET_EVAL_GENERATION; candidate_generation>=0; candidate_generation--)); do
    candidate_net="training_data/stage0/iterative/$BOOK_RUN_ID/gen$candidate_generation-data/augmentchess-stage0.nnue"
    if [[ -s "$ROOT/$candidate_net" ]]; then
      NNUE_FILE="$candidate_net"
      NNUE_EVALUATOR_GENERATION="Gen$candidate_generation"
      if [[ "$candidate_generation" -eq "$TARGET_EVAL_GENERATION" ]]; then
        NNUE_EVALUATOR_MATCH="matched_parent_generation"
      else
        NNUE_EVALUATOR_MATCH="same_run_earlier_generation_fallback"
      fi
      break
    fi
  done
fi

# If the matched run has no suitable parent network, use the latest available
# generator parent network globally, then the canonical network as a last resort.
if [[ -z "$NNUE_FILE" ]]; then
  candidate_net="$(find "$ROOT/training_data/stage0/iterative" -type f \
    -path '*/gen[0-4]-data/augmentchess-stage0.nnue' \
    -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -n 1 | cut -d' ' -f2- || true)"
  if [[ -n "$candidate_net" ]]; then
    NNUE_FILE="${candidate_net#$ROOT/}"
    NNUE_EVALUATOR_MATCH="latest_global_fallback"
    if [[ "$NNUE_FILE" =~ /gen([0-4])-data/ ]]; then
      NNUE_EVALUATOR_GENERATION="Gen${BASH_REMATCH[1]}"
    fi
  fi
fi
if [[ -z "$NNUE_FILE" && -s "$ROOT/training_data/stage0/augmentchess-stage0.nnue" ]]; then
  NNUE_FILE="training_data/stage0/augmentchess-stage0.nnue"
  NNUE_EVALUATOR_GENERATION="canonical"
  NNUE_EVALUATOR_MATCH="canonical_fallback"
  echo "[final-benchmark] WARNING: no generation-matched parent network found; using the canonical Stage 0 NNUE."
fi
if [[ "$NNUE_FILE" == "$ROOT/"* ]]; then NNUE_FILE="${NNUE_FILE#"$ROOT/"}"; fi
[[ -n "$NNUE_FILE" && -s "$ROOT/$NNUE_FILE" ]] || {
  echo "No Stage 0 NNUE network was found. Set STAGE0_FINAL_BENCH_EVAL_NET to a repository-relative trained .nnue file." >&2
  exit 2
}
[[ "$NNUE_FILE" != /* && "$NNUE_FILE" != *[[:space:]]* ]] || {
  echo "STAGE0_FINAL_BENCH_EVAL_NET must be repository-relative and contain no whitespace." >&2; exit 2;
}

echo "[final-benchmark] train_book=$BOOK"
echo "[final-benchmark] nnue_evaluator=$NNUE_FILE"
echo "[final-benchmark] nnue_evaluator_generation=$NNUE_EVALUATOR_GENERATION"
echo "[final-benchmark] nnue_evaluator_match=$NNUE_EVALUATOR_MATCH"
bash scripts/verify_stage0_nnue_file.sh "$NNUE_FILE" "$OUT_DIR/nnue_preflight.log"
NNUE_SHA="$(sha256sum "$ROOT/$NNUE_FILE" | awk '{print $1}')"

# Locate the prior six-trial MultiPV run for data-quality analysis. If the
# result directory was removed after archiving, regenerate only this source set.
if [[ -z "$SOURCE_MULTIPV_DIR" ]]; then
  while IFS= read -r candidate; do
    valid=true
    for pair in 1 2 3; do
      for count_variant in 2 4; do
        [[ -s "$candidate/multipv_pair${pair}_n${count_variant}/positions.bin" ]] || valid=false
      done
    done
    if [[ "$valid" == true ]]; then
      SOURCE_MULTIPV_DIR="$(realpath --relative-to="$ROOT" "$candidate")"
      break
    fi
  done < <(
    find "$ROOT/training_data/stage0/benchmarks" -mindepth 1 -maxdepth 1 -type d \
      -printf '%T@ %p\n' 2>/dev/null | sort -nr | cut -d' ' -f2-
  )
fi

GENERATOR_OUTPUT="$OUT_DIR/generator"
mkdir -p "$GENERATOR_OUTPUT"

if [[ -z "$SOURCE_MULTIPV_DIR" ]]; then
  echo "[final-benchmark] Previous MultiPV 4-vs-2 binaries not found; generating the six source trials now."
  BENCH_OUTPUT_BASE="$GENERATOR_OUTPUT" \
  BENCH_RUN_ID="multipv-source" \
  BENCH_BOOK="$BOOK" \
  BENCH_COUNT="$COUNT" \
  BENCH_DEPTH="$DEPTH_HIGH" DEPTH="$DEPTH_HIGH" \
  BENCH_MULTIPV_DEPTH="$DEPTH_HIGH" \
  BENCH_MULTIPV_REPEATS="$REPEATS" \
  BENCH_SELECTED_THREADS="$THREADS" BENCH_HASH_MB="$HASH_MB" \
  SEARCH_USE_NNUE=false \
  BENCH_SEED="stage0final-$RUN_ID-multipv-source" \
  bash scripts/benchmark_stage0_generator.sh multipv
  SOURCE_MULTIPV_DIR="$GENERATOR_OUTPUT/multipv-source"
fi

if [[ "$SOURCE_MULTIPV_DIR" != /* ]]; then
  SOURCE_MULTIPV_DIR="$ROOT/$SOURCE_MULTIPV_DIR"
fi
for pair in 1 2 3; do
  for count_variant in 2 4; do
    [[ -s "$SOURCE_MULTIPV_DIR/multipv_pair${pair}_n${count_variant}/positions.bin" ]] || {
      echo "Missing MultiPV source data: $SOURCE_MULTIPV_DIR/multipv_pair${pair}_n${count_variant}/positions.bin" >&2
      exit 1
    }
  done
done

echo "[1/5] Analyze existing MultiPV 4-vs-2 position/target distributions."
python3 scripts/analyze_stage0_training_bin.py \
  --run-dir "$SOURCE_MULTIPV_DIR" \
  --output-dir "$OUT_DIR/data_quality" \
  --sample-count "$FIXED_POSITIONS"

echo "[2/5] Compare depth-6/depth-8 teacher scores on identical fixed FEN positions."
python3 scripts/benchmark_stage0_fixed_depth.py \
  --root "$ROOT" \
  --engine "$TOOLS_BIN" \
  --variant-config variants/augmentchess_stage0_nnue.ini \
  --variant augmentchess-stage0 \
  --positions "$OUT_DIR/data_quality/fixed_positions.fen" \
  --nnue-file "$NNUE_FILE" \
  --output-dir "$OUT_DIR/fixed_depth" \
  --limit "$FIXED_POSITIONS" \
  --threads 1 \
  --hash-mb "$HASH_MB"

echo "[3/5] NNUE evaluator resource benchmark: 20/1GB baseline, 40/1GB, 20/16MB."
BENCH_OUTPUT_BASE="$GENERATOR_OUTPUT" \
BENCH_RUN_ID="nnue-resources" \
BENCH_BOOK="$BOOK" \
BENCH_COUNT="$COUNT" \
BENCH_DEPTH="$DEPTH_HIGH" DEPTH="$DEPTH_HIGH" \
BENCH_MULTIPV_DEPTH="$DEPTH_HIGH" \
BENCH_THREADS="20,40" BENCH_HASH_MB="$HASH_MB" BENCH_COMPARE_HASH_MB=16 \
BENCH_SELECTED_THREADS=20 \
SEARCH_USE_NNUE=true SEARCH_EVAL_FILE="$NNUE_FILE" \
BENCH_SEED="stage0final-$RUN_ID-nnue-resources" \
bash scripts/benchmark_stage0_generator.sh resources

echo "[4/5] Teacher depth 8-vs-6 generation benchmark with the Gen0 Classical evaluator."
BENCH_OUTPUT_BASE="$GENERATOR_OUTPUT" \
BENCH_RUN_ID="depth-classical" \
BENCH_BOOK="$BOOK" \
BENCH_COUNT="$COUNT" \
BENCH_DEPTH="$DEPTH_HIGH" DEPTH="$DEPTH_HIGH" \
BENCH_MULTIPV_DEPTH="$DEPTH_HIGH" \
BENCH_DEPTH_LOW="$DEPTH_LOW" BENCH_DEPTH_HIGH="$DEPTH_HIGH" BENCH_DEPTH_REPEATS="$REPEATS" \
BENCH_SELECTED_THREADS="$THREADS" BENCH_HASH_MB="$HASH_MB" \
SEARCH_USE_NNUE=false \
BENCH_SEED="stage0final-$RUN_ID-depth-classical" \
bash scripts/benchmark_stage0_generator.sh depth

echo "[5/5] Teacher depth 8-vs-6 generation benchmark with the Gen0 NNUE evaluator (Gen1-like)."
BENCH_OUTPUT_BASE="$GENERATOR_OUTPUT" \
BENCH_RUN_ID="depth-nnue" \
BENCH_BOOK="$BOOK" \
BENCH_COUNT="$COUNT" \
BENCH_DEPTH="$DEPTH_HIGH" DEPTH="$DEPTH_HIGH" \
BENCH_MULTIPV_DEPTH="$DEPTH_HIGH" \
BENCH_DEPTH_LOW="$DEPTH_LOW" BENCH_DEPTH_HIGH="$DEPTH_HIGH" BENCH_DEPTH_REPEATS="$REPEATS" \
BENCH_SELECTED_THREADS="$THREADS" BENCH_HASH_MB="$HASH_MB" \
SEARCH_USE_NNUE=true SEARCH_EVAL_FILE="$NNUE_FILE" \
BENCH_SEED="stage0final-$RUN_ID-depth-nnue" \
bash scripts/benchmark_stage0_generator.sh depth

cat > "$ROOT/$OUT_DIR/run_manifest.txt" <<EOF_MANIFEST
run_id=$RUN_ID
train_book=$BOOK
nnue_evaluator=$NNUE_FILE
nnue_evaluator_generation=$NNUE_EVALUATOR_GENERATION
nnue_evaluator_match=$NNUE_EVALUATOR_MATCH
nnue_evaluator_sha256=$NNUE_SHA
multipv_quality_source=$SOURCE_MULTIPV_DIR
positions_per_generator_trial=$COUNT
depth_high=$DEPTH_HIGH
depth_low=$DEPTH_LOW
paired_repetitions=$REPEATS
fixed_position_sample_count=$FIXED_POSITIONS
threads_baseline=$THREADS
hash_baseline_mb=$HASH_MB
resource_nnue_trials=3
depth_classical_trials=$((2 * REPEATS))
depth_nnue_trials=$((2 * REPEATS))
nnue_training_runs=0
gen0_to_gen5_training_runs=0
EOF_MANIFEST

echo
echo "[final-benchmark] all phases completed."
echo "[final-benchmark] results directory: $OUT_DIR"
echo "[final-benchmark] important files:"
echo "  $OUT_DIR/data_quality/data_quality.json"
echo "  $OUT_DIR/fixed_depth/fixed_depth_summary.json"
echo "  $OUT_DIR/fixed_depth/fixed_depth_scores.tsv"
echo "  $OUT_DIR/generator/nnue-resources/results.tsv"
echo "  $OUT_DIR/generator/depth-classical/results.tsv"
echo "  $OUT_DIR/generator/depth-nnue/results.tsv"
