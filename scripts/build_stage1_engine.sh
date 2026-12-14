#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE_SUBMODULE="${FAIRY_STOCKFISH_DIR:-$ROOT/engine}"
PINNED_ENGINE_REV="4779441312a5ddfbee5e340ce46a6b95d23cd421"
PATCH_B64="$ROOT/patches/stage0_stage1_fairy_stockfish.patch.gz.b64"
PATCH_SHA256="d19d405c9daa101802e9871f01105d7aabd767a39b4ade7db015f88b109a98a0"
BUILD_ROOT="${STAGE1_BUILD_DIR:-$ROOT/build/fairy-stockfish-stage0-stage1}"
ENGINE_BUILD="$BUILD_ROOT/engine"
VARIANT_CONFIG="$ROOT/variants/augmentchess_stage1_nnue.ini"
STAGE0_CONFIG="$ROOT/variants/augmentchess_stage0_nnue.ini"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}"
ARCH="${ARCH:-x86-64}"
COMP="${COMP:-gcc}"
COMPILER="${COMPILER:-}"
OPTIMIZE="${OPTIMIZE:-yes}"
LARGEBOARDS="${LARGEBOARDS:-yes}"
NNUE="${NNUE:-no}"

for tool in git tar base64 gzip sha256sum make python3; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "Missing required command: $tool" >&2
    exit 1
  }
done

if [[ ! -d "$ENGINE_SUBMODULE/.git" && ! -f "$ENGINE_SUBMODULE/.git" ]]; then
  echo "Fairy-Stockfish submodule is not initialized: $ENGINE_SUBMODULE" >&2
  echo "Run: git submodule update --init -- engine" >&2
  exit 1
fi
actual_rev="$(git -C "$ENGINE_SUBMODULE" rev-parse HEAD)"
if [[ "$actual_rev" != "$PINNED_ENGINE_REV" ]]; then
  echo "Wrong Fairy-Stockfish revision: $actual_rev" >&2
  echo "Expected: $PINNED_ENGINE_REV" >&2
  exit 1
fi

if [[ -z "$COMPILER" ]]; then
  if [[ "$COMP" == "clang" ]]; then
    for candidate in clang++ clang++-19 clang++-18 clang++-17; do
      if command -v "$candidate" >/dev/null 2>&1; then COMPILER="$candidate"; break; fi
    done
  else
    for candidate in g++ c++; do
      if command -v "$candidate" >/dev/null 2>&1; then COMPILER="$candidate"; break; fi
    done
  fi
fi
[[ -n "$COMPILER" ]] && command -v "$COMPILER" >/dev/null 2>&1 || {
  echo "No C++17 compiler found. Set COMPILER=/path/to/compiler." >&2
  exit 1
}
if "$COMPILER" --version | grep -qi clang; then COMP=clang; else COMP=gcc; fi
export COMP COMPILER

mkdir -p "$BUILD_ROOT"
# The compressed transport has its own checksum in the repository manifest;
# the decoded patch checksum guards the exact source diff applied below.
[[ -f "$PATCH_B64" ]] || { echo "Missing Stage 0+1 patch: $PATCH_B64" >&2; exit 1; }
PATCH_FILE="$BUILD_ROOT/stage0_stage1_fairy_stockfish.patch"
base64 -d "$PATCH_B64" | gzip -dc > "$PATCH_FILE"
decoded_sha="$(sha256sum "$PATCH_FILE" | awk '{print $1}')"
[[ "$decoded_sha" == "$PATCH_SHA256" ]] || {
  echo "Stage 0+1 patch checksum mismatch: $decoded_sha" >&2
  exit 1
}

# Recreate from the pinned upstream submodule in a separate build directory.
# The checked-out submodule itself is never modified.
rm -rf "$ENGINE_BUILD"
mkdir -p "$ENGINE_BUILD"
git -C "$ENGINE_SUBMODULE" archive --format=tar "$PINNED_ENGINE_REV" | tar -xf - -C "$ENGINE_BUILD"

git -C "$ENGINE_BUILD" apply --check "$PATCH_FILE"
git -C "$ENGINE_BUILD" apply "$PATCH_FILE"

printf '[Stage 0+1] upstream=%s compiler=%s jobs=%s arch=%s optimize=%s largeboards=%s\n' \
  "$PINNED_ENGINE_REV" "$COMPILER" "$JOBS" "$ARCH" "$OPTIMIZE" "$LARGEBOARDS"
make -C "$ENGINE_BUILD/src" clean
make -C "$ENGINE_BUILD/src" -j"$JOBS" build \
  ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" \
  optimize="$OPTIMIZE" debug=no nnue="$NNUE" largeboards="$LARGEBOARDS" largedata=no

ENGINE_BIN="$ENGINE_BUILD/src/stockfish"
[[ -x "$ENGINE_BIN" ]] || { echo "Build did not produce $ENGINE_BIN" >&2; exit 1; }
"$ENGINE_BIN" check "$VARIANT_CONFIG"
"$ENGINE_BIN" check "$STAGE0_CONFIG"

AUGCHESS_ENGINE="$ENGINE_BIN" AUGCHESS_STAGE1_CONFIG="$VARIANT_CONFIG" \
  python3 -m unittest discover -s "$ROOT/tests/augmentchess" -p 'test_stage1_engine.py' -v
python3 "$ROOT/tests/augmentchess/test_stage0_geometry.py" \
  --engine "$ENGINE_BIN" --config "$STAGE0_CONFIG"

printf '\nStage 0+1 engine is ready: %s\n' "$ENGINE_BIN"
printf 'Stage 1 variant: %s\n' "$VARIANT_CONFIG"
