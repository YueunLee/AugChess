#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
NETWORK_REL="\${1:-training_data/m1/augmentchess-m1.nnue}"
TOOLS_BIN="\${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
LOG_FILE="\${2:-$ROOT/build/m1_nnue_preflight.log}"
WAIT_SECONDS="\${PREFLIGHT_WAIT_SECONDS:-3}"

[[ "$NETWORK_REL" != /* && "$NETWORK_REL" != *[[:space:]]* ]] || { echo "Network path must be repository-relative and contain no whitespace: $NETWORK_REL" >&2; exit 2; }
[[ -s "$ROOT/$NETWORK_REL" ]] || { echo "NNUE file is missing or empty: $ROOT/$NETWORK_REL" >&2; exit 1; }
[[ -x "$TOOLS_BIN" ]] || { echo "NNUE-tools generator is missing: $TOOLS_BIN. Run scripts/setup_m1_nnue.sh." >&2; exit 1; }
mkdir -p "$(dirname "$LOG_FILE")"

echo "[nnue-preflight] file=$NETWORK_REL"
echo "[nnue-preflight] sha256=$(sha256sum "$ROOT/$NETWORK_REL" | awk '{print $1}')"
if ! (
  cd "$ROOT"
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "setoption name Threads value 1"
    echo "setoption name EvalFile value $NETWORK_REL"
    echo "setoption name Use NNUE value true"
    echo "isready"
    echo "position fen rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1"
    echo "go depth 1"
    sleep "$WAIT_SECONDS"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$LOG_FILE"
); then
  echo "[nnue-preflight] UCI process failed. Full log: $LOG_FILE" >&2
  exit 1
fi
if ! grep -q "NNUE evaluation using" "$LOG_FILE" || ! grep -q "^bestmove " "$LOG_FILE"; then
  echo "[nnue-preflight] The file exists but Fairy-Stockfish did not confirm a usable NNUE." >&2
  echo "[nnue-preflight] Inspect: $LOG_FILE" >&2
  exit 1
fi
echo "[nnue-preflight] PASS: M1 NNUE loaded and evaluated the M1 start position."
