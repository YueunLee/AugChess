#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-python}"
SITE="$("$PYTHON_BIN" -c 'import pathlib, pyspiel; print(pathlib.Path(pyspiel.__file__).resolve().parent)')"
OPEN="$SITE/open_spiel"
if [[ ! -f "$OPEN/spiel.h" || ! -f "$SITE/pyspiel.so" ]]; then
  echo "OpenSpiel C++ headers / pyspiel.so not found under $SITE" >&2
  exit 2
fi
OUT="$ROOT/libaugment_chess_v19_native_large_effects_dev.so"
# Default to an optimized build; development/debug builds can override with
# AUGCHESS_CXXFLAGS="-O0 -g" without editing this script.
read -r -a OPT_FLAGS <<< "${AUGCHESS_CXXFLAGS:--O2}"
${CXX:-g++} -std=c++20 "${OPT_FLAGS[@]}" -fPIC -shared \
  -I"$SITE" -I"$OPEN/abseil-cpp" -I"$OPEN/json/include" \
  "$ROOT/augment_chess_v19_native_pieces.cc" \
  -Wl,--no-as-needed "$SITE/pyspiel.so" -Wl,-rpath,"$SITE" \
  -o "$OUT"
echo "$OUT"
