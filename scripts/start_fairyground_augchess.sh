#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIRYGROUND_DIR="${FAIRYGROUND_DIR:-$ROOT/build/fairyground}"
BIND_HOST="${FAIRYGROUND_BIND_HOST:-127.0.0.1}"
PID_FILE="$FAIRYGROUND_DIR/fairyground-augchess.pid"
LOG_FILE="$FAIRYGROUND_DIR/fairyground-augchess.log"
case "$BIND_HOST" in 127.0.0.1|0.0.0.0) ;; *) echo "FAIRYGROUND_BIND_HOST must be 127.0.0.1 or 0.0.0.0." >&2; exit 2;; esac
[[ -s "$FAIRYGROUND_DIR/server.js" ]] || { echo "Run scripts/setup_fairyground_augchess.sh first." >&2; exit 1; }
if [[ -s "$PID_FILE" ]]; then
 p="$(cat "$PID_FILE")"
 if [[ "$p" =~ ^[0-9]+$ ]] && kill -0 "$p" 2>/dev/null; then
  cmd="$(ps -p "$p" -o args= 2>/dev/null || true)"
  if [[ "$cmd" == *"node server.js"* ]]; then echo "Fairyground already running (PID $p); log $LOG_FILE"; exit 0; fi
 fi
 rm -f "$PID_FILE"
fi
nohup env FAIRYGROUND_BIND_HOST="$BIND_HOST" bash "$ROOT/scripts/run_fairyground_augchess.sh" >>"$LOG_FILE" 2>&1 </dev/null &
p=$!; printf '%s\n' "$p" > "$PID_FILE"
for _ in $(seq 1 30); do
 if ! kill -0 "$p" 2>/dev/null; then tail -n 80 "$LOG_FILE" >&2 || true; rm -f "$PID_FILE"; exit 1; fi
 http=false; ws=false
 ( : >/dev/tcp/127.0.0.1/5015 ) 2>/dev/null && http=true
 ( : >/dev/tcp/127.0.0.1/5016 ) 2>/dev/null && ws=true
 if [[ "$http" == true && "$ws" == true ]]; then echo "Fairyground ready: HTTP 5015 / WebSocket 5016; PID=$p; log=$LOG_FILE"; exit 0; fi
 sleep 1
done
tail -n 80 "$LOG_FILE" >&2 || true
kill "$p" 2>/dev/null || true
rm -f "$PID_FILE"
echo "Fairyground did not become ready on ports 5015/5016." >&2
exit 1
