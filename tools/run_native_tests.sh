#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NATIVE_DIR="$ROOT/ai/openspiel/native_cpp"
VENV_DIR="${VENV_DIR:-$ROOT/.venv-native}"
TEST_PYTHON="${TEST_PYTHON:-python3.13}"
PYTHON_BASE="${PYTHON_BASE:-$TEST_PYTHON}"
CXX="${CXX:-$(command -v clang++ || command -v g++ || true)}"
AUGCHESS_CXXFLAGS="${AUGCHESS_CXXFLAGS:--O0}"

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
  echo "The bundled native wheelhouse currently supports Linux x86_64 only." >&2
  exit 2
fi
if ! command -v "$TEST_PYTHON" >/dev/null 2>&1 && [[ ! -x "$TEST_PYTHON" ]]; then
  echo "TEST_PYTHON not found: $TEST_PYTHON" >&2
  echo "Set TEST_PYTHON to a CPython 3.13 executable with pytest installed." >&2
  exit 2
fi

# Recreate/install the packaged runtime only when it is absent or incomplete.
if [[ ! -x "$VENV_DIR/bin/python" ]] || ! "$VENV_DIR/bin/python" -c 'import pyspiel, numpy, tree' >/dev/null 2>&1; then
  PYTHON_BASE="$PYTHON_BASE" VENV_DIR="$VENV_DIR" bash "$ROOT/tools/bootstrap_native_env.sh"
fi

SITE="$($VENV_DIR/bin/python -c 'import pathlib, pyspiel; print(pathlib.Path(pyspiel.__file__).resolve().parent)')"
export PYTHONPATH="$SITE:$NATIVE_DIR${PYTHONPATH:+:$PYTHONPATH}"
export CXX
export AUGCHESS_CXXFLAGS

"$TEST_PYTHON" "$ROOT/tools/check_native_environment.py" --mode tests

# Compile from the same wheel-provided pyspiel headers and shared object.
(
  cd "$NATIVE_DIR"
  PYTHON="$VENV_DIR/bin/python" CXX="$CXX" AUGCHESS_CXXFLAGS="$AUGCHESS_CXXFLAGS" \
    bash ./build_native_large_effects_dev.sh
)

cd "$NATIVE_DIR"
if (($#)); then
  echo "Running requested pytest targets: $*"
  "$TEST_PYTHON" -m pytest -q "$@"
  exit $?
fi

PASSIVE_CORE_SUITES=(
  test_native_passive_acquisition_batch01.py
  test_native_passive_acquisition_batch02.py
  test_native_passive_acquisition_batch03.py
  test_native_passive_acquisition_batch04.py
  test_native_passive_acquisition_batch05.py
  test_native_passive_acquisition_batch06.py
)
PASSIVE_SOURCE_SUITES=(
  test_native_passive_acquisition_task46_source_contract.py
  test_native_passive_acquisition_task47.py
  test_native_passive_95_batch01.py
  test_native_passive_batch01.py
  test_native_passive_completeness_batch01.py
  test_native_passive_completeness_batch02.py
)
ACTIVE_BASE_SUITES=(test_native_active_cards_batch37.py)
ACTIVE_EARLY_SUITES=(
  test_native_active_cards_task48.py
  test_native_active_cards_task49.py
  test_native_active_cards_task50.py
  test_native_active_cards_task51.py
  test_native_active_cards_task52.py
)
ACTIVE_MIDDLE_SUITES=(
  test_native_active_cards_task53.py
  test_native_active_cards_task54.py
  test_native_active_cards_task55.py
  test_native_active_cards_task56.py
)
ACTIVE_RECENT_SUITES=(
  test_native_active_cards_task57.py
  test_native_active_cards_task58.py
  test_native_active_cards_task59.py
  test_native_active_cards_task60.py
  test_native_active_cards_task61.py
)
run_pytest_group() {
  local label="$1"
  shift
  echo "===== pytest Native regression: ${label} ($# modules) ====="
  "$TEST_PYTHON" -m pytest -q "$@"
  echo "===== pytest Native regression: ${label}: PASS ====="
}
# Keep PASSIVE suites and ACTIVE batches in separate pytest processes. Some
# historical ACTIVE modules accumulate interpreter/plugin state when run as a
# monolith; these bounded chunks complete deterministically while preserving
# full coverage. The passive legacy tests also retain return-value warnings.
run_pytest_group "PASSIVE acquisition" "${PASSIVE_CORE_SUITES[@]}"
run_pytest_group "PASSIVE source/completeness" "${PASSIVE_SOURCE_SUITES[@]}"
run_pytest_group "ACTIVE baseline batch37" "${ACTIVE_BASE_SUITES[@]}"
run_pytest_group "ACTIVE Task48-52" "${ACTIVE_EARLY_SUITES[@]}"
run_pytest_group "ACTIVE Task53-56" "${ACTIVE_MIDDLE_SUITES[@]}"
run_pytest_group "ACTIVE Task57-61" "${ACTIVE_RECENT_SUITES[@]}"
# These files are executable aggregate runners, not pytest fixtures. Running
# them via `pytest` incorrectly asks for nonexistent fixtures named `cards`.
for runner in \
  test_native_knight_transform_cards.py \
  test_native_grouped_piece_cards.py \
  test_native_active_transformations_completion.py \
  test_native_replay_v025.py \
  smoke_task31_evasion.py \
  smoke_task32_dynamic_movement.py \
  smoke_task33_resurrection_promotion.py \
  smoke_task34_multiposition.py \
  smoke_task35_chance_semantics.py; do
  echo "===== direct regression runner: $runner ====="
  "$TEST_PYTHON" "$runner"
done

echo "NATIVE BUILD + REGRESSION SUITES: PASS"
