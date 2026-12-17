#!/usr/bin/env bash
# Launch the local Fairyground UI/backend with the AugChess M1 Gen20 engine wrapper.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIRYGROUND_DIR="${FAIRYGROUND_DIR:-$ROOT/build/fairyground}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
VARIANT_CONFIG="$ROOT/variants/augmentchess_m1_nnue.ini"
FAIRYGROUND_BIND_HOST="${FAIRYGROUND_BIND_HOST:-127.0.0.1}"
case "$FAIRYGROUND_BIND_HOST" in
  127.0.0.1|0.0.0.0) ;;
  *) echo "FAIRYGROUND_BIND_HOST must be 127.0.0.1 or 0.0.0.0." >&2; exit 2 ;;
esac
GEN20_NET_INPUT="${M1_GEN20_NET:-training_data/m1/iterative/20261210T062418Z-409647-gen1_to_gen20-20261211T005029Z-524332/gen20-data/augmentchess-m1.nnue}"

[[ "$FAIRYGROUND_DIR" == /* ]] || FAIRYGROUND_DIR="$ROOT/$FAIRYGROUND_DIR"
if [[ "$GEN20_NET_INPUT" == /* ]]; then
  case "$GEN20_NET_INPUT" in
    "$ROOT"/*) GEN20_NET_REL="${GEN20_NET_INPUT#"$ROOT"/}" ;;
    *) echo "M1_GEN20_NET must be inside the AugChess repository: $GEN20_NET_INPUT" >&2; exit 2 ;;
  esac
else
  GEN20_NET_REL="$GEN20_NET_INPUT"
fi
case "$GEN20_NET_REL" in
  ""|/*|..|../*|*/../*|*/..) echo "Invalid repository-relative M1_GEN20_NET: $GEN20_NET_REL" >&2; exit 2 ;;
esac
[[ "$GEN20_NET_REL" != *[[:space:]]* ]] || { echo "M1_GEN20_NET must not contain whitespace." >&2; exit 2; }
GEN20_NET_ABS="$ROOT/$GEN20_NET_REL"

[[ -x "$ENGINE_BIN" ]] || { echo "M1 engine missing: $ENGINE_BIN" >&2; exit 1; }
[[ -s "$VARIANT_CONFIG" ]] || { echo "M1 variant config missing: $VARIANT_CONFIG" >&2; exit 1; }
[[ -s "$GEN20_NET_ABS" ]] || { echo "Gen20 NNUE missing: $GEN20_NET_ABS" >&2; exit 1; }
[[ -s "$FAIRYGROUND_DIR/server.js" && -s "$FAIRYGROUND_DIR/public/index.html" ]] || {
  echo "Fairyground is not installed. Run: bash scripts/setup_fairyground_m1.sh" >&2
  exit 1
}
bash "$ROOT/scripts/verify_m1_nnue_file.sh" "$GEN20_NET_REL" "$FAIRYGROUND_DIR/gen20_preflight.log"

grep -Fq "app.listen(port, \"$FAIRYGROUND_BIND_HOST\"" "$FAIRYGROUND_DIR/server.js" || {
  echo "Fairyground HTTP bind host does not match FAIRYGROUND_BIND_HOST. Re-run setup with the same value." >&2
  exit 1
}
grep -Fq "new WebSocketServer({ port: port + 1, host: \"$FAIRYGROUND_BIND_HOST\" }" "$FAIRYGROUND_DIR/server.js" || {
  echo "Fairyground WebSocket bind host does not match FAIRYGROUND_BIND_HOST. Re-run setup with the same value." >&2
  exit 1
}

ENGINE_WRAPPER="$FAIRYGROUND_DIR/augmentchess-m1-gen20"
cat > "$ENGINE_WRAPPER" <<EOF_ENGINE
#!/usr/bin/env bash
set -euo pipefail
exec "$ENGINE_BIN" load "$VARIANT_CONFIG"
EOF_ENGINE
chmod 700 "$ENGINE_WRAPPER"

echo "========== AUGMENTCHESS M1 / FAIRYGROUND =========="
echo "Gen20 NNUE: $GEN20_NET_ABS"
echo "Engine wrapper: $ENGINE_WRAPPER"
echo "Engine binary: $ENGINE_BIN"
echo "Variant: augmentchess-m1"
echo "Container bind host: $FAIRYGROUND_BIND_HOST"
echo "HTTP: port 5015"
echo "WebSocket: port 5016"
if [[ "$FAIRYGROUND_BIND_HOST" == "0.0.0.0" ]]; then
  echo "IMPORTANT: keep ports private; forward 5015/5016 through SSH to this container bridge IP."
fi
echo
echo "Keep this process running. Forward both ports through SSH to this container bridge IP:"
echo "  ssh -J <jump-host> -p <docker-ssh-port> -N -L 5015:<container-ip>:5015 -L 5016:<container-ip>:5016 <docker-host>"
echo "Then open http://localhost:5015 in the browser."
echo
echo "In Fairyground Engine Management, add a UCI engine using:"
echo "  Executable: $ENGINE_WRAPPER"
echo "  Working directory: $ROOT"
echo "  EvalFile: $GEN20_NET_ABS"
echo "  Use NNUE: true"
echo
echo "Starting Fairyground server. Press Ctrl+C to stop."
cd "$FAIRYGROUND_DIR"
exec node server.js
