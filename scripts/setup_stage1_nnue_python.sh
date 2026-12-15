#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TRAINER_DIR="${NNUE_TRAINER_DIR:-${STAGE1_NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch-stage1}}"
PYTHON="${PYTHON:-python3}"
REQUIREMENTS="${NNUE_REQUIREMENTS:-requirements.txt}"
STAGE0_ENV="$ROOT/build/variant-nnue-pytorch/env"
if [[ -n "${STAGE1_NNUE_ENV_DIR:-}" ]]; then
  ENV_DIR="$STAGE1_NNUE_ENV_DIR"
elif [[ -x "$STAGE0_ENV/bin/python" ]]; then
  # Reuse the Stage 0 CUDA/PyTorch environment when present. The trainers and
  # C++ DataLoaders remain isolated; only generic Python packages are shared.
  ENV_DIR="$STAGE0_ENV"
else
  ENV_DIR="$TRAINER_DIR/env"
fi

[[ -d "$TRAINER_DIR" ]] || {
  echo "Stage 1 trainer checkout not found. Run bash scripts/setup_stage1_nnue.sh first." >&2
  exit 1
}
[[ -f "$TRAINER_DIR/$REQUIREMENTS" ]] || {
  echo "Trainer requirements not found: $TRAINER_DIR/$REQUIREMENTS" >&2
  exit 1
}
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python not found: $PYTHON" >&2; exit 1; }
"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 9) or sys.version_info >= (3, 14):
    raise SystemExit("Use Python 3.9–3.13 for the pinned NNUE training stack.")
print("Python:", sys.version.split()[0])
PY

if [[ ! -x "$ENV_DIR/bin/python" ]]; then
  mkdir -p "$(dirname "$ENV_DIR")"
  "$PYTHON" -m venv "$ENV_DIR"
fi
if [[ "$ENV_DIR" != "$TRAINER_DIR/env" ]]; then
  if [[ ! -e "$TRAINER_DIR/env" ]]; then
    ln -s "$ENV_DIR" "$TRAINER_DIR/env"
  elif [[ "$(readlink -f "$TRAINER_DIR/env")" != "$(readlink -f "$ENV_DIR")" ]]; then
    echo "A different Stage 1 trainer env already exists at $TRAINER_DIR/env." >&2
    echo "Set STAGE1_NNUE_ENV_DIR=$TRAINER_DIR/env or remove the stale env link." >&2
    exit 1
  fi
fi
# shellcheck disable=SC1091
source "$ENV_DIR/bin/activate"

if ! python - <<'PY' >/dev/null 2>&1
import torch, pytorch_lightning, numpy
PY
then
  python -m pip install --upgrade pip
  pip install -r "$TRAINER_DIR/$REQUIREMENTS"
fi

mkdir -p "$ROOT/build"
pip freeze > "$ROOT/build/stage1-python-freeze.txt"
{
  echo "python=$(python --version 2>&1)"
  echo "torch=$(python -c 'import torch; print(torch.__version__)')"
  echo "torch_cuda=$(python -c 'import torch; print(torch.version.cuda)')"
  if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
  else
    echo "nvidia-smi=unavailable"
  fi
} > "$ROOT/build/stage1-gpu-environment.txt"

python - <<'PY' | tee "$ROOT/build/stage1-cuda-check.txt"
import torch
print("PyTorch:", torch.__version__)
print("CUDA runtime:", torch.version.cuda)
print("CUDA available:", torch.cuda.is_available())
if not torch.cuda.is_available():
    raise SystemExit(
        "CUDA is unavailable. Stage 1 full training is configured for one GPU; "
        "resolve the NVIDIA driver/PyTorch wheel combination first."
    )
print("GPU:", torch.cuda.get_device_name(0))
print("GPU count:", torch.cuda.device_count())
PY

echo "Stage 1 NNUE Python/CUDA environment is ready: $ENV_DIR"
echo "Trainer checkout: $TRAINER_DIR"
