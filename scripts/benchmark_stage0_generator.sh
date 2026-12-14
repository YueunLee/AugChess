#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

MODE="${1:-resources}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
TRAIN_BOOK="${BENCH_BOOK:-${TRAIN_BOOK:-}}"
DEPTH="${BENCH_DEPTH:-8}"
COUNT="${BENCH_COUNT:-50000}"
THREAD_LIST="${BENCH_THREADS:-8,20,40}"
HASH_LIST="${BENCH_HASH_MB_LIST:-16,1024,2048}"
MULTIPV_DEPTH_LIST="${BENCH_RANDOM_MULTIPV_DEPTHS:-8,6,4,3}"
MULTIPV_COUNT_LIST="${BENCH_RANDOM_MULTIPV_COUNTS:-4,2}"
RESOURCE_MULTIPV_DEPTH="${BENCH_RESOURCE_MULTIPV_DEPTH:-$DEPTH}"
SELECTED_THREADS="${BENCH_THREADS_SELECTED:-20}"
SELECTED_HASH_MB="${BENCH_HASH_MB_SELECTED:-1024}"
RANDOM_MOVE_COUNT="${RANDOM_MOVE_COUNT:-8}"
RANDOM_MULTIPV_DIFF="${RANDOM_MULTIPV_DIFF:-100}"
SEARCH_USE_NNUE="${SEARCH_USE_NNUE:-false}"
SEARCH_EVAL_FILE="${SEARCH_EVAL_FILE:-training_data/stage0/augmentchess-stage0.nnue}"
NUMA_MODE="${BENCH_NUMA_MODE:-default}"
RUN_ID="${BENCH_RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID}"
RUN_DIR="training_data/stage0/benchmarks/$RUN_ID"
SEED="${BENCH_SEED:-stage0-generator-benchmark-v1}"
WRITE_MAX_PLY="${WRITE_MAX_PLY:-400}"
EVAL_LIMIT="${EVAL_LIMIT:-10000}"

