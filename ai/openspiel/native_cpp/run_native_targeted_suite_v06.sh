#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
./run_native_targeted_suite_v05.sh
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python test_native_card_actions.py
