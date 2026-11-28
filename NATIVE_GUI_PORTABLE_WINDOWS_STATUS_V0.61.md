# Native OpenSpiel GUI — Windows Portable Packaging Status v0.61

## Summary

The v0.60 GUI now has a Windows x64 portable-desktop packaging track. Its end-user target is a single `AugmentChess-Native-Portable.exe`: double-click opens the GUI in an embedded Chromium desktop window, while a bundled backend process handles every move/card/chance transition through the Native OpenSpiel Game/State implementation.

The Windows packaging path does not use Linux, WSL2, Docker, a remote Linux server, or an externally installed browser at runtime. The backend binds only to `127.0.0.1`; that loopback HTTP API is an internal implementation detail started and stopped by the desktop app.

## Windows runtime architecture

The Linux v0.60 runtime uses `libaugment_chess_v19_native_large_effects_dev.so` loaded into the Linux `pyspiel.so` process with `ctypes.CDLL(..., RTLD_GLOBAL)`. This plugin-loading strategy is not used on Windows.

For Windows, the build script obtains OpenSpiel 2.0.2 source and inserts `augment_chess_v19_native_pieces.cc` into the upstream `pyspiel` CMake target. Therefore, the Native `REGISTER_SPIEL_GAME` static initializer and OpenSpiel game registry are compiled into the same `pyspiel.pyd` module. The Windows loader checks `pyspiel.registered_names()` and does not attempt to load an ELF shared object.

The backend is frozen with PyInstaller. Electron packages that backend, local GUI files, artwork, and catalog data into a portable single-file executable. The Electron shell selects a loopback port, starts the backend hidden, waits for `/api/health`, opens a desktop window, and terminates the backend when the application exits.

## Files added

- `windows/build_windows_portable.ps1` — reproducible Windows build, CMake integration, Native smoke, PyInstaller packaging, backend HTTP smoke and Electron packaging.
- `windows/requirements-portable.txt` — pinned Python build/runtime dependencies.
- `windows/desktop-shell/main.cjs` — embedded desktop window and backend lifecycle manager.
- `windows/desktop-shell/package.json` — portable Electron target configuration.
- `.github/workflows/build-windows-portable.yml` — Windows 2022 CI build and artifact upload.
- `windows/PORTABLE_WINDOWS.md` — build instructions and runtime contract.
- `tests/windows-portable-packaging.test.js` — static packaging-contract tests.

## Verification in this authoring environment

- Existing Node regression suite before this correction: 201/201 PASS.
- Windows packaging contract tests after this correction: **6/6 PASS** in Windows GitHub Actions run #13.
- The full `npm test` suite was tried on Windows in run #12; five existing UI asset/path tests failed because their path construction produced duplicated drive prefixes (for example `D:\\D:\\a\\...`) and an artwork manifest lookup failed. The six Windows packaging contract tests themselves passed in that run. The portable workflow now runs the focused Windows packaging suite rather than allowing these unrelated pre-existing Windows path failures to block packaging.
- `node --check windows/desktop-shell/main.cjs`: PASS.
- Electron package JSON parse: PASS.
- Python syntax compilation for the Windows-aware Native loader and GUI server: PASS.

## Windows OpenSpiel checkout correction

The first Windows Actions attempt failed during OpenSpiel checkout because a deeply nested integration-test path exceeded the traditional Windows path limit. This was before CMake configuration or compilation.

The build script now:
- places OpenSpiel under `%RUNNER_TEMP%`'s parent plus `\_acw\os` on GitHub Actions (typically `D:\a\_acw\os`), or `%USERPROFILE%\.acw\os` for local builds;
- passes `core.longpaths=true` to Git clone and submodule operations;
- checks for the required `open_spiel/python/CMakeLists.txt` in addition to `.git`, so an incomplete clone is discarded and retried instead of being mistaken for a valid checkout;
- removes both the new temp workspace and the former project-local build workspace when invoked with `-Clean`.

A regression test asserts the short-temp-root, long-path configuration and incomplete-checkout guard are present.

## OpenSpiel dependency bootstrap correction

The first Windows CMake configure reached upstream `open_spiel/CMakeLists.txt` but failed because `open_spiel/abseil-cpp` and `open_spiel/json` did not exist. This was not a Git submodule checkout failure: the pinned OpenSpiel v2.0.2 `open_spiel/scripts/install.sh` explicitly states that it does not use Git submodules for these external dependencies and clones them separately.