for value in "$DEPTH" "$COUNT" "$RANDOM_MOVE_COUNT" "$RANDOM_MULTIPV_DIFF" "$SELECTED_THREADS" "$SELECTED_HASH_MB" "$RESOURCE_MULTIPV_DEPTH"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done
[[ "$COUNT" -ge 10000 ]] || { echo "Use BENCH_COUNT >= 10000 for a meaningful smoke benchmark." >&2; exit 2; }
[[ "$RESOURCE_MULTIPV_DEPTH" -le "$DEPTH" ]] || { echo "BENCH_RESOURCE_MULTIPV_DEPTH must be <= BENCH_DEPTH." >&2; exit 2; }
[[ -x "$TOOLS_BIN" ]] || { echo "Missing generator binary: $TOOLS_BIN" >&2; exit 1; }
[[ -n "$TRAIN_BOOK" && -f "$ROOT/$TRAIN_BOOK" ]] || { echo "Set BENCH_BOOK or TRAIN_BOOK to an existing EPD book." >&2; exit 2; }
[[ "$TRAIN_BOOK" != /* && "$TRAIN_BOOK" != *[[:space:]]* ]] || { echo "BENCH_BOOK must be repository-relative and contain no whitespace." >&2; exit 2; }
[[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid BENCH_RUN_ID." >&2; exit 2; }
case "$MODE" in resources|multipv|all) ;; *) echo "Usage: $0 [resources|multipv|all]" >&2; exit 2 ;; esac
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

printf 'label\tnuma_mode\tthreads\thash_mb\tteacher_depth\trandom_multipv_depth\trandom_multipv_count\tpositions\telapsed_seconds\tmax_rss_kb\tcpu_percent\tpositions_per_second\tsha256\n' > "$RUN_DIR/results.tsv"

run_trial() {
  local label="$1" threads="$2" hash_mb="$3" multipv_depth="$4" multipv_count="$5"
  local trial_dir="$RUN_DIR/$label"
  local output="$trial_dir/positions"
  local log="$trial_dir/generator.log"
  local elapsed_file="$trial_dir/elapsed_seconds.txt"
  mkdir -p "$trial_dir"
  local -a engine_command
  if [[ "$NUMA_MODE" == interleave ]]; then engine_command=(numactl --interleave=all "$TOOLS_BIN"); else engine_command=("$TOOLS_BIN"); fi
  [[ "$multipv_depth" -le "$DEPTH" ]] || { echo "Invalid MultiPV depth $multipv_depth > $DEPTH" >&2; exit 2; }

  echo "[benchmark] $label threads=$threads hash_mb=$hash_mb teacher_depth=$DEPTH random_multipv_depth=$multipv_depth multipv_count=$multipv_count count=$COUNT"
  {
    echo "load variants/augmentchess_stage0_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-stage0"
    echo "setoption name Threads value $threads"
    echo "setoption name Hash value $hash_mb"
    if [[ "$SEARCH_USE_NNUE" == true ]]; then echo "setoption name EvalFile value $SEARCH_EVAL_FILE"; fi
    echo "setoption name Use NNUE value $SEARCH_USE_NNUE"
    echo "setoption name PruneAtShallowDepth value false"
    echo "isready"
    echo "generate_training_data set_recommended_uci_options depth $DEPTH count $COUNT book $TRAIN_BOOK random_move_min_ply 1 random_move_max_ply 32 random_move_count $RANDOM_MOVE_COUNT random_multi_pv $multipv_count random_multi_pv_diff $RANDOM_MULTIPV_DIFF random_multi_pv_depth $multipv_depth write_min_ply 5 write_max_ply $WRITE_MAX_PLY eval_limit $EVAL_LIMIT keep_draws 1 adjudicate_draws_by_score 0 adjudicate_draws_by_insufficient_material 0 filter_captures 0 seed $SEED output_file_name $output"
    echo "quit"
  } | /usr/bin/time -f '%e %M %P' -o "$elapsed_file" "${engine_command[@]}" 2>&1 | tee "$log"

  [[ -s "$output.bin" ]] || { echo "Generator did not create $output.bin" >&2; exit 1; }
  local actual_bytes expected_bytes elapsed max_rss_kb cpu_percent rate digest
  actual_bytes="$(stat -c %s "$output.bin")"
  expected_bytes="$((COUNT * 72))"
  [[ "$actual_bytes" -eq "$expected_bytes" ]] || {
    echo "Wrong output size for $label: $actual_bytes != $expected_bytes" >&2; exit 1;
  }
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
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$label" "$NUMA_MODE" "$threads" "$hash_mb" "$DEPTH" "$multipv_depth" "$multipv_count" \
    "$COUNT" "$elapsed" "$max_rss_kb" "$cpu_percent" "$rate" "$digest" >> "$RUN_DIR/results.tsv"
  echo "[benchmark] completed $label elapsed=${elapsed}s positions_per_second=$rate"
}

run_resources() {
  local threads hash
  for threads in $(printf '%s' "$THREAD_LIST" | tr ',' ' '); do
    for hash in $(printf '%s' "$HASH_LIST" | tr ',' ' '); do
      [[ "$threads" =~ ^[1-9][0-9]*$ && "$hash" =~ ^[1-9][0-9]*$ ]] || {
        echo "BENCH_THREADS and BENCH_HASH_MB_LIST must be comma-separated positive integers." >&2; exit 2;
      }
      run_trial "resources_t${threads}_h${hash}" "$threads" "$hash" "$RESOURCE_MULTIPV_DEPTH" 4
    done
  done
}

run_multipv() {
  local d n
  for d in $(printf '%s' "$MULTIPV_DEPTH_LIST" | tr ',' ' '); do
    for n in $(printf '%s' "$MULTIPV_COUNT_LIST" | tr ',' ' '); do
      [[ "$d" =~ ^[1-9][0-9]*$ && "$n" =~ ^[1-9][0-9]*$ ]] || {
        echo "BENCH_RANDOM_MULTIPV_DEPTHS and BENCH_RANDOM_MULTIPV_COUNTS must be comma-separated positive integers." >&2; exit 2;
      }
      [[ "$d" -le "$DEPTH" ]] || { echo "Random MultiPV depth $d exceeds teacher depth $DEPTH." >&2; exit 2; }
      run_trial "multipv_t${SELECTED_THREADS}_h${SELECTED_HASH_MB}_d${d}_n${n}" "$SELECTED_THREADS" "$SELECTED_HASH_MB" "$d" "$n"
    done
  done
}

case "$MODE" in
  resources) run_resources ;;
  multipv) run_multipv ;;
  all) run_resources; run_multipv ;;
esac

echo "[benchmark] results: $RUN_DIR/results.tsv"
echo "[benchmark] per-trial logs: $RUN_DIR"
