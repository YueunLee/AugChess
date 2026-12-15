#!/usr/bin/env bash
# Build a Stage 0+1 NNUE data generator, C++ loader and inference engine.
# The exact Stage 1 C++ movement patch is applied to BOTH generator and runtime.
# This intentionally does not use the old G0-G4/G5 patch chain.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

readonly TOOLS_HEAD="f638781c68c532180a791aa61f384721e9f00d19"
readonly TRAINER_HEAD="bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"
readonly ENGINE_HEAD="4779441312a5ddfbee5e340ce46a6b95d23cd421"
readonly PATCH_SHA256="d19d405c9daa101802e9871f01105d7aabd767a39b4ade7db015f88b109a98a0"

TOOLS_DIR="${NNUE_TOOLS_DIR:-${STAGE1_NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools-stage1}}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-${STAGE1_NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch-stage1}}"
ENGINE_BUILD_ROOT="${STAGE1_NNUE_ENGINE_BUILD_DIR:-$ROOT/build/fairy-stockfish-stage0-stage1-nnue}"
ENGINE_SUBMODULE="${FAIRY_STOCKFISH_DIR:-$ROOT/engine}"
VARIANT_CONFIG="$ROOT/variants/augmentchess_stage1_nnue.ini"
STAGE0_CONFIG="$ROOT/variants/augmentchess_stage0_nnue.ini"
PATCH_B64="$ROOT/patches/stage0_stage1_fairy_stockfish.patch.gz.b64"
PATCH_FILE="$ROOT/build/stage1_nnue_fairy_stockfish.patch"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}"
ARCH="${ARCH:-x86-64}"
COMP="${COMP:-gcc}"
COMPILER="${COMPILER:-}"

for tool in git python3 make cmake base64 gzip sha256sum; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Missing required command: $tool" >&2; exit 1; }
done

if [[ ! -d "$ENGINE_SUBMODULE/.git" && ! -f "$ENGINE_SUBMODULE/.git" ]]; then
  echo "Fairy-Stockfish submodule is not initialized: $ENGINE_SUBMODULE" >&2
  echo "Run: git submodule update --init -- engine" >&2
  exit 1
fi
actual_engine="$(git -C "$ENGINE_SUBMODULE" rev-parse HEAD)"
[[ "$actual_engine" == "$ENGINE_HEAD" ]] || {
  echo "Wrong Fairy-Stockfish submodule revision: $actual_engine (expected $ENGINE_HEAD)." >&2
  exit 1
}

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
  echo "No C++ compiler found; set COMPILER=/path/to/compiler." >&2
  exit 1
}
if "$COMPILER" --version | grep -qi clang; then COMP=clang; else COMP=gcc; fi
export COMP COMPILER

clone_pinned() {
  local url="$1" dir="$2" expected="$3" actual
  if [[ ! -d "$dir/.git" ]]; then
    mkdir -p "$(dirname "$dir")"
    git clone "$url" "$dir"
  fi
  git -C "$dir" fetch --quiet origin
  git -C "$dir" reset --hard "$expected"
  git -C "$dir" checkout --detach "$expected"
  actual="$(git -C "$dir" rev-parse HEAD)"
  [[ "$actual" == "$expected" ]] || {
    echo "Pinned checkout mismatch in $dir: $actual != $expected" >&2
    exit 1
  }
}

mkdir -p "$ROOT/build"
echo "[1/9] Validate Stage 1 roster, packed codec and training layout contracts"
python3 -m unittest discover -s "$ROOT/tests/nnue" -p 'test_stage1_nnue.py' -v
python3 "$ROOT/tools/extend_nnue_piece_types.py" --self-test

echo "[2/9] Clone the pinned NNUE generator and trainer"
clone_pinned https://github.com/fairy-stockfish/variant-nnue-tools.git "$TOOLS_DIR" "$TOOLS_HEAD"
clone_pinned https://github.com/fairy-stockfish/variant-nnue-pytorch.git "$TRAINER_DIR" "$TRAINER_HEAD"

