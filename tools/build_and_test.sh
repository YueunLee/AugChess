#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}"
ARCH="${ARCH:-x86-64}"
COMP="${COMP:-gcc}"
if [[ "$COMP" == "clang" ]]; then
  command -v ld.lld >/dev/null 2>&1 || { echo "Clang LTO build requires ld.lld." >&2; exit 1; }
  make -C "$ROOT/engine/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" EXTRALDFLAGS=-fuse-ld=lld build
else
  make -C "$ROOT/engine/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" build
fi
python3 "$ROOT/tests/augmentchess/test_static_geometry.py" --engine "$ROOT/engine/src/stockfish" --config "$ROOT/variants/augmentchess_variants.ini"
