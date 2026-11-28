# Native OpenSpiel GUI — v0.60

## Purpose

The default page (`index.html`) now provides an offline, local hot-seat GUI for the Native C++ OpenSpiel implementation. The board editor is adapted from the supplied `AugmentChess_Local` project. Its piece palette, board editing workflow, piece/effect controls, deck selection and setup export are retained where they can be represented by the current Native state schema.

The original V19 JavaScript GUI is retained as `v19-reference.html` for visual/reference inspection only. The default GUI does **not** invoke the V19 JavaScript gameplay engine. Setup conversion, initial-state construction, legal-action generation, action application, chance transitions and undo all run through the Native OpenSpiel `Game` / `State` implementation.

## Run

Supported build environment for the bundled Native plugin:

- Linux x86_64
- CPython 3.13.x with NumPy available to the base interpreter
- C++20 compiler (Clang 17 is the tested configuration; `g++` is a fallback)
- The included OpenSpiel 2.0.2, `dm-tree` 0.1.10 and `ml-collections` 1.1.0 wheels

Start from the project root:

```bash
npm run serve
```

Then open:

```text
http://127.0.0.1:8000
```

The first launch creates `.venv-native` from the selected CPython 3.13 interpreter, installs the supplied wheels offline and builds the C++ plugin if it is absent. NumPy is not in the supplied wheelhouse; it must be available to the selected base interpreter. To select that interpreter explicitly:

```bash
PYTHON_BASE=/path/to/python3.13-with-numpy npm run serve
```

The same server can be launched without npm:

```bash
PYTHON_BASE=/path/to/python3.13-with-numpy bash tools/serve_native_gui.sh 8000
```

The server binds to `127.0.0.1`, not to all network interfaces.

## GUI workflow

1. The page opens with the standard chess position, created by Native `Game.new_initial_state()`.
2. Select **보드 편집기** to open the adapted editor. It supports standard or empty-board setup, piece placement/removal, turn selection, supported piece attributes/effects, the supported neutral Monster installation, and white/black card decks.
3. The board must contain exactly one white King and one black King. Select **이 배치로 게임 시작** to convert the setup into a FEN plus Native authority-state schema and create a new Native session.
4. Select a piece on the board to see its Native legal moves. Click a highlighted destination to apply that move. The GUI recognizes both ordinary UCI strings (for example `e2e4`) and special-piece move labels carrying a type suffix (for example `c6a6:big-rook`).
5. Select an ACTIVE card in the current player's inventory, then click only the highlighted board squares to enter its target sequence. The panel shows the selected prefix, allows undoing the last target, and exposes an explicit finish action when the Native legal-action set says the selection is complete. Non-card auxiliary actions remain in **AVAILABLE ACTIONS**. Chance nodes display the outcomes and probabilities returned by `State.chance_outcomes()`; choose a specific outcome or use the probability-weighted random button.
6. **되돌리기** restores the previous Native state. **보드 뒤집기** rotates the board. **현재 상태 JSON** exports the current viewer-projected snapshot and action history.

The board is rendered from the current player's `InformationStateString(viewer)`, not from a global omniscient state. This is deliberate: information unavailable to the current player should not be exposed by the GUI. Large pieces are rendered over their Native 2x2 or 3x3 footprints; clicking any occupied footprint cell resolves to the single Native storage identity.

## Current GUI scope and limitations

The GUI intentionally fails closed when an editor setup cannot be represented by the current Native adapter.

- **Board/ruleset:** NORMAL, 8x8 only. Chaos, Grand and other board/rule variants are not exposed as playable Native GUI modes.
- **Kings:** exactly one white King and one black King are required.
- **Cards:** 241 currently enabled, non-RULE, AI-eligible cards are selectable in the editor: 146 ACTIVE and 95 PASSIVE. Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove remain excluded; Death Squad remains eligible. This 146-card selectable ACTIVE inventory is not the same metric as the Native source report's 171 enabled AI-eligible ACTIVE handler registry.
- **RULE cards/objects:** global RULE cards and unsupported RULE objects are rejected. The neutral Monster installation is the currently supported installation representation.
- **Piece types/effects:** only the Native adapter's explicitly mapped editor palette and effect set are offered. Unsupported types/effects are rejected rather than silently converted into decorative data.
- **En passant:** at most one FEN-representable en-passant target square can be supplied.
- **Export:** the JSON export from the in-game diagnostics is a viewer-projected snapshot and action log, not a restorable authoritative state. The editor's own setup export is the editable setup JSON.
- **Play mode:** local hot-seat only; there is no account, network multiplayer, matchmaking or AI opponent in this GUI task.

## Verification in v0.60

- Native GUI adapter integration tests: **9/9 PASS** (`npm run test:native-gui`).
- Node regression suite: **201/201 PASS** (`npm test`).
- Python syntax compilation and JavaScript `node --check`: PASS.
- HTTP smoke test: Native server health endpoint, default page, app module and editor module returned successfully.
- The adapter tests exercise all 76 entries in the Native editor piece palette, normal 20-move initial position, ordinary/special/promotion action decoding, `e2e4`, undo, schema-valid `ci1_` card identities, Bombardment global-effect creation, board target-sequence projections, ACTIVE/PASSIVE inventory, en passant, large 2x2/3x3 pieces, neutral Monster, catalog filtering, invalid setup rejection and HTTP session/action/undo.

The execution environment's Chromium headless process did not complete even a trivial `data:` page, so a browser screenshot/layout inspection was not completed in this run. The HTTP/API checks and automated tests above did complete. This is a verification limitation, not a claim that the GUI has been visually certified in a browser.

## Files of interest

- `index.html` — default Native GUI page
- `v19-reference.html` — original V19 GUI reference page
- `src/native-app.js` — Native GUI frontend and board/action rendering
- `src/native-board-editor.js` — adapted board editor
- `src/native-gui.css` — Native GUI layout and presentation
- `tools/native_gui_server.py` — local HTTP/API adapter and Native session manager
- `tools/serve_native_gui.sh` — startup/bootstrap/build script
- `tools/test_native_gui.sh` — focused Native GUI test runner
- `tools/test_native_gui.py` — Native GUI adapter integration tests

## Windows portable desktop build (v0.60 packaging track)

A Windows x64 portable desktop packaging pipeline is provided under `windows/`. Its target is a single `AugmentChess-Native-Portable.exe`; end users will not need Linux/WSL, Python, Node.js, a C++ compiler, or a manually started browser/server. The desktop executable embeds Electron/Chromium and starts the frozen Native backend against `127.0.0.1` internally.

The Windows build compiles the Native C++ game registration into the OpenSpiel `pyspiel.pyd` module itself. This is intentionally different from the Linux build, which dynamically loads a separate `.so` plugin.

Build instructions and the current platform-verification limitation are in `windows/PORTABLE_WINDOWS.md`. The current v0.60 source ZIP contains the Windows packaging pipeline, not a completed Windows executable; a Windows x64 build runner must compile and smoke-test the binary first.

## Current Windows packaging status

The v0.61 checkpoint adds a Windows portable packaging pipeline. The project ZIP contains the build scripts and Windows CI workflow, but not the final `.exe`; Windows C++ compilation and launch verification still need a Windows x64 runner. See `NATIVE_GUI_PORTABLE_WINDOWS_STATUS_V0.61.md` for the exact status.
