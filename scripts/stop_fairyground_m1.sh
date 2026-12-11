#!/usr/bin/env bash
# Stop only the Fairyground process recorded by start_fairyground_m1.sh.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FAIRYGROUND_DIR="$ROOT/build/fairyground"
PID_FILE="$FAIRYGROUND_DIR/fairyground.pid"

if [[ ! -s "$PID_FILE" ]]; then
  echo "No managed Fairyground process is recorded."
  exit 0
fi

server_pid="$(cat "$PID_FILE")"
if [[ ! "$server_pid" =~ ^[0-9]+$ ]]; then
  echo "Invalid PID file; removing it." >&2
  rm -f "$PID_FILE"
  exit 1
fi

if ! kill -0 "$server_pid" 2>/dev/null; then
  echo "Fairyground is already stopped."
  rm -f "$PID_FILE"
  exit 0
fi

process_cmd="$(ps -p "$server_pid" -o args= 2>/dev/null || true)"
if [[ "$process_cmd" != *"node server.js"* ]]; then
  echo "PID $server_pid is no longer the recorded Fairyground Node.js process; refusing to kill it." >&2
  rm -f "$PID_FILE"
  exit 1
fi

kill -TERM "$server_pid"
for _ in $(seq 1 10); do
  if ! kill -0 "$server_pid" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Fairyground stopped."
    exit 0
  fi
  sleep 1
done

echo "Fairyground did not stop cleanly; sending SIGKILL." >&2
kill -KILL "$server_pid" 2>/dev/null || true
rm -f "$PID_FILE"