echo "[3/9] Decode and verify the Stage 0+1 engine patch"
[[ -s "$PATCH_B64" ]] || { echo "Missing Stage 0+1 patch payload: $PATCH_B64" >&2; exit 1; }
base64 -d "$PATCH_B64" | gzip -dc > "$PATCH_FILE"
actual_patch_sha="$(sha256sum "$PATCH_FILE" | awk '{print $1}')"
[[ "$actual_patch_sha" == "$PATCH_SHA256" ]] || {
  echo "Stage 0+1 patch SHA-256 mismatch: $actual_patch_sha" >&2
  exit 1
}

echo "[4/9] Apply the EXACT Stage 1 movement/search patch to the NNUE generator"
# This is essential: a generator using placeholder Betza moves would produce
# labels from a different game than the Stage 1 inference/runtime engine.
if git -C "$TOOLS_DIR" apply --check --ignore-whitespace "$PATCH_FILE"; then
  git -C "$TOOLS_DIR" apply --ignore-whitespace "$PATCH_FILE"
elif git -C "$TOOLS_DIR" apply --check --3way --ignore-whitespace "$PATCH_FILE"; then
  git -C "$TOOLS_DIR" apply --3way --ignore-whitespace "$PATCH_FILE"
else
  echo "The pinned NNUE generator does not accept the Stage 1 engine patch." >&2
  echo "Refusing to generate training data with non-identical movement rules." >&2
  exit 1
fi

echo "[5/9] Apply deterministic generator/trainer and variable-width SFEN patches"
python3 "$ROOT/tools/patch_stage0_dependencies.py" --tools-dir "$TOOLS_DIR" --trainer-dir "$TRAINER_DIR"
python3 "$ROOT/tools/extend_nnue_piece_types.py" --self-test --tools-dir "$TOOLS_DIR" --trainer-dir "$TRAINER_DIR"

echo "[6/9] Build the 24-type / 48-piece / 1024-bit Stage 1 data generator"
make -C "$TOOLS_DIR/src" clean
make -C "$TOOLS_DIR/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" \
  nnue=yes largeboards=yes largedata=yes build
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
[[ -x "$TOOLS_BIN" ]] || { echo "Stage 1 generator binary missing: $TOOLS_BIN" >&2; exit 1; }
"$TOOLS_BIN" check "$VARIANT_CONFIG"

echo "[7/9] Generate and verify the Stage 1 trainer schema"
(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_stage1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-stage1"
    echo "trainer_config augmentchess-stage1 $TRAINER_DIR"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$ROOT/build/stage1_trainer_config.log"
)
VARIANT_H="$TRAINER_DIR/variant.h"
VARIANT_PY="$TRAINER_DIR/variant.py"
for expected in '#define FILES 8' '#define RANKS 8' '#define PIECE_TYPES 24' \
  '#define PIECE_COUNT 48' '#define POCKETS false' '#define KING_SQUARES 64' \
  '#define HAS_KING 1' '#define DATA_SIZE 1024'; do
  grep -Fqx "$expected" "$VARIANT_H" || {
    echo "Unexpected Stage 1 trainer schema; missing '$expected' in $VARIANT_H" >&2
    cat "$VARIANT_H" >&2
    exit 1
  }
done
grep -Fqx 'PIECE_TYPES = 24' "$VARIANT_PY" || {
  echo "variant.py does not describe 24 Stage 1 piece types." >&2; exit 1;
}
grep -Fqx 'PIECES = 2 * PIECE_TYPES' "$VARIANT_PY" || {
  echo "variant.py PIECES formula mismatch." >&2; exit 1;
}
python3 - "$VARIANT_H" "$ROOT/build/stage1_nnue_schema.txt" <<'PY'
import re,sys
from pathlib import Path
text=Path(sys.argv[1]).read_text()
expected={"PIECE_TYPES":24,"PIECE_COUNT":48,"DATA_SIZE":1024,"KING_SQUARES":64}
values={}
for name in expected:
    match=re.search(rf"^#define {name} (\d+)$",text,re.M)
    if not match: raise SystemExit(f"missing {name} in variant.h")
    values[name]=int(match.group(1))
