#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIRYGROUND_DIR="${FAIRYGROUND_DIR:-$ROOT/build/fairyground}"
PID_FILE="$FAIRYGROUND_DIR/fairyground-augchess.pid"
if [[ ! -s "$PID_FILE" ]]; then echo "No managed AugChess Fairyground PID file."; exit 0; fi
p="$(cat "$PID_FILE")"
if [[ "$p" =~ ^[0-9]+$ ]] && kill -0 "$p" 2>/dev/null; then
 cmd="$(ps -p "$p" -o args= 2>/dev/null || true)"
 if [[ "$cmd" == *"node server.js"* ]]; then kill -TERM "$p"; else echo "PID $p is not a Fairyground node server; refusing to stop it." >&2; exit 1; fi
fi
rm -f "$PID_FILE"
echo "AugChess Fairyground stopped."
