# Native OpenSpiel Variant Pieces and State Schema — v0.2 (Development Only)

## Source baseline

- Uploaded project source: `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- This work is pinned to the uploaded source, not the different V19 file contained in the older Revision 100 archive.
- The source JavaScript and its original tests were not modified. The original project-wide test suite was not run, at the user's request.

## Plugins

Two development plugins are retained side-by-side:

1. `augment_chess_v19_native_base_dev` — v0.1 base-board rules slice.
2. `augment_chess_v19_native_pieces_dev` — v0.2 extension with typed piece identity/state schema and selected variant movement rules.

Both are C++ OpenSpiel `Game`/`State` plugins loaded through `pyspiel`. Neither makes Node.js calls during action enumeration, state cloning, or transition.

## What v0.2 implements

### Typed state schema

`native_state_schema_v1.h` defines native typed representations for:

- stable piece identities, base type, type override, statuses, and attributes;
- per-player card inventory and draft state;
- board installations and terrain cells;
- global, per-color, per-piece, and timed effects;
- pending triggers and action windows;
- RNG metadata/cursor and visibility/endgame salts.

The importer accepts V19 Card Authority State V2, checks the board identity matrix against FEN occupancy and piece metadata, and stores these fields in the value-owned native `Position`. Ordinary C++ State cloning value-copies this schema.

**Important:** importing/storing these fields does not mean their game rules have been implemented. See the fail-closed contract below.

### Movement formulas present in the development plugin

The current geometric movement implementation contains branches for:

- base pawn, knight, bishop, rook, queen, king;
- unicorn (knight leap);
- assassin (knight-like moves plus line capture of an enemy king at the first occupied square);
- amazon (queen rays + knight leaps);
- chancellor (rook rays + knight leaps);
- archbishop (bishop rays + knight leaps);
- alfil (two-square diagonal leap);
- camel (3-by-1 leaper);
- eagle/alibaba (two-square diagonal and two-square orthogonal leaps);
- ferz/knightmaster (one-square diagonal leap);
- man/guard/reaper/octopus/recruiter (one-square king-neighbourhood leap);
- paladin (quiet knight leap);
- wizard (quiet one-square king-neighbourhood move);
- herald (quiet orthogonal destinations up to three squares, with occupied intermediate traversal controlled by `heraldJumpUnlocked`);
- princess (diagonal one-step movement when an allied non-regency queen exists, otherwise queen-ray movement);
- windmill (diagonal rays in bishop mode, orthogonal rays in rook mode);
- protestant (up to three diagonal steps, including occupied intermediate traversal, in the no-portal subgame).

These branches are not a declaration that every other V19 rule affecting those pieces is covered. Global effects, statuses, ghost transparency, capture restrictions, portals, large-piece geometry, and other rule overlays can change their behavior. Such contexts are currently rejected by the playable-state guard.

### Targeted checks performed

The v0.2 targeted test reads `src/data/variant-piece-movement-fixtures-v19.json`; it does not run the original project test suite.

Observed legal-target inclusion checks passed for:

- Amazon: 2 fixture targets;
- Chancellor: 2;
- Windmill: 7;
- Reformation/Protestant: 6;
- Princess: 1;
- Herald: 2;
- Queen Cavalry/Knight override: 4;
- Elephant Escape/Alfil: 2;
- Mongolian Gambit/Knight override: 4.

The movement fixture file explicitly identifies these as observed required targets, not necessarily exhaustive legal-action sets. Accordingly, these tests establish target inclusion only, not full action-set parity for each variant.

Additional synthetic branch checks passed for:

- Windmill bishop/rook mode changing legal movement;
- Herald jump locked/unlocked behavior;
- Princess's allied-queen-dependent movement branch;
- Protestant's three-square diagonal path in a no-portal state;
- Assassin's enemy-king line capture and first-occupant blocking.

The existing base plugin's targeted parity test also passed again: 8 positions, 175 legal actions, 19 transitions. This is a native targeted test, not the original JavaScript suite.

## Fail-closed playable-state contract

A critical guard was added so imported but unimplemented V19 state cannot silently behave as ordinary chess.

`legal_actions()`, `information_state_tensor()`, observation tensor generation, and transitions reject states containing any unported context, including:

- any card inventory;
- non-complete draft state;
- board installations or terrain;
- global/color/piece/timed effects;
- pending triggers or action windows;
- nonzero chance/RNG cursor;
- piece statuses or piece attributes other than the movement attributes currently handled (`moved`, `heraldJumpUnlocked`, `regencyHeir`, `windmillMode`).

This permits schema import/clone inspection while preventing the current movement-only plugin from being mistaken for a playable full-game engine. A state with the user's six excluded cards is not made playable by this plugin; card action and card lifecycle semantics are not implemented here.

## Action and tensor contract

- `num_distinct_actions = 2000`.
- Legal actions are sorted by UCI and exposed as state-local integer IDs `0..K-1`.
- More than 2,000 actions raises an explicit overflow error; no truncation is performed.
- `information_state_tensor_size = 18,959` float32 values in v0.2.
- Tensor has board piece/type/selected movement-attribute features, metadata, candidate count, and 2,000 slots of eight candidate features.
- The current plugin declares a deterministic, perfect-information, two-player zero-sum development subgame. It does **not** implement player-specific hidden observations or exact perfect-recall history for the full Augment Chess game.

## Explicitly not implemented

- Big Rook/Big Bishop multi-square footprints, HP/fracture, landing captures, and large-body movement.
- Full support of all 54 variant-piece behavior fixtures.
- Full card legal-action enumeration, card action execution, inventory lifecycle, and passive card effects.
- Board object/terrain movement and interactions.
- Effect stacking/ticking/cleanup, automatic triggers, pending responses, and response action windows.
- Portal movement/continuation, ghost/stealth transparency, special capture legality, and other cross-rule overlays.
- Chance action generation, exact source RNG sampling, and RNG-state transitions.
- Player-specific private information, information-state history, and hidden-information noninterference.
- Full restricted-profile game readiness and Deep CFR training qualification.

The six AI card exclusions remain policy constraints for the eventual full game: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, and `premove`. Their original definitions/gameplay are not deleted. Draft selection itself remains out of the AI's action space as requested.

## Build and targeted verification

```bash
ai/openspiel/native_cpp/build_native_dev.sh
ai/openspiel/native_cpp/build_native_pieces_dev.sh
python ai/openspiel/native_cpp/test_native_v19_base.py
python ai/openspiel/native_cpp/test_native_variant_pieces.py
```

The first script builds the v0.1 base plugin; the second builds v0.2. Shared objects are specific to the active Python/OpenSpiel ABI and platform and should be rebuilt elsewhere.

## Readiness decision

v0.2 is a verified development extension, **not** the full native Augment Chess engine. Do not connect `augment_chess_v19_native_pieces_dev` to full-game Deep CFR training until card actions, effects, triggers/responses, chance/RNG, private information, and full differential parity have been implemented and checked.
