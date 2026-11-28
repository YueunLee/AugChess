# Native OpenSpiel offline environment bundle

This project contains the three wheel files supplied for the Native OpenSpiel
work. They are stored in `wheelhouse/cp313-linux-x86_64/` and are pinned by
`wheelhouse/WHEELHOUSE_SHA256SUMS`:

| Distribution | Version | Purpose |
|---|---:|---|
| `open_spiel` | 2.0.2 | `pyspiel` runtime and the matching OpenSpiel C++ headers/shared object |
| `dm-tree` | 0.1.10 | Required OpenSpiel Python dependency |
| `ml_collections` | 1.1.0 | OpenSpiel configuration dependency |

The bundled wheels target **Linux x86_64 and CPython 3.13**. They are installed
without contacting a package index. Other operating systems or Python ABIs
need a separately matching wheelhouse. NumPy is also required by the OpenSpiel
Python runtime and is not among the three uploaded wheels; it must already be
available to the base CPython environment (or be added as a matching wheel).

## Rebuild the environment

From the extracted project root:

```bash
python3.13 -m venv .venv-native
PYTHON_BASE=python3.13 VENV_DIR="$PWD/.venv-native" tools/bootstrap_native_env.sh
```

The bootstrap checks the wheel hashes, installs only from the included
wheelhouse (`pip --no-index --no-deps`), imports `pyspiel`, NumPy and `tree`,
and checks that the wheel includes `pyspiel.so`, `spiel.h`, Abseil headers and
JSON headers.

## Build and run the maintained Native regression set

A C++20 compiler (`clang++` preferred, or `g++`) is also required. The provided
three wheels do **not** contain a C++ compiler or the `pytest` runner. Use a
CPython 3.13 interpreter with **both pytest and NumPy available** as
`TEST_PYTHON`; the Native runtime itself is injected from `.venv-native` by
the runner. NumPy is not in the supplied wheels, so set `PYTHON_BASE` to a
base interpreter that already imports NumPy (and preferably pytest too):

```bash
TEST_PYTHON=/path/to/python3.13-with-pytest-and-numpy \
PYTHON_BASE=/path/to/python3.13-with-pytest-and-numpy \
tools/run_native_tests.sh
```

The runner will:

1. bootstrap the wheel-based runtime if it is missing;
2. run `tools/check_native_environment.py` and report missing requirements
   before compiling or starting tests;
3. build the Native shared library against the wheel-provided OpenSpiel headers;
4. run the Task38–Task47 passive regressions, the Task37 ACTIVE regression,
   and the direct-runner Knight-transform, grouped-piece, ACTIVE-transformation
   and Task31–Task35 smoke suites.

To run selected pytest targets after the same preflight and build, append their
paths, for example:

```bash
TEST_PYTHON=/path/to/python3.13-with-pytest-and-numpy tools/run_native_tests.sh \
  test_native_passive_acquisition_task47.py
```

## Scope and limitations

This bundle makes the supplied OpenSpiel runtime, matching headers, `dm-tree`
and `ml_collections` reproducibly available offline. It is **not** a complete
Python training-environment image: NumPy, pytest, a C++ toolchain, and
optional/full training-stack modules (for example SciPy, PyYAML, `attrs`,
`wrapt` and `absl-py`) are not included in the three supplied wheels. In particular, the
`ml_collections` wheel is stored and installed, but importing it also requires
`absl-py`; the preflight reports that dependency when absent. The preflight checks
for the required build/test dependencies and exits with actionable messages;
it does not silently skip tests when a required dependency is missing.

The source/catalog hashes and the Native implementation status are recorded
in the versioned Task report and archive manifest. Environment setup does not
replace card-level behavior validation or V19-vs-Native differential testing.
