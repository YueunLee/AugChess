#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/engine/src/stockfish"
[[ -x "$ENGINE" ]] || { echo "Run tools/build_and_test.sh first." >&2; exit 1; }
exec "$ENGINE" "$@"