for name,value in expected.items():
    if values[name]!=value: raise SystemExit(f"{name}={values[name]}, expected {value}")
Path(sys.argv[2]).write_text(
    "variant=augmentchess-stage1\npiece_types=24\nmax_pieces=48\n"
    "data_size_bits=1024\npacked_record_bytes=136\nfeature_set=HalfKAv2^\n",
    encoding="utf-8",
)
print("Stage 1 trainer schema: 24 types / 48 pieces / 1024 bits / 136 bytes per record: PASS")
PY

echo "[8/9] Build the matching C++ DataLoader"
(
  cd "$TRAINER_DIR"
  rm -rf build
  CXX="$COMPILER" sh compile_data_loader.bat
)
[[ -s "$TRAINER_DIR/training_data_loader.so" || -s "$TRAINER_DIR/training_data_loader.dylib" ]] || {
  echo "Trainer C++ DataLoader library was not produced." >&2
  find "$TRAINER_DIR" -maxdepth 2 -type f -name 'training_data_loader.*' -print >&2
  exit 1
}

echo "[9/9] Build the NNUE-enabled Stage 1 inference engine and verify generator/runtime parity"
COMP="$COMP" COMPILER="$COMPILER" NNUE=yes LARGEBOARDS=yes \
  STAGE1_BUILD_DIR="$ENGINE_BUILD_ROOT" JOBS="$JOBS" ARCH="$ARCH" \
  bash "$ROOT/scripts/build_stage1_engine.sh"
ENGINE_BIN="$ENGINE_BUILD_ROOT/engine/src/stockfish"
[[ -x "$ENGINE_BIN" ]] || { echo "Stage 1 inference engine missing: $ENGINE_BIN" >&2; exit 1; }

python3 "$ROOT/scripts/check_piece_type_enum.py" "$TOOLS_DIR/src/types.h" "$ENGINE_BUILD_ROOT/engine/src/types.h"
AUGCHESS_ENGINE="$TOOLS_BIN" AUGCHESS_STAGE1_CONFIG="$VARIANT_CONFIG" \
  python3 -m unittest discover -s "$ROOT/tests/augmentchess" -p 'test_stage1_engine.py' -v
AUGCHESS_ENGINE="$ENGINE_BIN" AUGCHESS_STAGE1_CONFIG="$VARIANT_CONFIG" \
  python3 -m unittest discover -s "$ROOT/tests/augmentchess" -p 'test_stage1_engine.py' -v
python3 "$ROOT/tests/augmentchess/test_stage0_geometry.py" \
  --engine "$ENGINE_BIN" --compare-engine "$TOOLS_BIN" --config "$STAGE0_CONFIG"

mkdir -p "$ROOT/build"
printf 'COMP=%s\nCOMPILER=%s\nTOOLS_COMMIT=%s\nTRAINER_COMMIT=%s\nENGINE_COMMIT=%s\n' \
  "$COMP" "$COMPILER" "$TOOLS_HEAD" "$TRAINER_HEAD" "$ENGINE_HEAD" > "$ROOT/build/stage1-nnue-build.txt"
echo "Stage 1 NNUE setup complete."
echo "Generator: $TOOLS_BIN"
echo "Inference engine: $ENGINE_BIN"
echo "Trainer: $TRAINER_DIR (24 types / 48 pieces / DATA_SIZE=1024)"
echo "Next: bash scripts/setup_stage1_nnue_python.sh"
echo "Then: bash scripts/run_stage1_training_pipeline.sh smoke"
