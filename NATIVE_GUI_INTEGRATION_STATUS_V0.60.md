# Native GUI Integration Status — v0.60

**Base engine:** v0.59 / Task61.  
**Scope:** Native OpenSpiel GUI and source-editor workflow integration; no card-rule implementation task was started.

## Result

The project default page now launches an offline local GUI backed by the Native C++ OpenSpiel `Game` / `State`. The supplied `AugmentChess_Local` editor interaction and local piece/card assets were used as the UI reference. The original V19 JavaScript page remains in `v19-reference.html`; it is not the gameplay backend of the default page.

The GUI path is:

`board editor setup -> editor_to_native() -> FEN + authority_state -> Native Game.new_initial_state() -> InformationStateString(viewer) -> legal_actions()/child(action)`.

Undo stores/restores cloned Native states. Chance outcomes are read from `State.chance_outcomes()`. The weighted random control samples according to those returned probabilities.

## Main implementation

- Replaced the default `index.html` gameplay page with the Native GUI.
- Added `src/native-app.js` for Native session rendering, normal/special-piece move selection, card actions, chance actions, inventory, undo, board flip and diagnostics.
- Added the Native-compatible board editor adapter in `src/native-board-editor.js` while preserving the original V19 board editor and source page.
- Added `tools/native_gui_server.py`, a localhost-only HTTP server that converts editor setup into Native FEN/authority state and delegates game transitions to the C++ OpenSpiel plugin.
- Added a first-run launcher that creates the offline Native environment and builds the plugin when it is not present.
- Kept piece/card artwork local. Added full-footprint 2x2/3x3 rendering for large pieces and maps clicks on non-storage footprint cells to the corresponding Native piece identity.
- Extended action-string recognition so special-piece UCI labels such as `c6a6:big-rook` remain board moves rather than being misclassified as card actions.
- Added a focused test command: `npm run test:native-gui`.

## Supported initial-state translation

- NORMAL 8x8 board, one white King and one black King.
- Current Native editor palette (76 piece types), including large pieces and a neutral Monster piece.
- Supported per-piece effects/attributes that have an explicit Native mapping.
- White/black selectable card inventories, excluding disabled, RULE and six AI-excluded cards.
- Neutral Monster installation.
- One FEN-representable en-passant target.

Unsupported rules, objects, piece types or effects are rejected with an error rather than silently ignored.

## Card catalogue shown by the editor

The adapter currently exposes 241 enabled, non-RULE, AI-eligible cards: 146 ACTIVE and 95 PASSIVE. This is the playable GUI card inventory count from the pinned catalog. It must not be conflated with the 171 enabled AI-eligible ACTIVE Native handler registry count in the v0.59 implementation report.

## Verification

- `tools/test_native_gui.sh`: **9/9 PASS**.
- `npm test`: **198/198 PASS**.
- Python byte-compilation and JavaScript syntax checks: PASS.
- Server smoke check: `/api/health`, `/`, `/src/native-app.js` and `/src/native-board-editor.js` served successfully.
- Clang 17 / C++20 Native plugin was already built in the working environment; the packaged launcher rebuilds it when the shared library is absent.

A Chromium headless attempt did not render even a trivial `data:` page in the execution environment, so no screenshot-based browser visual check is claimed. The server/API and automated checks above passed.

## Not changed / next stage

No Task62 source audit, V19 differential expansion, Information State audit, Perfect Recall validation or CFR/MCCFR/Deep CFR training was performed as part of v0.60. The underlying v0.59 rule implementation remains the gameplay source of truth for this GUI.

See [`NATIVE_GUI_GUIDE.md`](NATIVE_GUI_GUIDE.md) for startup steps, usage and limitations.
