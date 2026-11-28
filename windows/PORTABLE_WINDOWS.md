# Augment Chess Native — Windows Portable Build

## Target user experience

The intended end-user deliverable is one file:

`AugmentChess-Native-Portable.exe`

On Windows 10/11 x64, double-clicking that file opens a native desktop window. The portable app starts the bundled Native backend as a hidden child process and displays the existing board editor/GUI in its embedded Chromium window. No Linux, WSL2, Docker, Python, Node.js, C++ compiler, terminal command, or separately managed web server is required on the end-user computer.

The backend binds only to `127.0.0.1` and is stopped when the desktop application exits. This is an internal loopback API, not a user-managed or network-accessible server.

## Important build architecture

The current Linux v0.60 build loads a separate ELF `.so` plugin into `pyspiel.so`. That loading model must not be copied directly to Windows. Windows portable builds compile `augment_chess_v19_native_pieces.cc` into OpenSpiel's `pyspiel.pyd` target, so the Native game's `REGISTER_SPIEL_GAME` initializer and OpenSpiel registry live in the same extension module.

The build then:

1. Builds OpenSpiel 2.0.2 and its Python binding for CPython 3.13 x64 with the Augment Chess source added to the `pyspiel` target.
2. Checks that `augment_chess_v19_native_large_effects_dev` is registered and that the standard initial state has 20 legal actions.
3. Packages the Python backend, `pyspiel.pyd`, GUI HTML/JS/CSS, images, and catalog data with PyInstaller.
4. Wraps the backend and GUI in an Electron portable Windows executable. Electron supplies its own Chromium runtime, so a separate browser/WebView2 installation is not needed.

## Build the portable executable

The build is intended to run on a Windows x64 build host with Visual Studio 2022 C++ build tools, Git, CMake, CPython 3.13 x64, Node.js 22, and npm. GitHub-hosted `windows-2022` runners provide the Windows C++ build environment.

From the repository root, run in PowerShell:

```powershell
./windows/build_windows_portable.ps1 -Clean
```

The script keeps OpenSpiel and intermediate build files under a deliberately short path to avoid Windows `MAX_PATH` failures. OpenSpiel v2.0.2 does not use Git submodules for its core external libraries; the build script reproduces the dependency checkout list from that release's `open_spiel/scripts/install.sh`:

- `%RUNNER_TEMP%`'s parent plus `\_acw\` on GitHub Actions (typically `D:\a\_acw\`)
- `%USERPROFILE%\.acw\` for local builds
- OpenSpiel source and intermediate CMake/PyInstaller files are placed under that short root
- `dist/backend/AugmentChessNativeBackend.exe` — frozen Python/Native backend
- `release/AugmentChess-Native-Portable.exe` — final portable desktop executable

The OpenSpiel and dependency clone/fetch commands explicitly enable Git for Windows `core.longpaths`. The script fetches `pybind11` **v3.1.0** beside `open_spiel/` (the location expected by upstream CMake), pinned to commit `97bf890db679505a14dfe547a5e77bb2bd05dc90`. This version is required by the OpenSpiel v2.0.2 binding sources, which use `pybind11::classh` and `trampoline_self_life_support`; pybind11 2.13.6 does not provide these APIs. The script also fetches `abseil-cpp`, `nlohmann/json`, `pybind11_json`, `pybind11_abseil`, and the Bridge double-dummy solver under their expected paths. Abseil and the JSON/pybind adapter dependencies are pinned to the versions/commits used by OpenSpiel v2.0.2. The script verifies required files and exact commit IDs instead of trusting the presence of `.git`; this detects and replaces partial checkouts. Use `-Clean` to remove both the new temporary workspace and the previous project-local `.build-windows-portable` directory.

Alternatively, place this project in a GitHub repository and run the **Build Windows Portable GUI** workflow. The workflow uploads `AugmentChess-Native-Windows-x64`, containing the portable executable.

## Current verification status

The source package includes the Windows build pipeline and Windows-specific game-registration path. It does **not** contain a built Windows executable yet. The C++/pybind11 build, PyInstaller freeze, Electron portable packaging, and final GUI smoke test must run on a Windows x64 runner; this Linux authoring environment cannot execute or certify that Windows binary. The workflow performs a native registration/initial-state smoke test before packaging.

OpenSpiel 2.0.2 documents Windows support and CPython 3.13 wheels, but describes Windows support as experimental. A successful CI package build is therefore not a substitute for testing the generated executable on the user's Windows computer.