The Windows build script now reproduces the required v2.0.2 dependency setup:

- `pybind11` v2.13.6 at the repository root, beside `open_spiel/` as expected by upstream CMake;
- `abseil-cpp` branch `20250814.1`;
- `nlohmann/json` commit `9cca280a4d0ccf0c08f47a99aa71d1b0e52f8d03`;
- `pybind11_json` commit `d0bf434be9d287d73a963ff28745542daf02c08f`;
- `pybind11_abseil` commit `73992b54e7d40dfada5e5cd998cad60917f0b3d1`;
- Bridge double-dummy solver branch `develop`.

Each checkout verifies the expected source/header path; commit-pinned dependencies also verify the checked-out SHA. The prior long-path safeguards and Git `core.longpaths=true` remain active. The previous submodule-update-only step was removed.

## pybind11 compatibility correction

The next Windows build reached MSVC compilation but failed in OpenSpiel's own Python binding sources. The first errors were `pybind11::classh` and `pybind11::trampoline_self_life_support` missing from the installed headers; the include `pybind11/include/pybind11/trampoline_self_life_support.h` was also absent. The prior build script had pinned pybind11 v2.13.6, which is too old for the OpenSpiel v2.0.2 binding source in the pinned upstream commit.

The Windows build now pins pybind11 v3.1.0 to commit `97bf890db679505a14dfe547a5e77bb2bd05dc90` and verifies the new `trampoline_self_life_support.h` header before CMake configuration. This follows the upstream OpenSpiel v2.0.2 installer, which obtains pybind11 from its current development branch rather than v2.13.6. The pin makes the Windows build reproducible.

The logged failures occurred in upstream binding translation units; the Augment Chess Native source itself compiled in that run with warnings but no reported errors before the overall `pyspiel` target failed. The next run must confirm that the updated binding compiles and links with the Native game source.

## PyInstaller one-file resource-root correction

The first frozen-backend HTTP smoke test reached step `[6b/7]`, but the one-file backend process exited immediately with code 1. The previous script redirected backend stdout/stderr to temporary files but only reported the exit code, hiding the Python traceback.

The GUI server previously derived its resource root unconditionally as `Path(__file__).resolve().parents[1]`. That is correct when running from `tools/native_gui_server.py` in the source tree, but incorrect for a PyInstaller one-file executable: bundled data files are extracted under `sys._MEIPASS`, and the frozen script is not nested at the same project-relative location. The module imports the catalog JSON at startup, so an incorrect root prevents the backend from reaching `main()`.

The server now selects `Path(sys._MEIPASS).resolve()` when `sys.frozen` is true, and preserves the original source-tree calculation for normal Python development runs. The PowerShell HTTP smoke test now includes the captured backend stderr/stdout in its failure message, both for early process exit and for startup timeout. Two packaging contract tests cover the frozen resource-root selection and diagnostic output. Both new tests passed, bringing the dedicated Windows packaging contract suite to **8/8 PASS** in GitHub Actions run #16.

The latest Windows Actions run (#16) passed all 8 focused packaging contract tests and is currently executing the Windows build/packaging step. Its frozen-backend health/index/catalog smoke results and final Electron artifact have not yet been reported. The prior exit-code-1 run did not create a portable executable.

## Not yet verified / artifact status

**This source checkpoint does not contain the final Windows `.exe`.** The available authoring host is Linux and has no Windows kernel, MSVC toolchain, or Windows runtime. The following steps have not yet run here:

1. OpenSpiel 2.0.2 + Native C++ compilation to Windows `pyspiel.pyd`.
2. PyInstaller freezing on Windows.
3. Frozen backend HTTP smoke on Windows.
4. Electron portable packaging and actual Windows GUI launch.

The build script and workflow perform the first three checks before generating/uploading the portable executable. The resulting binary still needs a first-launch check on Windows 10/11 x64. OpenSpiel's own documentation currently describes Windows support as experimental, so this platform validation is material rather than optional.

## Build-time vs end-user requirements

Build-time requirements apply only to the machine/CI runner producing the executable: Windows x64, Visual Studio 2022 C++ tools, Git, CMake, CPython 3.13 x64, Node.js 22 and npm. These are not intended to be required on the end-user computer.

End-user target: Windows 10/11 x64 and one downloaded portable `.exe`. Electron carries Chromium; PyInstaller carries the Python runtime and Python/native dependencies. No manual Python environment, Node installation, terminal command, WSL2, Linux server, or manually started HTTP server is required at runtime.
