#!/usr/bin/env bash
set -eo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS_HEAD="f638781c68c532180a791aa61f384721e9f00d19"
TRAINER_HEAD="bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"
TOOLS_DIR="$ORTHODOX_NNUE_TOOLS_DIR"
TRAINER_DIR="$ORTHODOX_NNUE_TRAINER_DIR"
PYTHON="$ORTHODOX_PYTHON"
JOBS="$JOBS"
ARCH="$ARCH"
COMPILER="$COMPILER"
COMP="$COMP"

[[ -n "$TOOLS_DIR" ]] || TOOLS_DIR="$ROOT/build/orthodox-nnue-tools"
[[ -n "$TRAINER_DIR" ]] || TRAINER_DIR="$ROOT/build/orthodox-nnue-pytorch"
[[ -n "$PYTHON" ]] || PYTHON="$ROOT/build/variant-nnue-pytorch/env/bin/python"
[[ -n "$JOBS" ]] || JOBS="$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
[[ -n "$ARCH" ]] || ARCH="x86-64"

if [[ -z "$COMPILER" ]]; then
  COMPILER="$CXX"
fi
if [[ -z "$COMPILER" ]]; then
  if command -v g++ >/dev/null 2>&1; then
    COMPILER="g++"
  else
    for candidate in clang++ clang++-19 clang++-18 clang++-17; do
      if command -v "$candidate" >/dev/null 2>&1; then
        COMPILER="$candidate"
        COMP="clang"
        break
      fi
    done
  fi
fi
[[ -n "$COMPILER" ]] && command -v "$COMPILER" >/dev/null 2>&1 || {
  echo "A C++17 compiler is required. Set COMPILER=/path/to/compiler." >&2
  exit 1
}
if "$COMPILER" --version | grep -qi clang; then COMP="clang"; else COMP="gcc"; fi
export COMP COMPILER

for tool in git make cmake python3; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "Missing required command: $tool" >&2
    exit 1
  }
done

[[ -x "$PYTHON" ]] || {
  echo "Python environment not found: $PYTHON" >&2
  echo "Run scripts/setup_m1_nnue_python.sh first, or set ORTHODOX_PYTHON." >&2
  exit 1
}

echo "[0/5] Validate shell and Python syntax"
bash -n "$ROOT/scripts/setup_orthodox_nnue.sh"
bash -n "$ROOT/scripts/run_orthodox_nnue_baseline.sh"
"$PYTHON" - "$ROOT/scripts/evaluate_orthodox_nnue.py" "$ROOT/scripts/validate_orthodox_nnue_data.py" <<'PY'
import ast
import pathlib
import sys

for value in sys.argv[1:]:
    path = pathlib.Path(value)
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    print("Python syntax PASS:", path)
PY

