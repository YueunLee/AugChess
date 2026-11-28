#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-python}"
SITE="$("$PYTHON_BIN" - <<'PY'
import pathlib, pyspiel
print(pathlib.Path(pyspiel.__file__).resolve().parent)
PY
)"
OPEN="$SITE/open_spiel"
if [[ ! -f "$OPEN/spiel.h" || ! -f "$SITE/pyspiel.so" ]]; then
  echo "OpenSpiel C++ headers / pyspiel.so not found under $SITE" >&2
  exit 2
fi
OUT="$ROOT/libaugment_chess_v19_native_base_dev.so"
${CXX:-g++} -std=c++17 -O2 -fPIC -shared \
  -I"$SITE" -I"$OPEN/abseil-cpp" -I"$OPEN/json/include" \
  "$ROOT/augment_chess_v19_native_base.cc" \
  -Wl,--no-as-needed "$SITE/pyspiel.so" -Wl,-rpath,"$SITE" \
  -o "$OUT"
echo "$OUT"
