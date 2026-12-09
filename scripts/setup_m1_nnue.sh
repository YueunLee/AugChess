#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_HEAD="f638781c68c532180a791aa61f384721e9f00d19"
TRAINER_HEAD="bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"
TOOLS_DIR="${NNUE_TOOLS_DIR:-$ROOT/build/variant-nnue-tools}"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
VARIANT_CONFIG="$ROOT/variants/augmentchess_m1_nnue.ini"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}"
ARCH="${ARCH:-x86-64}"

# Select one compiler consistently for the generator, trainer DataLoader and
# AugChess runtime engine. COMPILER may be a versioned executable such as
# clang++-17; COMP selects the Fairy-Stockfish Makefile flag family.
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
      if command -v "$candidate" >/dev/null 2>&1; then
        COMPILER="$candidate"
        [[ -n "$COMP" ]] || COMP="clang"
        break
      fi
    done
  fi
fi

[[ -n "$COMPILER" ]] && command -v "$COMPILER" >/dev/null 2>&1 || {
  echo "A C++17 compiler (g++ or clang++) is required. Set COMPILER=/path/to/compiler." >&2
  exit 1
}

# Match the Makefile compiler family to the actual compiler executable.
if "$COMPILER" --version | grep -qi clang; then COMP="clang"; else COMP="gcc"; fi
export COMP COMPILER

for tool in git python3 make cmake; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "Missing required command: $tool" >&2
    exit 1
  }
done

echo "[compiler] COMP=$COMP COMPILER=$COMPILER"
mkdir -p "$ROOT/build"
printf 'COMP=%s\nCOMPILER=%s\n' "$COMP" "$COMPILER" > "$ROOT/build/m1-compiler.txt"

clone_pinned() {
  local url="$1" dir="$2" head="$3"
  if [[ ! -d "$dir/.git" ]]; then
    git clone "$url" "$dir"
  fi
  git -C "$dir" fetch --quiet origin
  # These toolchain directories are dedicated build checkouts. Reset tracked
  # files to the pinned commit so rerunning setup safely reapplies our patch.
  git -C "$dir" reset --hard "$head"
  git -C "$dir" checkout --detach "$head"
  local actual
  actual="$(git -C "$dir" rev-parse HEAD)"
  [[ "$actual" == "$head" ]] || {
    echo "Pinned checkout mismatch: $dir ($actual != $head)" >&2
    exit 1
  }
}

echo "[1/7] Validate local M1 variant/FEN manifests"
python3 -m unittest discover -s "$ROOT/tests/nnue" -p 'test_*.py'

echo "[2/7] Clone pinned NNUE tools and trainer"
clone_pinned https://github.com/fairy-stockfish/variant-nnue-tools.git "$TOOLS_DIR" "$TOOLS_HEAD"
clone_pinned https://github.com/fairy-stockfish/variant-nnue-pytorch.git "$TRAINER_DIR" "$TRAINER_HEAD"

echo "[3/7] Patch packed-SFEN piece-type codec in both endpoints"
python3 "$ROOT/tools/extend_nnue_piece_types.py" \
  --self-test --tools-dir "$TOOLS_DIR" --trainer-dir "$TRAINER_DIR"

echo "[4/7] Build CPU training-data generator"
make -C "$TOOLS_DIR/src" clean
make -C "$TOOLS_DIR/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" build
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
[[ -x "$TOOLS_BIN" ]] || { echo "Generator binary missing: $TOOLS_BIN" >&2; exit 1; }
"$TOOLS_BIN" check "$VARIANT_CONFIG"

echo "[5/7] Generate trainer schema from the exact shared M1 variant"
(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "trainer_config augmentchess-m1 $TRAINER_DIR"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$ROOT/build/m1_trainer_config.log"
)

VARIANT_H="$TRAINER_DIR/variant.h"
VARIANT_PY="$TRAINER_DIR/variant.py"
for expected in \
  '#define FILES 8' \
  '#define RANKS 8' \
  '#define PIECE_TYPES 18' \
  '#define PIECE_COUNT 36' \
  '#define POCKETS false' \
  '#define KING_SQUARES 64' \
  '#define HAS_KING 1' \
  '#define DATA_SIZE 512'; do
  grep -Fqx "$expected" "$VARIANT_H" || {
    echo "Unexpected trainer schema: missing '$expected' in $VARIANT_H" >&2
    cat "$VARIANT_H" >&2
    exit 1
  }
done
grep -Fqx 'PIECE_TYPES = 18' "$VARIANT_PY" || {
  echo "variant.py does not describe 18 piece types" >&2
  exit 1
}

echo "[6/7] Build trainer C++ DataLoader"
(
  cd "$TRAINER_DIR"
  rm -rf build
  CXX="$COMPILER" sh compile_data_loader.bat
)

