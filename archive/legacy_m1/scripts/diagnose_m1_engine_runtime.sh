#!/usr/bin/env bash
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NETWORK_REL="${1:-training_data/m1/augmentchess-m1.nnue}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
RUNTIME_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
OUT_DIR="${2:-$ROOT/build/m1_engine_diagnostic}"
WAIT_SECONDS="${M1_DIAG_WAIT_SECONDS:-2}"

mkdir -p "$OUT_DIR"

if [[ "$NETWORK_REL" == /* || "$NETWORK_REL" == *[[:space:]]* ]]; then
  echo "[diagnostic] Network path must be repository-relative and contain no whitespace." >&2
  exit 2
fi
if [[ ! -s "$ROOT/$NETWORK_REL" ]]; then
  echo "[diagnostic] Network file missing or empty: $ROOT/$NETWORK_REL" >&2
  exit 2
fi

echo "========== HOST / NETWORK =========="
getconf GNU_LIBC_VERSION 2>&1 || true
echo "MALLOC_ARENA_MAX=${MALLOC_ARENA_MAX-<unset>}"
echo "LD_PRELOAD=${LD_PRELOAD-<unset>}"
sha256sum "$ROOT/$NETWORK_REL"

run_binary_matrix() {
  local role="$1"
  local binary="$2"

  if [[ ! -x "$binary" ]]; then
    echo "[diagnostic] SKIP $role: binary missing or not executable: $binary" >&2
    return 0
  fi

  echo
  echo "========== BINARY $role =========="
  echo "binary=$binary"
  file "$binary" 2>&1 || true
  ldd "$binary" 2>&1 | tee "$OUT_DIR/${role}_ldd.txt" || true
  if [[ "$role" == "generator" ]]; then
    echo "build_role=variant-nnue-tools data-generation engine (largeboards=yes; required for M1 NNUE feature capacity)"
  else
    echo "build_role=AugChess inference/runtime engine (setup largeboards=yes)"
    if [[ -e "$ROOT/engine/.git" ]]; then
      echo "engine_commit=$(git -C "$ROOT/engine" rev-parse HEAD 2>/dev/null || echo unknown)"
    fi
  fi

  run_case() {
    local label="$1"
    local arena_mode="$2"
    local commands="$3"
    local log="$OUT_DIR/${role}_${label}.log"
    local status

    echo
    echo "========== CASE $role/$label (allocator=$arena_mode) =========="
    set +e
    (
      cd "$ROOT"
      {
        if [[ -n "$commands" ]]; then
          printf '%b\n' "$commands"
        fi
        if [[ "$commands" == *"go depth 1"* ]]; then
          sleep "$WAIT_SECONDS"
        fi
        echo "quit"
      } | {
        if [[ "$arena_mode" == "single" ]]; then
          env MALLOC_ARENA_MAX=1 "$binary"
        else
          "$binary"
        fi
      }
    ) >"$log" 2>&1
    status=$?
    set -e
    echo "exit_status=$status"
    grep -E 'NNUE evaluation using|classical evaluation enabled|readyok|bestmove|ERROR:|arena\.c:|Assertion|Aborted|Segmentation fault' "$log" | tail -n 24 || true
    echo "log=$log"
  }

  local classical_variant classical_search nnue_load nnue_search
  classical_variant='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name Use NNUE value false
isready
'
  classical_search='load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name Use NNUE value false
isready
position fen rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1
go depth 1
'
  nnue_load="load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name EvalFile value $NETWORK_REL
setoption name Use NNUE value true
isready
"
  nnue_search="load variants/augmentchess_m1_nnue.ini
setoption name UCI_Variant value augmentchess-m1
setoption name Threads value 1
setoption name EvalFile value $NETWORK_REL
setoption name Use NNUE value true
isready
position fen rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1
go depth 1
"

  run_case bare_quit_default inherit ''
  run_case classical_variant_default inherit "$classical_variant"
  run_case classical_search_default inherit "$classical_search"
  run_case nnue_load_only_default inherit "$nnue_load"
  run_case nnue_search_default inherit "$nnue_search"

  run_case bare_quit_single_arena single ''
  run_case classical_variant_single_arena single "$classical_variant"
  run_case classical_search_single_arena single "$classical_search"
  run_case nnue_load_only_single_arena single "$nnue_load"
  run_case nnue_search_single_arena single "$nnue_search"
}

run_binary_matrix generator "$TOOLS_BIN"
run_binary_matrix runtime "$RUNTIME_BIN"

echo
echo "========== SUMMARY =========="
echo "Logs: $OUT_DIR"
echo "Compare generator_* with runtime_*; do not infer inference-engine status from generator-only tests."
echo "NNUE load is considered proven only when a search log contains both 'NNUE evaluation using' and 'bestmove'."
echo "MALLOC_ARENA_MAX=1 is diagnostic only; it is not applied to the normal training/runtime environment."
