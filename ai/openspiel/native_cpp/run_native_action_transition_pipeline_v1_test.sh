#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CXX_BIN="${CXX:-g++}"
OUT="$ROOT/test_native_action_transition_pipeline_v1"
"$CXX_BIN" -std=c++17 -O2 -Wall -Wextra -Werror \
  -I"$ROOT" "$ROOT/test_native_action_transition_pipeline_v1.cc" -o "$OUT"
"$OUT"
echo "native action transition pipeline: PASS"
