#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VARIANT="${1:-cu128}"
PYTHON="${PYTHON_BASE:-python3.13}"
case "$VARIANT" in
  cu128) REQ="$ROOT/requirements-native-training-cu128-py313.txt"; TORCH_INDEX="https://download.pytorch.org/whl/cu128" ;;
  cpu)   REQ="$ROOT/requirements-native-training-cpu-py313.txt"; TORCH_INDEX="https://download.pytorch.org/whl/cpu" ;;
  *) echo "Usage: $0 [cu128|cpu]" >&2; exit 2 ;;
esac
"$PYTHON" - <<'PY'
import sys
if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 13):
    raise SystemExit("Wheelhouse target requires CPython 3.13.x")
print("Target:", sys.version.split()[0], sys.platform)
PY
DEST="$ROOT/wheelhouse/native-training-cp313-linux-x86_64-$VARIANT"
mkdir -p "$DEST"
"$PYTHON" -m pip download --disable-pip-version-check --only-binary=:all: \
  --dest "$DEST" --index-url "$TORCH_INDEX" \
  --extra-index-url https://pypi.org/simple -r "$REQ"
(cd "$DEST" && sha256sum ./*.whl > SHA256SUMS)
echo "Wheelhouse ready: $DEST"
echo "Archive the ENTIRE directory (all .whl files plus SHA256SUMS) and provide that ZIP."
