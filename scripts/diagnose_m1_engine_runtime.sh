#!/usr/bin/env bash
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NETWORK_REL="${1:-training_data/m1/augmentchess-m1.nnue}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
OUT_DIR="${2:-$ROOT/build/m1_engine_diagnostic}"

mkdir -p "$OUT_DIR"
if [[ ! -x "$TOOLS_BIN" ]]; then
  echo "[diagnostic] Engine binary missing or not executable: $TOOLS_BIN" >&2
  exit 1
fi

echo "========== ENGINE / RUNTIME =========="
echo "binary=$TOOLS_BIN"
file "$TOOLS_BIN" 2>&1 || true
getconf GNU_LIBC_VERSION 2>&1 || true
ldd "$TOOLS_BIN" 2>&1 | tee "$OUT_DIR/ldd.txt" || true
echo "MALLOC_ARENA_MAX=${MALLOC_ARENA_MAX-<unset>}"
echo "LD_PRELOAD=${LD_PRELOAD-<unset>}"
echo "network=$NETWORK_REL"
if [[ -f "$ROOT/$NETWORK_REL" ]]; then
  sha256sum "$ROOT/$NETWORK_REL"
else
  echo "network_missing=true"
fi

run_case() {
  local label="$1"
  local arena_mode="$2"
  local commands="$3"
  local log="$OUT_DIR/$label.log"
  local status

  echo
  echo "========== CASE $label (allocator=$arena_mode) =========="
  set +e
  (
    cd "$ROOT"
    {
      if [[ -n "$commands" ]]; then
        printf '%b\n' "$commands"
      fi
      if [[ "$commands" == *"go depth 1"* ]]; then
        sleep "${M1_DIAG_WAIT_SECONDS:-2}"
      fi
      echo "quit"
    } | {
      if [[ "$arena_mode" == "single" ]]; then
        env MALLOC_ARENA_MAX=1 "$TOOLS_BIN"
      else
        "$TOOLS_BIN"
      fi
    }
  ) >"$log" 2>&1
  status=$?
  set -e
  echo "exit_status=$status"
  grep -E 'NNUE evaluation using|readyok|bestmove|ERROR:|arena\.c:|Assertion|Aborted|Segmentation fault' "$log" | tail -n 20 || true
  echo "log=$log"
}

CLASSICAL='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name Use NNUE value false
isready
'

CLASSICAL_SEARCH='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name Use NNUE value false
isready
position fen rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1
go depth 1
'

NNUE_LOAD='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name EvalFile value NETWORK_PATH
setoption name Use NNUE value true
isready
'

NNUE_SEARCH='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name EvalFile value NETWORK_PATH
setoption name Use NNUE value true
isready
position fen rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1
go depth 1
'

NNUE_LOAD="${NNUE_LOAD//NETWORK_PATH/$NETWORK_REL}"
NNUE_SEARCH="${NNUE_SEARCH//NETWORK_PATH/$NETWORK_REL}"

run_case bare_quit_default inherit ''
run_case classical_variant_default inherit "$CLASSICAL"
run_case classical_search_default inherit "$CLASSICAL_SEARCH"
run_case nnue_load_only_default inherit "$NNUE_LOAD"
run_case nnue_search_default inherit "$NNUE_SEARCH"

run_case bare_quit_single_arena single ''
run_case classical_variant_single_arena single "$CLASSICAL"
run_case classical_search_single_arena single "$CLASSICAL_SEARCH"
run_case nnue_load_only_single_arena single "$NNUE_LOAD"
run_case nnue_search_single_arena single "$NNUE_SEARCH"

echo
echo "[diagnostic] Complete. Compare default vs single-arena logs in: $OUT_DIR"
echo "[diagnostic] Exit status 134 usually indicates SIGABRT; inspect the matching log for the allocator assertion."