"$PYTHON" - <<'PY'
import sys
import torch
import pytorch_lightning
import tensorboard
print("Python:", sys.version.split()[0])
print("PyTorch:", torch.__version__)
print("PyTorch Lightning:", pytorch_lightning.__version__)
print("CUDA available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))
PY

mkdir -p "$ROOT/build"
printf 'COMP=%s\nCOMPILER=%s\n' "$COMP" "$COMPILER" > "$ROOT/build/orthodox-nnue-compiler.txt"

clone_pinned() {
  local url="$1" dir="$2" head="$3"
  if [[ ! -d "$dir/.git" ]]; then
    if [[ -e "$dir" ]]; then
      echo "Refusing to clone into a non-git directory: $dir" >&2
      exit 1
    fi
    mkdir -p "$(dirname "$dir")"
    git clone "$url" "$dir"
  fi
  git -C "$dir" fetch --quiet origin
  git -C "$dir" reset --hard "$head"
  git -C "$dir" checkout --detach "$head"
  local actual
  actual="$(git -C "$dir" rev-parse HEAD)"
  [[ "$actual" == "$head" ]] || {
    echo "Pinned checkout mismatch: $dir ($actual != $head)" >&2
    exit 1
  }
}

echo "[1/5] Clone isolated upstream generator and trainer checkouts"
clone_pinned https://github.com/fairy-stockfish/variant-nnue-tools.git "$TOOLS_DIR" "$TOOLS_HEAD"
clone_pinned https://github.com/fairy-stockfish/variant-nnue-pytorch.git "$TRAINER_DIR" "$TRAINER_HEAD"

echo "[2/5] Build an unmodified orthodox-chess data generator"
make -C "$TOOLS_DIR/src" clean
make -C "$TOOLS_DIR/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" largeboards=no largedata=no build
TOOLS_BIN="$TOOLS_DIR/src/stockfish"
[[ -x "$TOOLS_BIN" ]] || {
  echo "Orthodox Fairy-Stockfish generator binary missing: $TOOLS_BIN" >&2
  exit 1
}

echo "[3/5] Generate and assert the standard chess trainer schema"
(
  cd "$ROOT"
  {
    echo "uci"
    echo "setoption name UCI_Variant value chess"
    echo "trainer_config chess $TRAINER_DIR"
    echo "quit"
  } | "$TOOLS_BIN" 2>&1 | tee "$ROOT/build/orthodox-nnue-trainer-config.log"
)

VARIANT_H="$TRAINER_DIR/variant.h"
VARIANT_PY="$TRAINER_DIR/variant.py"
for expected in \
  '#define FILES 8' \
  '#define RANKS 8' \
  '#define PIECE_TYPES 6' \
  '#define PIECE_COUNT 32' \
  '#define POCKETS false' \
  '#define KING_SQUARES 64' \
  '#define HAS_KING 1' \
  '#define DATA_SIZE 512'; do
  grep -Fqx "$expected" "$VARIANT_H" || {
    echo "Unexpected orthodox trainer schema: missing '$expected' in $VARIANT_H" >&2
    cat "$VARIANT_H" >&2
    exit 1
  }
done
grep -Fqx 'PIECE_TYPES = 6' "$VARIANT_PY" || {
  echo "variant.py does not describe exactly six orthodox piece types." >&2
  exit 1
}
grep -Fqx 'USE_POCKETS = False' "$VARIANT_PY" || {
  echo "Orthodox chess trainer unexpectedly enables pockets." >&2
  exit 1
}

echo "[4/5] Build the pinned trainer DataLoader against the six-type schema"
(
  cd "$TRAINER_DIR"
  rm -rf build
  CXX="$COMPILER" sh compile_data_loader.bat
)

echo "[5/5] Record isolated orthodox setup provenance"
{
  echo "variant=chess"
  echo "board=8x8"
  echo "piece_types=6"
  echo "piece_count_max=32"
  echo "data_size_bits=512"
  echo "nnue_tools_commit=$(git -C "$TOOLS_DIR" rev-parse HEAD)"
  echo "nnue_trainer_commit=$(git -C "$TRAINER_DIR" rev-parse HEAD)"
  echo "variant_h_sha256=$(sha256sum "$VARIANT_H" | awk '{print $1}')"
  echo "variant_py_sha256=$(sha256sum "$VARIANT_PY" | awk '{print $1}')"
  echo "compiler=$COMPILER"
  echo "python=$("$PYTHON" --version 2>&1)"
  echo "torch=$("$PYTHON" -c 'import torch; print(torch.__version__)')"
  echo "cuda_available=$("$PYTHON" -c 'import torch; print(torch.cuda.is_available())')"
} > "$ROOT/build/orthodox-nnue-setup-manifest.txt"

echo
echo "Orthodox Fairy-Stockfish NNUE setup passed."
echo "Generator: $TOOLS_BIN"
echo "Trainer:   $TRAINER_DIR"
echo "Python:    $PYTHON"
echo "The M1 generator, trainer schema, and variant configuration were not modified."
