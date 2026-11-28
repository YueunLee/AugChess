#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VARIANT="${1:-cu128}"
PYTHON="${PYTHON_BASE:-python3.13}"
case "$VARIANT" in
  cu128) REQ="$ROOT/requirements-native-training-cu128-py313.txt" ;;
  cpu)   REQ="$ROOT/requirements-native-training-cpu-py313.txt" ;;
  *) echo "Usage: $0 [cu128|cpu]" >&2; exit 2 ;;
esac
"$PYTHON" - <<'PYVER'
import sys
if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 13):
    raise SystemExit("Training environment requires CPython 3.13.x")
PYVER
WHEELHOUSE="$ROOT/wheelhouse/native-training-cp313-linux-x86_64-$VARIANT"
BASE_WHEELHOUSE="$ROOT/wheelhouse/cp313-linux-x86_64"
VENV="${VENV_DIR:-$ROOT/.venv-training-$VARIANT}"
if [[ ! -d "$WHEELHOUSE" ]]; then
  echo "Training wheelhouse missing: $WHEELHOUSE" >&2
  echo "Run tools/download_native_training_wheelhouse.sh $VARIANT on a networked CPython 3.13 host, then supply the entire wheelhouse." >&2
  exit 2
fi
if ! command -v sha256sum >/dev/null 2>&1; then
  echo "sha256sum is required to verify the supplied wheelhouse." >&2
  exit 2
fi
if [[ ! -f "$WHEELHOUSE/SHA256SUMS" ]]; then
  echo "Missing $WHEELHOUSE/SHA256SUMS; supply the complete wheelhouse ZIP produced by the download script." >&2
  exit 2
fi
(cd "$WHEELHOUSE" && sha256sum --check SHA256SUMS)
(cd "$ROOT/wheelhouse" && sha256sum --check WHEELHOUSE_SHA256SUMS)
"$PYTHON" -m venv "$VENV"
"$VENV/bin/python" -m pip install --disable-pip-version-check --no-index \
  --find-links "$WHEELHOUSE" --find-links "$BASE_WHEELHOUSE" -r "$REQ"
"$VENV/bin/python" - <<'PY'
import sys, torch, pyspiel, open_spiel, numpy, scipy, ml_collections, tree
from open_spiel.python.pytorch import deep_cfr
print("Training environment import check: PASS")
print("Python:", sys.version.split()[0])
print("Torch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
print("pyspiel:", pyspiel.__file__)
print("Deep CFR:", deep_cfr.__file__)
print("NumPy:", numpy.__version__, "SciPy:", scipy.__version__)
print("ml_collections / dm-tree: PASS")
if torch.version.cuda and not torch.cuda.is_available():
    print("WARNING: CUDA Torch installed but no usable CUDA device/driver was detected.")
PY
echo "Training environment: $VENV"
echo "Activate with: source \"$VENV/bin/activate\""
