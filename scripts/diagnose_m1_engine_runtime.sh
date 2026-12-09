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
  local arena_max="$2"
  local commands="$3"
  local log="$OUT_DIR/$label.log"
  local status

  echo
  echo "========== CASE $label (MALLOC_ARENA_MAX=$arena_max) =========="
  set +e
  (
    cd "$ROOT"
    printf '%b\n' "$commands" | env MALLOC_ARENA_MAX="$arena_max" "$TOOLS_BIN"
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
quit'

NNUE_LOAD='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name EvalFile value NETWORK_PATH
setoption name Use NNUE value true
isready
quit'

NNUE_SEARCH='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name EvalFile value NETWORK_PATH
setoption name Use NNUE value true
isready
position fen rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1
go depth 1
quit'

NNUE_LOAD="${NNUE_LOAD//NETWORK_PATH/$NETWORK_REL}"
NNUE_SEARCH="${NNUE_SEARCH//NETWORK_PATH/$NETWORK_REL}"

run_case bare_quit_default 0 'quit'
run_case classical_variant_default 0 "$CLASSICAL"
run_case nnue_load_only_default 0 "$NNUE_LOAD"
run_case nnue_search_default 0 "$NNUE_SEARCH"

run_case bare_quit_single_arena 1 'quit'
run_case classical_variant_single_arena 1 "$CLASSICAL"
run_case nnue_load_only_single_arena 1 "$NNUE_LOAD"
run_case nnue_search_single_arena 1 "$NNUE_SEARCH"

echo
echo "[diagnostic] Complete. Compare default vs single-arena logs in: $OUT_DIR"
echo "[diagnostic] Exit status 134 usually indicates SIGABRT; inspect the matching log for the allocator assertion."
