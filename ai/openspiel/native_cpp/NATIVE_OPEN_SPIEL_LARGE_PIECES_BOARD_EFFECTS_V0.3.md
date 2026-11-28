# Native OpenSpiel Large Pieces, Fracture Lifecycle, and Board Blockers — v0.3

## Source baseline

- Source file: `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- This port is pinned to the newly uploaded `AugmentChess_Local.zip` engine.
- The older Revision 100 JavaScript engine has a different SHA and is not substituted for this baseline.
- The original project-wide JavaScript test suite was not run, as requested. Only targeted V19-oracle tests and native regression tests for already ported slices were executed.

## Plugin and runtime boundary

The development plugin is registered as:

`augment_chess_v19_native_large_effects_dev`

Implementation:

- `augment_chess_v19_native_pieces.cc`
- `native_state_schema_v1.h`

The runtime action enumerator, state clone, information/observation features, and transitions execute inside the OpenSpiel C++ plugin. This plugin does not call Node.js or the original V19 engine at runtime. Node is used only by the explicit source-oracle generator during offline targeted verification.

The plugin remains a deterministic, perfect-information development subgame. This declaration is not valid for the full Augment Chess card/chance/private-information game.

## v0.3 implementation

### Canonical Big Rook / Big Bishop body state

- A large piece has a geometric `largeAnchor` and a 2x2 footprint.
- The board identity is stored on `largeStorageCell`; this storage square can differ from the geometric anchor after fracture.
- `largeFootprint` lists the surviving body cells.
- `largeMissingCells` supports at most one missing body cell in a playable state.
- The first distinct body-cell loss fractures the piece and relocates its stored identity to the first surviving cell.
- A second distinct body-cell loss defeats and removes the complete large-piece identity.
- HP/maxHP legacy layouts are rejected; this implementation uses the source's canonical cell-fracture representation.
- State validation rejects out-of-board footprints, inconsistent anchors/storage offsets, overlap between large bodies, and ordinary pieces placed in virtual footprint cells.

### Large-piece movement and captures

- Big Rook uses orthogonal 2x2-footprint translation; Big Bishop uses diagonal translation.
- The complete landing footprint must fit on the board.
- Intermediate footprints are checked for occupied cells and blocking installations.
- Big Rook may capture at most two distinct piece/eligible-installation targets in one landing.
- Big Bishop may capture at most three.
- Capture limits count distinct target identities plus eligible scarecrow installation captures.
- Large-vs-large contact damages the intersected cells of a fractured target rather than always deleting its identity.
- Ordinary piece captures into a live Big Rook/Bishop footprint also damage exactly the contacted body cell. If the contacted square stores the target identity, the identity is relocated before the attacker is placed on that square.
- A second distinct contact removes the large target.

### Board blockers / static board-effect support

The current playable subgame supports only the following installation kinds:

- `wall`
- `scarecrow`
- `football`
- `monster`

Ordinary pieces cannot move onto these installations. Large-piece landing treats wall, football, monster, and an own scarecrow as blockers; an enemy or neutral scarecrow may be captured and removed, subject to the large-piece capture limit.

One global effect kind is supported:

- `collapse-state` with integer depth in `[0,4]`.

It marks the collapsed perimeter cells and prevents normal/large pieces from landing on those cells. This is a static effect-state interpretation only: the card/action process that applies or progresses collapse is not implemented.

Unknown installations, terrain, extra effects, statuses, pending triggers, action windows, and nonzero RNG cursor are rejected by the playable-state guard.

## Targeted verification

### V19 source oracle

The source-oracle generators create targeted editor-session snapshots using the uploaded V19 source:

- `generate_v19_large_piece_movement_oracle.mjs`: complete isolated legal-action sets for Big Rook and Big Bishop.
- `generate_v19_large_move_transition_oracle.mjs`: Big Rook `b3-b8` and its source transition metadata.
- `generate_v19_large_body_capture_oracle.mjs`: two ordinary-piece captures into a Big Bishop footprint.

The ordinary-capture source session also resolves unrelated random environment metadata; parity assertions intentionally compare the large-body movement/fracture fields, not those unported random side effects.

The targeted test checks:

- Ordinary rook contact with a non-storage footprint cell: the target survives with `largeMissingCells=[3]` and footprint `d4,e4,d3`.
- Ordinary rook contact with the current identity-storage cell: the target survives with `largeMissingCells=[0]`, storage moves to index 1 (`e4`), and the rook occupies `d4`.

The existing large-piece move oracle case `big_rook_base` is also checked: 12 source-required Big Rook targets match. An unobstructed Big Bishop geometry check requires the four diagonal directions and observed 8 legal destinations.

Four entries in the compact historical large-piece oracle snapshot were not used as complete-footprint parity cases because their board snapshots place ordinary pieces inside the canonical 2x2 live footprint. They require a separate source-state/profile interpretation before they can be treated as valid full-footprint fixtures.

### Native targeted cases

`test_native_large_effects.py` checks:

- Big Rook source movement target set.
- Big Rook move/identity/anchor update.
- Existing fracture metadata and storage relocation.
- Ordinary piece contact with non-storage body cell.
- Ordinary piece contact with identity-storage cell.
- Second ordinary contact defeating an already-fractured target.
- Large-vs-large partial body damage.
- Big Rook two-target and Big Bishop three-target capture limits.
- Second distinct large-body fracture defeating a target.
- Enemy/neutral scarecrow capture, own scarecrow blocking, and wall/football/monster blocking.
- Ordinary-mover installation blocking.
- `collapse-state` depth-1 perimeter restrictions.
- Fail-closed rejection of an unknown installation.

The following regressions were also rerun and passed:

- Base slice: 8 positions, 175 source-checked legal actions, 19 transition cases.
- Variant movement slice: 9 supplied fixture target-inclusion groups plus the synthetic Windmill, Herald, Princess, Protestant, and Assassin branches.

The supplied variant movement fixtures check required-target inclusion, not exhaustive legal-action equality for every variant type.

## Build and test

```bash
cd ai/openspiel/native_cpp
./build_native_large_effects_dev.sh
PYTHONPATH=. python test_native_large_effects.py
PYTHONPATH=. python test_native_variant_pieces.py
PYTHONPATH=. python test_native_v19_base.py
```

The original project's JavaScript test suite is intentionally not part of this command sequence.

## Explicit limitations / not yet ported

- Full Big Rook castling contract and every cross-rule interaction involving large pieces.
- All remaining variant-piece definitions and their full interaction matrix.
- Big Rook/Bishop interaction with all protections, ghost/stealth, portals, terrain, capture restrictions, and status-driven movement.
- Dynamic installation movement, ticking, destruction, and all board-object kinds.
- Effects other than static `collapse-state`, including application/progression/cleanup.
- Active/passive card action enumeration and execution (including retained eligible cards).
- The six AI-excluded cards remain excluded only from the future AI card pool/action space; the current native subgame does not execute any card inventory. Their original source definitions are preserved.
- Automatic triggers, action windows, response choices, secondary moves, and full terminal adjudication.
- Chance action enumeration, exact V19 RNG sampling/replay, and random side effects.
- Player-specific private observations, exact perfect recall, and hidden-information noninterference.
- Full restricted-profile differential parity and native-vs-bridge performance benchmark.

The playable-state guard rejects the unported contexts rather than silently treating them as ordinary chess.

## Readiness decision

v0.3 materially extends the native large-body and static board-blocking subgame, including ordinary-piece large-body fracture handling. It is **not** the full Augment Chess game and must not yet be used for full-game Deep CFR training. Continue with the remaining piece/effect/card/response/chance/information-state contracts, then require full restricted-profile source parity before training.
