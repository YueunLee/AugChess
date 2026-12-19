#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/vendor/variant-nnue-pytorch}"
PYTHON="${PYTHON:-python3}"
REQUIREMENTS="${NNUE_REQUIREMENTS:-requirements.txt}"
ENV_DIR="${NNUE_ENV_DIR:-$TRAINER_DIR/env}"

[[ -d "$TRAINER_DIR" ]] || {
  echo "Staged vendored trainer not found. Run bash scripts/setup_stage0_nnue.sh first." >&2
  exit 1
}
[[ -f "$TRAINER_DIR/$REQUIREMENTS" ]] || {
  echo "Requirements file not found: $TRAINER_DIR/$REQUIREMENTS" >&2
  exit 1
}
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python not found: $PYTHON" >&2; exit 1; }
"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 9):
    raise SystemExit("Python 3.9 or newer is required.")
if sys.version_info >= (3, 14):
    raise SystemExit("The pinned CUDA wheels do not currently target Python 3.14+. Use Python 3.9–3.13.")
print("Python:", sys.version.split()[0])
PY

"$PYTHON" -m venv "$ENV_DIR"
# shellcheck disable=SC1091
source "$ENV_DIR/bin/activate"
python -m pip install --upgrade pip
pip install -r "$TRAINER_DIR/$REQUIREMENTS"

# The fast C++ DataLoader is compiled by setup_stage0_nnue.sh. This script only
# installs the CUDA-enabled Python environment and verifies the selected GPU.

mkdir -p "$ROOT/build"
pip freeze > "$ROOT/build/stage0-python-freeze.txt"
{
  echo "python=$(python --version 2>&1)"
  echo "torch=$(python -c 'import torch; print(torch.__version__)')"
  if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
  else
    echo "nvidia-smi=unavailable"
  fi
} > "$ROOT/build/stage0-gpu-environment.txt"

python - <<'PY' | tee "$ROOT/build/stage0-cuda-check.txt"
import torch
print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
if not torch.cuda.is_available():
    raise SystemExit("CUDA is not available. Resolve the NVIDIA driver/PyTorch wheel combination before training.")
print("GPU:", torch.cuda.get_device_name(0))
PY

echo "Stage 0 NNUE Python/CUDA environment is ready: $ENV_DIR"
echo "Frozen Python package list: $ROOT/build/stage0-python-freeze.txt"
