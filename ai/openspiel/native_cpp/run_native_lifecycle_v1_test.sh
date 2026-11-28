#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SITE="$(python -c 'import pathlib, pyspiel; print(pathlib.Path(pyspiel.__file__).resolve().parent)')"
CXX_BIN="${CXX:-g++}"
OUT="$ROOT/test_native_lifecycle_v1"
"$CXX_BIN" -std=c++17 -O2 -Wall -Wextra \
  -I"$SITE" -I"$SITE/open_spiel/abseil-cpp" -I"$SITE/open_spiel/json/include" -I"$ROOT" \
  "$ROOT/test_native_lifecycle_v1.cc" -o "$OUT"
"$OUT"
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python "$ROOT/test_native_lifecycle_import.py"
