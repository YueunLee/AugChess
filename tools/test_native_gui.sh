#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/.venv-native"
if [[ ! -x "$VENV/bin/python" ]] || ! "$VENV/bin/python" -c 'import pyspiel, numpy, tree' >/dev/null 2>&1; then
  PYTHON_BASE="${PYTHON_BASE:-python3.13}" VENV_DIR="$VENV" bash "$ROOT/tools/bootstrap_native_env.sh"
fi
PYTHON="$VENV/bin/python"
PLUGIN="$ROOT/ai/openspiel/native_cpp/libaugment_chess_v19_native_large_effects_dev.so"
if [[ ! -f "$PLUGIN" ]]; then
  CXX="${CXX:-clang++}"
  if ! command -v "$CXX" >/dev/null 2>&1; then CXX=g++; fi
  (cd "$ROOT/ai/openspiel/native_cpp" && PYTHON="$PYTHON" CXX="$CXX" AUGCHESS_CXXFLAGS="${AUGCHESS_CXXFLAGS:--O0}" ./build_native_large_effects_dev.sh)
fi
cd "$ROOT"
"$PYTHON" -m py_compile tools/native_gui_server.py
node --check src/native-app.js
node --check src/native-action-model.js
node --check src/native-board-geometry.js
node --check src/native-board-editor.js
"$PYTHON" tools/test_native_gui.py
"$PYTHON" ai/openspiel/native_cpp/test_native_variant_pieces.py
