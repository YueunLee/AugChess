#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

MODE="${1:-smoke}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
TRAIN_BOOK="${BENCH_BOOK:-${TRAIN_BOOK:-}}"
DEPTH="${BENCH_DEPTH:-8}"
COUNT="${BENCH_COUNT:-10000}"
THREAD_LIST="${BENCH_THREADS:-8,20,40}"
BASE_HASH_MB="${BENCH_HASH_MB:-1024}"
COMPARE_HASH_MB="${BENCH_COMPARE_HASH_MB:-16}"
RESOURCE_MULTIPV_DEPTH="${BENCH_RESOURCE_MULTIPV_DEPTH:-$DEPTH}"
SELECTED_THREADS="${BENCH_SELECTED_THREADS:-20}"
MULTIPV_DEPTH="${BENCH_MULTIPV_DEPTH:-$DEPTH}"
MULTIPV_REPEATS="${BENCH_MULTIPV_REPEATS:-3}"
DEPTH_LOW="${BENCH_DEPTH_LOW:-6}"
DEPTH_HIGH="${BENCH_DEPTH_HIGH:-$DEPTH}"
DEPTH_REPEATS="${BENCH_DEPTH_REPEATS:-3}"
RANDOM_MOVE_COUNT="${RANDOM_MOVE_COUNT:-8}"
RANDOM_MULTIPV_DIFF="${RANDOM_MULTIPV_DIFF:-100}"
SEARCH_USE_NNUE="${SEARCH_USE_NNUE:-false}"
SEARCH_EVAL_FILE="${SEARCH_EVAL_FILE:-training_data/stage0/augmentchess-stage0.nnue}"
NUMA_MODE="${BENCH_NUMA_MODE:-default}"
RUN_ID="${BENCH_RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID}"
OUTPUT_BASE="${BENCH_OUTPUT_BASE:-training_data/stage0/benchmarks}"
RUN_DIR="$OUTPUT_BASE/$RUN_ID"
SEED="${BENCH_SEED:-stage0-generator-benchmark-v1}"
WRITE_MAX_PLY="${WRITE_MAX_PLY:-400}"
EVAL_LIMIT="${EVAL_LIMIT:-10000}"

