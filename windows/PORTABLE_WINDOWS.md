# Augment Chess Native — Windows Portable Build

## End-user target

The build produces `release/AugmentChess-Native-Portable.exe`.

On Windows 10/11 x64, double-clicking the executable opens the GUI in an embedded Chromium desktop window. The portable app starts its bundled Native backend as a hidden child process, binds it only to `127.0.0.1`, and stops it when the desktop application exits. The end-user machine does not need Python, Node.js, npm, CMake, Git, Visual Studio, WSL2, Docker, or a separately managed server.

## Build locally with PowerShell

GitHub Actions packaging has been withdrawn. Run the build on a local Windows x64 machine from the repository root.

Build-time requirements:

- Windows 10/11 x64.
- Visual Studio 2022 with the Desktop development with C++ / x64 C++ tools component.
- Git for Windows and CMake.
- CPython 3.13 x64.
- Node.js 22 x64 and npm.

Run in PowerShell:

```powershell
.\windows\build_windows_portable.ps1 -Clean
```

Or use the npm entry point:

```powershell
npm run build:windows:portable
```

The first run needs internet access to clone pinned OpenSpiel and dependency revisions and install the pinned Python/Electron packaging dependencies. The script uses `%USERPROFILE%\.acw\` as a short temporary build root and enables Git's `core.longpaths` to avoid Windows path-length failures. Use `-Clean` to remove the temporary build workspace before rebuilding.

## Build pipeline

1. Check Git, CMake, Visual Studio 2022 C++ tools, CPython 3.13, Node.js 22 and npm.
2. Install pinned Python packages from `windows/requirements-portable.txt`.
3. Fetch OpenSpiel v2.0.2 and its separately managed dependencies at pinned revisions.
4. Add `augment_chess_v19_native_pieces.cc` to OpenSpiel's `pyspiel` CMake target and build `pyspiel.pyd` for CPython 3.13 x64.
5. Check Native game registration and initial legal actions, then run Native GUI and movement-oracle regressions.
6. Freeze the Python backend with PyInstaller and smoke-test its health endpoint, GUI index, card catalog and a Bombardment transition.
7. Build the portable Electron executable.

Outputs:

- `dist/backend/AugmentChessNativeBackend.exe` — frozen Native Python backend.
- `release/AugmentChess-Native-Portable.exe` — final desktop executable.

## Manual verification

Run the focused packaging contract tests without building the executable:

```powershell
node --test tests/windows-portable-packaging.test.js
```

Run the maintained Node regression suite with `npm test`. A packaging-test pass does not certify the generated binary's runtime behavior; the final executable still needs a first-launch check on a real Windows 10/11 x64 machine.

## Build-time vs runtime requirements

Visual Studio, compiler, Git, CMake, Python and Node requirements apply only to the machine producing the executable. The end-user target is one portable `.exe`; Electron carries Chromium, and PyInstaller carries the Python/native backend dependencies. The internal API remains loopback-only.
