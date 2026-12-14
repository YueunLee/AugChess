#!/usr/bin/env bash
# Run Fairyground with all catalogued AugChess variants and available trained networks.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIRYGROUND_DIR="${FAIRYGROUND_DIR:-$ROOT/build/fairyground}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
CATALOG="$ROOT/variants/fairyground/variant_catalog.json"
BIND_HOST="${FAIRYGROUND_BIND_HOST:-127.0.0.1}"
cd "$ROOT"
case "$BIND_HOST" in 127.0.0.1|0.0.0.0) ;; *) echo "FAIRYGROUND_BIND_HOST must be 127.0.0.1 or 0.0.0.0." >&2; exit 2;; esac
[[ -s "$FAIRYGROUND_DIR/server.js" && -s "$FAIRYGROUND_DIR/public/index.html" ]] || { echo "Fairyground is not installed; run scripts/setup_fairyground_augchess.sh first." >&2; exit 1; }
[[ -x "$ENGINE_BIN" ]] || { echo "AugChess engine missing: $ENGINE_BIN" >&2; exit 1; }
grep -Fq "app.listen(port, \"$BIND_HOST\"" "$FAIRYGROUND_DIR/server.js" || { echo "HTTP server bind mismatch; rerun setup with FAIRYGROUND_BIND_HOST=$BIND_HOST." >&2; exit 1; }
grep -Fq "host: \"$BIND_HOST\"" "$FAIRYGROUND_DIR/server.js" || { echo "WebSocket bind mismatch; rerun setup with FAIRYGROUND_BIND_HOST=$BIND_HOST." >&2; exit 1; }
python3 "$ROOT/scripts/prepare_fairyground_augchess_engines.py" --catalog "$CATALOG" --repo-root "$ROOT" --fairyground-dir "$FAIRYGROUND_DIR" --engine-bin "$ENGINE_BIN"
bash "$ROOT/scripts/verify_stage0_nnue_file.sh" training_data/stage0/augmentchess-stage0.nnue "$FAIRYGROUND_DIR/stage0-gen5-preflight.log"
echo "========== AUGCHESS STAGE0 GEN5 / FAIRYGROUND =========="
echo "NNUE: $ROOT/training_data/stage0/augmentchess-stage0.nnue"
echo "Variant: augmentchess-stage0"
echo "Fairyground: $FAIRYGROUND_DIR"
echo "Bind host: $BIND_HOST; HTTP port: 5015; WebSocket port: 5016"
if [[ "$BIND_HOST" == "0.0.0.0" ]]; then echo "Keep these ports private and SSH-forward 5015/5016 only; do not expose them publicly."; fi
echo "Open http://localhost:5015 after forwarding both ports."
echo "In Engine Management, choose Load Engine List, then select AugChess Stage 0 Gen5."
cd "$FAIRYGROUND_DIR"
exec node server.js