echo "[7/7] Build AugChess inference engine with largeboards=yes (game board remains 8x8)"
if [[ ! -f "$ROOT/engine/src/Makefile" ]]; then
  git -C "$ROOT" submodule update --init --recursive
fi

# A fresh Git clone has the pinned engine submodule but does not yet have the
# unpacked G0-G4 patch. bootstrap.sh verifies and restores that release payload,
# then applies G0-G5c and runs the engine regression suites. Avoid invoking the
# lower-level runner before this bootstrap has materialized its patch inputs.
PATCHSET_READY=yes
for patch in \
  augmentchess_v19_g0_g4.patch \
  augmentchess_v19_g5a_grappler.patch.gz \
  augmentchess_v19_g5b_log.patch.gz \
  augmentchess_v19_g5c_merchant.patch.gz; do
  [[ -s "$ROOT/patches/$patch" ]] || PATCHSET_READY=no
done
if [[ "$PATCHSET_READY" == yes ]]; then
  CLEAN_BUILD=yes bash "$ROOT/tools/build_and_test.sh"
else
  echo "[bootstrap] Restoring checksum-verified G0-G4 payload and applying G0-G5c."
  bash "$ROOT/bootstrap.sh"
fi

for patch in \
  augmentchess_v19_g0_g4.patch \
  augmentchess_v19_g5a_grappler.patch.gz \
  augmentchess_v19_g5b_log.patch.gz \
  augmentchess_v19_g5c_merchant.patch.gz; do
  [[ -s "$ROOT/patches/$patch" ]] || {
    echo "Bootstrap did not restore required engine patch: $patch" >&2
    exit 1
  }
done

make -C "$ROOT/engine/src" clean
make -C "$ROOT/engine/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" largeboards=yes build
"$ROOT/engine/src/stockfish" check "$VARIANT_CONFIG"

# Confirm that runtime and data-generator derive byte-identical NNUE schemas.
RUNTIME_SCHEMA="$ROOT/build/runtime-m1-schema"
mkdir -p "$RUNTIME_SCHEMA"
(
  cd "$ROOT"
  {
    echo "load variants/augmentchess_m1_nnue.ini"
    echo "setoption name UCI_Variant value augmentchess-m1"
    echo "trainer_config augmentchess-m1 $RUNTIME_SCHEMA"
    echo "quit"
  } | "$ROOT/engine/src/stockfish" 2>&1 | tee "$ROOT/build/runtime_m1_trainer_config.log"
)
diff -u "$VARIANT_H" "$RUNTIME_SCHEMA/variant.h"
diff -u "$VARIANT_PY" "$RUNTIME_SCHEMA/variant.py"

# Compare legal move generation in the data generator and runtime engine.
# Perft(2) checks each root move and its legal replies from both M1 opening
# layouts, so mismatched Betza/profile interpretation fails setup immediately.
run_m1_perft() {
  local binary="$1" label="$2" fen="$3"
  local raw="$ROOT/build/${label}.raw"
  local moves="$ROOT/build/${label}.moves"
  (
    cd "$ROOT"
    {
      echo "load variants/augmentchess_m1_nnue.ini"
      echo "setoption name UCI_Variant value augmentchess-m1"
      echo "position fen $fen"
      echo "go perft 2"
      sleep 2
      echo "quit"
    } | "$binary" > "$raw" 2>&1
  )
  if ! grep -E '^[a-h][1-8][a-h][1-8]: ' "$raw" | sort > "$moves"; then
    echo "No perft root moves captured from $label" >&2
    cat "$raw" >&2
    exit 1
  fi
}

compare_m1_book_perft() {
  local book_label="$1" book_file="$2" index=0 fen
  while IFS= read -r fen; do
    [[ -n "$fen" ]] || continue
    run_m1_perft "$TOOLS_BIN" "generator_${book_label}_${index}" "$fen"
    run_m1_perft "$ROOT/engine/src/stockfish" "runtime_${book_label}_${index}" "$fen"
    diff -u \
      "$ROOT/build/generator_${book_label}_${index}.moves" \
      "$ROOT/build/runtime_${book_label}_${index}.moves"
    index=$((index + 1))
  done < "$book_file"
  [[ "$index" -eq 4 ]] || {
    echo "Expected 4 EPD entries in $book_file, found $index" >&2
    exit 1
  }
}

compare_m1_book_perft train "$ROOT/data/m1_train.epd"
compare_m1_book_perft validation "$ROOT/data/m1_validation.epd"

echo
echo "M1 NNUE setup complete."
echo "Generator: $TOOLS_BIN"
echo "Trainer:   $TRAINER_DIR"
echo "Inference: $ROOT/engine/src/stockfish (largeboards=yes; M1 variant still 8x8)"
echo "Schema:    $VARIANT_H / $VARIANT_PY"
echo "Next:      bash scripts/setup_m1_nnue_python.sh"
