#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TRAINER_DIR="${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
PYTHON="${PYTHON:-python3}"
REQUIREMENTS="${NNUE_REQUIREMENTS:-requirements.txt}"
ENV_DIR="${NNUE_ENV_DIR:-$TRAINER_DIR/env}"

[[ -d "$TRAINER_DIR" ]] || {
  echo "Trainer checkout not found. Run bash scripts/setup_m1_nnue.sh first." >&2
  exit 1
}
[[ -f "$TRAINER_DIR/$REQUIREMENTS" ]] || {
  echo "Requirements file not found: $TRAINER_DIR/$REQUIREMENTS" >&2
  exit 1
}
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python not found: $PYTHON" >&2; exit 1; }

"$PYTHON" -m venv "$ENV_DIR"
# shellcheck disable=SC1091
source "$ENV_DIR/bin/activate"
python -m pip install --upgrade pip
pip install -r "$TRAINER_DIR/$REQUIREMENTS"

(
  cd "$TRAINER_DIR"
  sh compile_data_loader.bat
)

python - <<'PY'
import torch
print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
if not torch.cuda.is_available():
    raise SystemExit("CUDA is not available. Resolve the NVIDIA driver/PyTorch wheel combination before training.")
print("GPU:", torch.cuda.get_device_name(0))
PY

echo "M1 NNUE Python/CUDA environment is ready: $ENV_DIR"
