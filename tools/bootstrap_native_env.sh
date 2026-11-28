#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WHEELHOUSE="$ROOT/wheelhouse/cp313-linux-x86_64"
BASE_PYTHON="${PYTHON_BASE:-python3.13}"
VENV_DIR="${VENV_DIR:-$ROOT/.venv-native}"

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
  echo "Unsupported platform: bundled wheels require Linux x86_64." >&2
  exit 2
fi
if ! command -v "$BASE_PYTHON" >/dev/null 2>&1; then
  echo "CPython 3.13 was not found. Set PYTHON_BASE to a CPython 3.13 executable." >&2
  exit 2
fi
"$BASE_PYTHON" - <<'PY'
import sys
if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 13):
    raise SystemExit("Bundled wheels require CPython 3.13.x")
print(f"Base Python: {sys.version.split()[0]}")
PY

if [[ ! -d "$WHEELHOUSE" ]]; then
  echo "Bundled wheelhouse is missing: $WHEELHOUSE" >&2
  exit 2
fi
if command -v sha256sum >/dev/null 2>&1; then
  (cd "$ROOT/wheelhouse" && sha256sum --check WHEELHOUSE_SHA256SUMS)
fi
"$BASE_PYTHON" -m venv --system-site-packages "$VENV_DIR"
PYTHON="$VENV_DIR/bin/python"
"$PYTHON" -m pip install --disable-pip-version-check --no-index --no-deps \
  --find-links "$WHEELHOUSE" -r "$ROOT/requirements-native-offline.txt"
"$PYTHON" - <<'PY'
import importlib.util
import pathlib
import sys

missing_modules = [name for name in ("pyspiel", "numpy", "tree")
                   if importlib.util.find_spec(name) is None]
if missing_modules:
    details = ", ".join(missing_modules)
    raise SystemExit(
        "Required modules unavailable after offline wheel installation: " + details +
        ". The supplied wheelhouse includes pyspiel and dm-tree but not NumPy; "
        "provide NumPy in the base CPython 3.13 environment or add its matching wheel."
    )
import pyspiel
import numpy
import tree

site = pathlib.Path(pyspiel.__file__).resolve().parent
required = [site / "pyspiel.so", site / "open_spiel" / "spiel.h",
            site / "open_spiel" / "abseil-cpp", site / "open_spiel" / "json" / "include"]
missing_paths = [str(path) for path in required if not path.exists()]
if missing_paths:
    raise SystemExit("OpenSpiel native development files missing: " + ", ".join(missing_paths))
print("Native OpenSpiel offline environment: PASS")
print("Python:", sys.executable)
print("NumPy:", numpy.__version__)
print("dm-tree module:", tree.__file__)
print("pyspiel:", pyspiel.__file__)
print("OpenSpiel headers:", site / "open_spiel")

# The supplied wheel set is intentionally not represented as a complete
# transitive Python dependency closure. Report optional stack gaps without
# blocking the C++ extension build and focused Native smoke tests.
optional = {"absl-py": "absl", "attrs": "attr", "scipy": "scipy",
            "PyYAML": "yaml", "wrapt": "wrapt"}
missing = [package for package, module in optional.items()
           if importlib.util.find_spec(module) is None]
if missing:
    print("WARNING: transitive Python packages absent:", ", ".join(missing))
    print("The bundled wheels still support the verified Native C++ build; "
          "install these packages/wheels for a complete Python training stack.")
else:
    print("Transitive Python dependency probes: PASS")
PY

echo "Activate with: source \"$VENV_DIR/bin/activate\""
echo "Build with the same interpreter: cd \"$ROOT/ai/openspiel/native_cpp\" && PYTHON=\"$VENV_DIR/bin/python\" CXX=clang++ AUGCHESS_CXXFLAGS=-O0 ./build_native_large_effects_dev.sh"
