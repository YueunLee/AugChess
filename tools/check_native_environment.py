#!/usr/bin/env python3
"""Preflight the bundled Native OpenSpiel build and test environment."""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import shutil
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("build", "tests"), default="tests")
    args = parser.parse_args()

    failures: list[str] = []
    warnings: list[str] = []
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version.split()[0]}")
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 13):
        failures.append("CPython 3.13.x is required by the bundled pyspiel wheel.")

    required_modules = {"pyspiel": "pyspiel", "NumPy": "numpy", "dm-tree": "tree",
                        "ml_collections wheel/module": "ml_collections"}
    for label, module in required_modules.items():
        try:
            spec = importlib.util.find_spec(module)
        except (ImportError, ValueError):
            spec = None
        if spec is None:
            failures.append(f"Missing Python module: {label} ({module}). Run tools/bootstrap_native_env.sh.")
        else:
            print(f"{label}: {spec.origin or 'available'}")

    try:
        import pyspiel  # type: ignore
        site = pathlib.Path(pyspiel.__file__).resolve().parent
        required_paths = {
            "pyspiel.so": site / "pyspiel.so",
            "OpenSpiel C++ headers": site / "open_spiel" / "spiel.h",
            "Abseil headers": site / "open_spiel" / "abseil-cpp",
            "nlohmann/json headers": site / "open_spiel" / "json" / "include",
        }
        for label, path in required_paths.items():
            if path.exists():
                print(f"{label}: {path}")
            else:
                failures.append(f"Missing {label}: {path}; reinstall the supplied open_spiel wheel.")
    except Exception as exc:  # import errors should be reported as actionable preflight failures
        failures.append(f"Cannot import pyspiel: {type(exc).__name__}: {exc}")

    compiler = shutil.which("clang++") or shutil.which("g++")
    if not compiler:
        failures.append("No C++ compiler found. Install clang++ 17+ or g++ with C++20 support.")
    else:
        probe = subprocess.run([compiler, "-std=c++20", "-x", "c++", "-fsyntax-only", "-"],
                               input="int main() { return 0; }\n", text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if probe.returncode:
            failures.append(f"C++ compiler does not accept -std=c++20: {compiler}\n{probe.stderr}")
        else:
            print(f"C++20 compiler: {compiler}")

    if args.mode == "tests":
        if importlib.util.find_spec("pytest") is None:
            failures.append("Missing pytest in this interpreter. Set TEST_PYTHON to a Python 3.13 interpreter with pytest installed.")
        else:
            import pytest  # type: ignore
            print(f"pytest: {pytest.__version__}")

    optional_modules = {"absl-py": "absl", "attrs": "attr", "SciPy": "scipy",
                        "PyYAML": "yaml", "wrapt": "wrapt"}
    # ml_collections is intentionally installed from its supplied wheel, but
    # its Python import additionally requires absl-py. The C++ build and
    # current transition test suites do not import it; report that gap rather
    # than treating a discoverable but non-importable module as a full stack.
    try:
        import ml_collections  # type: ignore  # noqa: F401
    except Exception as exc:
        warnings.append(f"ml_collections runtime import dependency ({type(exc).__name__}: {exc})")
    for package, module in optional_modules.items():
        if importlib.util.find_spec(module) is None:
            warnings.append(package)
    if warnings:
        print("WARNING: optional/full-training-stack packages not installed: " + ", ".join(warnings))
        print("These packages are not required by the packaged Native passive regression/build workflow.")

    if failures:
        print("\nNATIVE ENVIRONMENT: FAIL", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 2
    print("NATIVE ENVIRONMENT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
