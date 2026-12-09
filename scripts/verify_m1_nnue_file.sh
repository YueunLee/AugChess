#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NETWORK_REL="${1:-training_data/m1/augmentchess-m1.nnue}"
TOOLS_BIN="${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}"
LOG_FILE="${2:-$ROOT/build/m1_nnue_preflight.log}"
WAIT_SECONDS="${PREFLIGHT_WAIT_SECONDS:-1}"

[[ "$NETWORK_REL" != /* && "$NETWORK_REL" != *[[:space:]]* ]] || {
  echo "Network path must be repository-relative and contain no whitespace: $NETWORK_REL" >&2
  exit 2
}
[[ -s "$ROOT/$NETWORK_REL" ]] || {
  echo "NNUE file is missing or empty: $ROOT/$NETWORK_REL" >&2
  exit 20
}
[[ -x "$TOOLS_BIN" ]] || {
  echo "NNUE-tools generator is missing: $TOOLS_BIN. Run scripts/setup_m1_nnue.sh." >&2
  exit 1
}
mkdir -p "$(dirname "$LOG_FILE")"

echo "[nnue-preflight] file=$NETWORK_REL"
echo "[nnue-preflight] sha256=$(sha256sum "$ROOT/$NETWORK_REL" | awk '{print $1}')"

(
  cd "$ROOT"
  set +e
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
  pipeline_status=("${PIPESTATUS[@]}")
  set -e

  engine_status="${pipeline_status[1]:-1}"
  tee_status="${pipeline_status[2]:-1}"

  if [[ "$tee_status" != 0 ]]; then
    echo "[nnue-preflight] tee failed with status $tee_status." >&2
    exit 70
  fi

  # Runtime crashes take precedence even if the log also contains a
  # network-related message: an abort is not a trustworthy load diagnosis.
  if grep -Eqi 'arena\\.c:.*Assertion|Assertion .*failed|Segmentation fault|malloc\\(\\):|double free|corrupted (size|double-linked list)' "$LOG_FILE"; then
    echo "[nnue-preflight] Engine hit an allocator/runtime assertion; this is not an NNUE-repair signal." >&2
    exit 70
  fi

  # Only a cleanly reported NNUE compatibility/load rejection justifies
  # rebuilding the network. A crash or allocator assertion does not.
  if grep -Eqi 'network evaluation parameters compatible|network file .*not loaded successfully|network .*could not be loaded' "$LOG_FILE"; then
    echo "[nnue-preflight] Engine explicitly rejected the NNUE network." >&2
    exit 10
  fi

  if [[ "$engine_status" != 0 ]]; then
    echo "[nnue-preflight] Engine process failed (exit=$engine_status)." >&2
    echo "[nnue-preflight] This is an engine/runtime failure, not evidence that the NNUE file is invalid." >&2
    echo "[nnue-preflight] Full log: $LOG_FILE" >&2
    exit 70
  fi

  if ! grep -q "NNUE evaluation using" "$LOG_FILE"; then
    echo "[nnue-preflight] Engine exited normally but did not confirm NNUE activation." >&2
    echo "[nnue-preflight] Full log: $LOG_FILE" >&2
    exit 70
  fi
  if ! grep -q "^bestmove " "$LOG_FILE"; then
    echo "[nnue-preflight] Engine exited normally but did not complete the depth-1 search." >&2
    echo "[nnue-preflight] Full log: $LOG_FILE" >&2
    exit 70
  fi
)

echo "[nnue-preflight] PASS: M1 NNUE loaded and evaluated the M1 start position."
