#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NETWORK_REL="${1:-training_data/stage1/augmentchess-stage1.nnue}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools-stage1}/src/stockfish}"
LOG_FILE="${2:-$ROOT/build/stage1_nnue_preflight.log}"
WAIT_SECONDS="${PREFLIGHT_WAIT_SECONDS:-2}"

[[ "$NETWORK_REL" != /* && "$NETWORK_REL" != *[[:space:]]* ]] || { echo "Network path must be repository-relative." >&2; exit 2; }
[[ -s "$ROOT/$NETWORK_REL" ]] || { echo "Stage 1 NNUE missing: $ROOT/$NETWORK_REL" >&2; exit 20; }
[[ -x "$TOOLS_BIN" ]] || { echo "Stage 1 generator missing: $TOOLS_BIN" >&2; exit 1; }
mkdir -p "$(dirname "$LOG_FILE")"
echo "[stage1-nnue-preflight] file=$NETWORK_REL sha256=$(sha256sum "$ROOT/$NETWORK_REL" | awk '{print $1}')"
(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_stage1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-stage1"
    echo "setoption name Threads value 1"
    echo "setoption name EvalFile value $NETWORK_REL"
    echo "setoption name Use NNUE value true"
    echo "isready"
    echo "position startpos"
    echo "go depth 2"
    sleep "$WAIT_SECONDS"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$LOG_FILE"
)
if grep -Eqi 'network evaluation parameters compatible|network file .*not loaded successfully|network .*could not be loaded|Assertion .*failed|Segmentation fault|malloc\(\):|double free' "$LOG_FILE"; then
  echo "Stage 1 NNUE load/runtime error; inspect $LOG_FILE." >&2; exit 1;
fi
grep -q "NNUE evaluation using" "$LOG_FILE" || { echo "NNUE activation not confirmed." >&2; exit 1; }
grep -q "^bestmove " "$LOG_FILE" || { echo "Depth-2 preflight did not finish." >&2; exit 1; }
echo "[stage1-nnue-preflight] PASS"
