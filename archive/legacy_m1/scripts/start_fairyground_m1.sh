#!/usr/bin/env bash
# Start Fairyground in the background inside the AugChess container (Docker bridge case B).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FAIRYGROUND_DIR="$ROOT/build/fairyground"
BIND_HOST=0.0.0.0
if [[ -n "$(printenv FAIRYGROUND_BIND_HOST || true)" ]]; then
  BIND_HOST="$(printenv FAIRYGROUND_BIND_HOST)"
fi
PID_FILE="$FAIRYGROUND_DIR/fairyground.pid"
LOG_FILE="$FAIRYGROUND_DIR/fairyground.log"

case "$BIND_HOST" in
  127.0.0.1|0.0.0.0) ;;
  *) echo "FAIRYGROUND_BIND_HOST must be 127.0.0.1 or 0.0.0.0." >&2; exit 2 ;;
esac

[[ -s "$FAIRYGROUND_DIR/server.js" ]] || {
  echo "Fairyground is not installed. Run scripts/setup_fairyground_m1.sh first." >&2
  exit 1
}
mkdir -p "$FAIRYGROUND_DIR"

if [[ -s "$PID_FILE" ]]; then
  old_pid="$(cat "$PID_FILE")"
  if [[ "$old_pid" =~ ^[0-9]+$ ]] && kill -0 "$old_pid" 2>/dev/null; then
    old_cmd="$(ps -p "$old_pid" -o args= 2>/dev/null || true)"
    if [[ "$old_cmd" == *"node server.js"* ]]; then
      echo "Fairyground is already running (PID $old_pid)."
      echo "Log: $LOG_FILE"
      exit 0
    fi
  fi
  rm -f "$PID_FILE"
fi

echo "[fairyground] Starting server in the background (bind=$BIND_HOST)"
nohup env FAIRYGROUND_BIND_HOST="$BIND_HOST" \
  bash "$ROOT/scripts/run_fairyground_m1.sh" >>"$LOG_FILE" 2>&1 </dev/null &
server_pid=$!
printf '%s\n' "$server_pid" > "$PID_FILE"

for attempt in $(seq 1 30); do
  if ! kill -0 "$server_pid" 2>/dev/null; then
    echo "[fairyground] Server exited during startup. Last log lines:" >&2
    tail -n 80 "$LOG_FILE" >&2 || true
    rm -f "$PID_FILE"
    exit 1
  fi

  http_ready=false
  ws_ready=false
  ( : >/dev/tcp/127.0.0.1/5015 ) 2>/dev/null && http_ready=true
  ( : >/dev/tcp/127.0.0.1/5016 ) 2>/dev/null && ws_ready=true
  if [[ "$http_ready" == true && "$ws_ready" == true ]]; then
    echo "[fairyground] Ready."
    echo "HTTP: container port 5015"
    echo "WebSocket: container port 5016"
    echo "Forward both ports through SSH to this container bridge IP; do not expose them publicly."
    echo "PID: $server_pid"
    echo "Log: $LOG_FILE"
    exit 0
  fi
  sleep 1
done

echo "[fairyground] Timed out waiting for ports 5015/5016. Last log lines:" >&2
tail -n 80 "$LOG_FILE" >&2 || true
kill "$server_pid" 2>/dev/null || true
rm -f "$PID_FILE"
exit 1