for value in "$DEPTH" "$COUNT" "$RANDOM_MOVE_COUNT" "$RANDOM_MULTIPV_DIFF" "$SELECTED_THREADS" "$BASE_HASH_MB" "$COMPARE_HASH_MB" "$RESOURCE_MULTIPV_DEPTH" "$MULTIPV_DEPTH" "$MULTIPV_REPEATS" "$DEPTH_LOW" "$DEPTH_HIGH" "$DEPTH_REPEATS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done
[[ "$COUNT" -ge 10000 ]] || { echo "Use BENCH_COUNT >= 10000 for a meaningful smoke benchmark." >&2; exit 2; }
[[ "$RESOURCE_MULTIPV_DEPTH" -le "$DEPTH" ]] || { echo "BENCH_RESOURCE_MULTIPV_DEPTH must be <= BENCH_DEPTH." >&2; exit 2; }
[[ "$MULTIPV_DEPTH" -eq "$DEPTH" ]] || {
  echo "BENCH_MULTIPV_DEPTH must equal BENCH_DEPTH so the root MultiPV search is reused; separate searches would invalidate this comparison." >&2
  exit 2
}
[[ -x "$TOOLS_BIN" ]] || { echo "Missing generator binary: $TOOLS_BIN" >&2; exit 1; }
[[ -n "$TRAIN_BOOK" && -f "$ROOT/$TRAIN_BOOK" ]] || { echo "Set BENCH_BOOK or TRAIN_BOOK to an existing EPD book." >&2; exit 2; }
[[ "$TRAIN_BOOK" != /* && "$TRAIN_BOOK" != *[[:space:]]* ]] || { echo "BENCH_BOOK must be repository-relative and contain no whitespace." >&2; exit 2; }
[[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid BENCH_RUN_ID." >&2; exit 2; }
case "$MODE" in smoke|resources|multipv|depth) ;; *) echo "Usage: $0 [smoke|resources|multipv|depth]" >&2; exit 2 ;; esac
if [[ "$MODE" == depth ]]; then
  [[ "$DEPTH_LOW" -lt "$DEPTH_HIGH" && "$DEPTH_HIGH" -eq "$DEPTH" ]] || {
    echo "Depth benchmark requires BENCH_DEPTH_HIGH=BENCH_DEPTH and BENCH_DEPTH_LOW<DEPTH_HIGH." >&2
    exit 2
  }
fi
case "$SEARCH_USE_NNUE" in true|false) ;; *) echo "SEARCH_USE_NNUE must be true or false." >&2; exit 2 ;; esac
case "$NUMA_MODE" in default) ;; interleave) command -v numactl >/dev/null 2>&1 || { echo "BENCH_NUMA_MODE=interleave requires numactl." >&2; exit 2; } ;; *) echo "BENCH_NUMA_MODE must be default or interleave." >&2; exit 2 ;; esac
if [[ "$SEARCH_USE_NNUE" == true ]]; then
  [[ -s "$ROOT/$SEARCH_EVAL_FILE" ]] || { echo "Missing NNUE file: $SEARCH_EVAL_FILE" >&2; exit 1; }
  mkdir -p "$RUN_DIR"
  bash scripts/verify_stage0_nnue_file.sh "$SEARCH_EVAL_FILE" "$RUN_DIR/nnue_preflight.log"
fi

mkdir -p "$RUN_DIR"
{
  echo "run_id=$RUN_ID"
  echo "mode=$MODE"
  echo "book=$TRAIN_BOOK"
  echo "depth=$DEPTH"
  echo "count=$COUNT"
  echo "multipv_depth=$MULTIPV_DEPTH"
  echo "multipv_repeats=$MULTIPV_REPEATS"
  echo "depth_low=$DEPTH_LOW"
  echo "depth_high=$DEPTH_HIGH"
  echo "depth_repeats=$DEPTH_REPEATS"
  echo "seed=$SEED"
  echo "search_use_nnue=$SEARCH_USE_NNUE"
  echo "numa_mode=$NUMA_MODE"
  echo "timestamp_utc=$(date -u +%FT%TZ)"
  echo
  echo "=== CPU ==="
  nproc 2>&1 || true
  lscpu -e=CPU,CORE,SOCKET,NODE,ONLINE 2>&1 || true
  numactl --hardware 2>&1 || true
  echo
  echo "=== process CPU affinity ==="
  grep -E '^(Cpus_allowed|Mems_allowed)' /proc/self/status 2>&1 || true
  echo
  echo "=== cgroup v1 CPU ==="
  for f in /sys/fs/cgroup/cpu,cpuacct/cpu.cfs_quota_us /sys/fs/cgroup/cpu,cpuacct/cpu.cfs_period_us /sys/fs/cgroup/cpu,cpuacct/cpu.stat /sys/fs/cgroup/cpuset/cpuset.cpus; do
    echo "--- $f"
    cat "$f" 2>&1 || true
  done
  echo
  echo "=== cgroup v1 memory ==="
  for f in /sys/fs/cgroup/memory/memory.limit_in_bytes /sys/fs/cgroup/memory/memory.usage_in_bytes; do
    echo "--- $f"
    cat "$f" 2>&1 || true
  done
  echo
  echo "=== cgroup v2 CPU and memory ==="
  for f in /sys/fs/cgroup/cpu.max /sys/fs/cgroup/cpu.stat /sys/fs/cgroup/cpuset.cpus.effective /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.current; do
    echo "--- $f"
    cat "$f" 2>&1 || true
  done
  echo
  echo "=== memory ==="
  free -h 2>&1 || true
} > "$RUN_DIR/resource_info.txt"

printf 'label\\tnuma_mode\\tthreads\\thash_mb\\tteacher_depth\\trandom_multipv_depth\\trandom_multipv_count\\tpositions\\telapsed_seconds\\tmax_rss_kb\\tcpu_percent\\tpositions_per_second\\tseed\\tsha256\\n' > "$RUN_DIR/results.tsv"

run_trial() {
  local label="$1" threads="$2" hash_mb="$3" multipv_depth="$4" multipv_count="$5"
  local trial_seed="${6:-$SEED}" trial_depth="${7:-$DEPTH}"
  local trial_dir="$RUN_DIR/$label"
  local output="$trial_dir/positions"
  local log="$trial_dir/generator.log"
  local elapsed_file="$trial_dir/elapsed_seconds.txt"
  mkdir -p "$trial_dir"
  local -a engine_command
  if [[ "$NUMA_MODE" == interleave ]]; then engine_command=(numactl --interleave=all "$TOOLS_BIN"); else engine_command=("$TOOLS_BIN"); fi
  [[ "$multipv_depth" -eq "$trial_depth" ]] || {
    echo "Teacher depth and Random MultiPV depth must match in this benchmark (got $trial_depth vs $multipv_depth)." >&2
    exit 2
  }

  echo "[benchmark] $label threads=$threads hash_mb=$hash_mb teacher_depth=$trial_depth random_multipv_depth=$multipv_depth multipv_count=$multipv_count count=$COUNT seed=$trial_seed"
  {
    echo "load variants/augmentchess_stage0_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-stage0"
    echo "setoption name Threads value $threads"
    echo "setoption name Hash value $hash_mb"
    if [[ "$SEARCH_USE_NNUE" == true ]]; then echo "setoption name EvalFile value $SEARCH_EVAL_FILE"; fi
    echo "setoption name Use NNUE value $SEARCH_USE_NNUE"
    echo "setoption name PruneAtShallowDepth value false"
    echo "isready"
    echo "generate_training_data set_recommended_uci_options depth $trial_depth count $COUNT book $TRAIN_BOOK random_move_min_ply 1 random_move_max_ply 32 random_move_count $RANDOM_MOVE_COUNT random_multi_pv $multipv_count random_multi_pv_diff $RANDOM_MULTIPV_DIFF random_multi_pv_depth $multipv_depth write_min_ply 5 write_max_ply $WRITE_MAX_PLY eval_limit $EVAL_LIMIT keep_draws 1 adjudicate_draws_by_score 0 adjudicate_draws_by_insufficient_material 0 filter_captures 0 seed $trial_seed output_file_name $output"
    echo "quit"
  } | /usr/bin/time -f '%e %M %P' -o "$elapsed_file" "${engine_command[@]}" 2>&1 | tee "$log"

  [[ -s "$output.bin" ]] || { echo "Generator did not create $output.bin" >&2; exit 1; }
  local actual_bytes expected_bytes elapsed max_rss_kb cpu_percent rate digest
  actual_bytes="$(stat -c %s "$output.bin")"
  expected_bytes="$((COUNT * 72))"
  [[ "$actual_bytes" -eq "$expected_bytes" ]] || {
    echo "Wrong output size for $label: $actual_bytes != $expected_bytes" >&2; exit 1;
  }
  if [[ "$SEARCH_USE_NNUE" == true ]]; then
    grep -q 'NNUE evaluation using' "$log" || {
      echo "NNUE was requested but activation was not confirmed in generator log for $label." >&2
      exit 1
    }
  fi
  grep -q '^\[stage0-profile\]' "$log" || { echo "Missing [stage0-profile] output for $label." >&2; exit 1; }
  grep -q 'multipv_reused_calls=' "$log" || { echo "Missing MultiPV reuse counter for $label." >&2; exit 1; }
  read -r elapsed max_rss_kb cpu_percent < "$elapsed_file"
  rate="$(python3 - "$COUNT" "$elapsed" <<'PYRATE'
import sys
count=float(sys.argv[1]); elapsed=float(sys.argv[2])
print(f"{count/elapsed:.2f}" if elapsed > 0 else "0")
PYRATE
)"
  digest="$(sha256sum "$output.bin" | awk '{print $1}')"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$label" "$NUMA_MODE" "$threads" "$hash_mb" "$trial_depth" "$multipv_depth" "$multipv_count" \
    "$COUNT" "$elapsed" "$max_rss_kb" "$cpu_percent" "$rate" "$trial_seed" "$digest" >> "$RUN_DIR/results.tsv"
  echo "[benchmark] completed $label elapsed=${elapsed}s positions_per_second=$rate"
}

run_smoke() {
  run_trial "smoke_t${SELECTED_THREADS}_h${BASE_HASH_MB}" "$SELECTED_THREADS" "$BASE_HASH_MB" "$RESOURCE_MULTIPV_DEPTH" 4
}

run_multipv() {
  local rep multipv_count trial_seed
  local -a candidate_order
  for ((rep=1; rep<=MULTIPV_REPEATS; rep++)); do
    # Alternate pair order to reduce systematic warm-up or thermal-order bias.
    if (( rep % 2 == 1 )); then
      candidate_order=(4 2)
    else
      candidate_order=(2 4)
    fi
    trial_seed="${SEED}-pair${rep}"
    for multipv_count in "${candidate_order[@]}"; do
      run_trial "multipv_pair${rep}_n${multipv_count}" "$SELECTED_THREADS" "$BASE_HASH_MB" "$MULTIPV_DEPTH" "$multipv_count" "$trial_seed"
    done
  done
}

run_depth() {
  local rep trial_depth trial_seed
  local -a depth_order
  for ((rep=1; rep<=DEPTH_REPEATS; rep++)); do
    if (( rep % 2 == 1 )); then
      depth_order=("$DEPTH_HIGH" "$DEPTH_LOW")
    else
      depth_order=("$DEPTH_LOW" "$DEPTH_HIGH")
    fi
    trial_seed="${SEED}-depthpair${rep}"
    for trial_depth in "${depth_order[@]}"; do
      run_trial "depth_pair${rep}_d${trial_depth}" "$SELECTED_THREADS" "$BASE_HASH_MB" "$trial_depth" 4 "$trial_seed" "$trial_depth"
    done
  done
}

run_resources() {
  local threads
  for threads in $(printf '%s' "$THREAD_LIST" | tr ',' ' '); do
    [[ "$threads" =~ ^[1-9][0-9]*$ ]] || {
      echo "BENCH_THREADS must be comma-separated positive integers." >&2; exit 2;
    }
    run_trial "resources_t${threads}_h${BASE_HASH_MB}" "$threads" "$BASE_HASH_MB" "$RESOURCE_MULTIPV_DEPTH" 4
  done
  if [[ "$COMPARE_HASH_MB" != "$BASE_HASH_MB" ]]; then
    run_trial "hash_compare_t${SELECTED_THREADS}_h${COMPARE_HASH_MB}" "$SELECTED_THREADS" "$COMPARE_HASH_MB" "$RESOURCE_MULTIPV_DEPTH" 4
  fi
}

case "$MODE" in
  smoke) run_smoke ;;
  resources) run_resources ;;
  multipv) run_multipv ;;
  depth) run_depth ;;
esac

echo "[benchmark] results: $RUN_DIR/results.tsv"
echo "[benchmark] per-trial logs: $RUN_DIR"
