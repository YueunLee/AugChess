# Windows portable build correction — v0.61.1

## Failure observed

The Windows Actions run stopped in step `[2/7] Fetching the pinned OpenSpiel source and submodules`. Git cloned the repository object database but failed to checkout a deeply nested OpenSpiel integration-test path with `Filename too long` (exit code 128). CMake and the Native C++ build had not started.

## Changes

1. OpenSpiel is now checked out under a deliberately short root: `%RUNNER_TEMP%`'s parent plus `\_acw\os` on GitHub Actions (normally `D:\a\_acw\os`), and `%USERPROFILE%\.acw\os` for a local Windows build.
2. Git clone, submodule update, and the separate pybind11 clone explicitly use `core.longpaths=true`.
3. A checkout is considered valid only when both `.git` and `open_spiel/python/CMakeLists.txt` exist. An incomplete clone left by the earlier failed checkout is deleted and cloned again.
4. `-Clean` removes both the new short build directory and the previous project-local `.build-windows-portable` directory.
5. A regression test checks the short root, long-path setting, and incomplete-checkout recovery.

## Verification

- Windows packaging contract tests: 5/5 PASS.
- Full Node suite: 206/206 PASS.
- Actual Windows clone, CMake build, PyInstaller freeze, Electron packaging, and GUI launch: **not yet verified** in this Linux authoring environment.

## Next action

Run `Build Windows Portable GUI` again on the updated `main` branch. The corrected script should pass step `[2/7]` and continue to CMake configuration. Any later failure will be a separate Windows build issue and should be debugged from its first failing step.
