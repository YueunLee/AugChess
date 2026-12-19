#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS_HEAD="071ccdc15e046fee93b4baea1aef4525b624d221"
TRAINER_HEAD="bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"
TOOLS_DIR="${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
VARIANT_CONFIG="$ROOT/variants/augmentchess_stage0_nnue.ini"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}"
ARCH="${ARCH:-x86-64}"
COMPILER="${COMPILER:-${CXX:-}}"
COMP="${COMP:-}"

if [[ -z "$COMPILER" ]]; then
  if [[ "$COMP" == "clang" ]]; then
    for candidate in clang++ clang++-19 clang++-18 clang++-17; do
      if command -v "$candidate" >/dev/null 2>&1; then COMPILER="$candidate"; break; fi
    done
  elif command -v g++ >/dev/null 2>&1; then
    COMPILER="g++"
  else
    for candidate in clang++ clang++-19 clang++-18 clang++-17; do
      if command -v "$candidate" >/dev/null 2>&1; then COMPILER="$candidate"; COMP="clang"; break; fi
    done
  fi
fi
[[ -n "$COMPILER" ]] && command -v "$COMPILER" >/dev/null 2>&1 || {
  echo "A C++17 compiler is required. Set COMPILER=/path/to/compiler." >&2; exit 1;
}
if "$COMPILER" --version | grep -qi clang; then COMP="clang"; else COMP="gcc"; fi
export COMP COMPILER
for tool in git python3 make cmake; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Missing required command: $tool" >&2; exit 1; }
done
mkdir -p "$ROOT/build"
printf 'COMP=%s\nCOMPILER=%s\n' "$COMP" "$COMPILER" > "$ROOT/build/stage0-compiler.txt"
echo "[compiler] COMP=$COMP COMPILER=$COMPILER"

clone_pinned() {
  local url="$1" dir="$2" expected="$3"
  if [[ ! -d "$dir/.git" ]]; then
    git clone "$url" "$dir"
  else
    # Existing build clones may still point to the upstream repository.
    # Update origin so newly pinned commits in the owned fork are fetchable.
    git -C "$dir" remote set-url origin "$url"
  fi
  git -C "$dir" fetch --quiet origin
  git -C "$dir" reset --hard "$expected"
  git -C "$dir" checkout --detach "$expected"
  local actual
  actual="$(git -C "$dir" rev-parse HEAD)"
  [[ "$actual" == "$expected" ]] || { echo "Pinned checkout mismatch: $dir ($actual != $expected)" >&2; exit 1; }
}

echo "[1/8] Validate Stage 0 roster and layout generator"
python3 -m unittest discover -s "$ROOT/tests/nnue" -p 'test_stage0_*.py'
echo "[2/8] Clone pinned NNUE generator and trainer"
clone_pinned https://github.com/YueunLee/variant-nnue-tools.git "$TOOLS_DIR" "$TOOLS_HEAD"
clone_pinned https://github.com/fairy-stockfish/variant-nnue-pytorch.git "$TRAINER_DIR" "$TRAINER_HEAD"
echo "[3/8] Configure Stage 0 trainer runtime controls"
python3 "$ROOT/tools/patch_stage0_dependencies.py" --trainer-dir "$TRAINER_DIR"
echo "[4/8] Validate fork-integrated generator codec and prepare trainer decoder"
python3 "$ROOT/tools/extend_nnue_piece_types.py" --self-test --tools-dir "$TOOLS_DIR" --trainer-dir "$TRAINER_DIR"

echo "[5/8] Build CPU data generator"
make -C "$TOOLS_DIR/src" clean
# 126,976 HalfKAv2 features exceed small-board capacity (77,824);
# the 512-bit packed record remains sufficient for 16 types / 32 pieces.
make -C "$TOOLS_DIR/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" largeboards=yes largedata=no build
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
[[ -x "$TOOLS_BIN" ]] || { echo "Generator binary missing: $TOOLS_BIN" >&2; exit 1; }
"$TOOLS_BIN" check "$VARIANT_CONFIG"

echo "[6/8] Generate Stage 0 trainer schema"
(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_stage0_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-stage0"
    echo "trainer_config augmentchess-stage0 $TRAINER_DIR"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$ROOT/build/stage0_trainer_config.log"
)
VARIANT_H="$TRAINER_DIR/variant.h"
VARIANT_PY="$TRAINER_DIR/variant.py"
for expected in '#define FILES 8' '#define RANKS 8' '#define PIECE_TYPES 16' \
  '#define PIECE_COUNT 32' '#define POCKETS false' '#define KING_SQUARES 64' \
  '#define HAS_KING 1' '#define DATA_SIZE 512'; do
  grep -Fqx "$expected" "$VARIANT_H" || {
    echo "Unexpected Stage 0 schema; missing '$expected' in $VARIANT_H" >&2
    cat "$VARIANT_H" >&2
    exit 1
  }
done
grep -Fqx 'PIECE_TYPES = 16' "$VARIANT_PY" || {
  echo "variant.py does not describe 16 Stage 0 types." >&2; exit 1;
}

echo "[7/8] Build trainer C++ DataLoader"
(
  cd "$TRAINER_DIR"
  rm -rf build
  CXX="$COMPILER" sh compile_data_loader.bat
)

echo "[8/8] Build pinned Fairy-Stockfish inference engine"
git -C "$ROOT" submodule sync -- engine
git -C "$ROOT" submodule update --init --recursive
EXPECTED_ENGINE_REV="$(git -C "$ROOT" ls-tree HEAD engine | awk '{print $3}')"
ACTUAL_ENGINE_REV="$(git -C "$ROOT/engine" rev-parse HEAD)"
[[ "$EXPECTED_ENGINE_REV" == "$ACTUAL_ENGINE_REV" ]] || {
  echo "Fairy-Stockfish submodule mismatch: $ACTUAL_ENGINE_REV (expected $EXPECTED_ENGINE_REV)" >&2
  exit 1
}
make -C "$ROOT/engine/src" clean
make -C "$ROOT/engine/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" largeboards=yes build
python3 "$ROOT/scripts/check_piece_type_enum.py" "$TOOLS_DIR/src/types.h" "$ROOT/engine/src/types.h"
bash "$ROOT/scripts/verify_stage0_runtime.sh"

echo "Stage 0 NNUE setup complete: 16 types / 32 maximum pieces / 8x8 / 512-bit records."
echo "Next: prepare the pinned trainer Python/CUDA environment and run scripts/run_stage0_training_pipeline.sh."
