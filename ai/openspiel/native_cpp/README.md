# Augment Chess V19 Native OpenSpiel Development Plugins

## Latest Native port revision

The current status record is v0.13, which closes 54 of the 60 source-implementation paths added in v0.11 and v0.12 and carries six known card gaps into `NATIVE-CARDS-20`. This is an implementation-only closeout: the v0.11/v0.12 changes have not been built or tested, and no V19 oracle or differential comparison was run. See `NATIVE_OPEN_SPIEL_CARD_IMPLEMENTATION_CLOSEOUT_V0.13.md` and `../NATIVE_OPEN_SPIEL_PORT_STATUS.md`. The source implementation remains a partial restricted subgame, not a full-game training environment.

---

The historical sections below describe the v0.1 base-board slice, not the full current card port. Current batch-by-batch status and carry-forward work are recorded in `NATIVE_OPEN_SPIEL_CARD_IMPLEMENTATION_CLOSEOUT_V0.13.md` and `../NATIVE_OPEN_SPIEL_PORT_STATUS.md`.

---

# Historical v0.1 Augment Chess V19 Native OpenSpiel Base Slice (Development Only)

## Status

This is the first source-parity slice of the native OpenSpiel port. It registers
`augment_chess_v19_native_base_dev` as a C++ OpenSpiel `Game`/`State` plugin.
It does **not** implement the complete Augment Chess card/effect game and is not
the final AI-training game.

## Source of truth

The uploaded source baseline is:

- `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- Base ruleset: `augment-base-no-cards-v2`

The Revision 100 archive contains a different `engine-v19-source.js` hash. Do
not mix its engine implementation into this port. The uploaded source file is
not modified by the native-port work.

## Implemented source semantics

This development game ports the source's no-card base-board movement subset:

- Standard pawn, knight, bishop, rook, queen, and king movement.
- Blocked sliding movement and own-piece destination rejection.
- Pawn double step and en passant.
- Four source-defined promotions: queen, rook, bishop, knight.
- Castling rights updates, rook movement, and the source's castling path attack checks.
- Immediate terminal result on direct king capture.
- `no_legal_move` loss after a legal move leaves the opponent without a geometric legal move.
- The source's non-orthodox check semantics: ordinary moves are **not** rejected merely
  because the moving side's king is attacked. King-safety attack checks are used for
  castling only.
- V19 halfmove/fullmove counters and local action IDs sorted by UCI descriptor.

The implementation follows `validatePromotion`, `castleDetails`, `pseudoLegalMove`,
`updateCastlingRights`, `tryAugmentBaseMove`, `hasAnyLegalMove$1`, and
`applyAugmentBaseMove` in the pinned JavaScript source (approximately lines
31583–31802; verify exact locations against the pinned SHA before editing).

## Explicitly unsupported (must fail closed in any future full-game adapter)

- All ACTIVE and PASSIVE cards, including retained Death Squad and other eligible cards.
- The six AI exclusions: Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup,
  Portal Gun, and Premove. This base-only game has no card inventory or acquisition
  path at all; the exclusion policy still has to be applied when card support is added.
- Special/augmented piece types, piece identity attributes, statuses, and transformations.
- Board effects, rule objects, terrain, global/color/piece effects, delayed effects,
  automatic triggers, pending action windows, responses, and secondary moves.
- Sampled chance, RNG state, and player-specific private observations.
- Card inventory lifecycle, opening/deck initialization, and draft mechanics.

Do not use this game name as a replacement for `limited_v2_high_branching_excluded`.
It is an isolated development subgame used to validate the C++ OpenSpiel ABI and
source parity for the base movement slice.

## Action and information-state contract

- `num_distinct_actions = 2000`.
- `legal_actions()` returns `0..K-1` for the current state's deterministically
  UCI-sorted legal move list. IDs are state-local, not global semantic IDs.
- More than 2,000 candidates raises an error; actions are never silently truncated.
- Information-state/observation tensor size: 12,847 float32 values.
- Tensor contains the 8x8 base-piece one-hot board, turn, castling rights,
  en-passant marker, counters, player perspective, terminal metadata, current
  candidate count, and six features per candidate in the same order as local IDs.
- This is a perfect-information subgame. It is not a valid encoding of the full
  Augment Chess information state with private card effects.

V19's base movement source does not impose fifty/seventy-five-move or repetition
termination in `applyAugmentBaseMove`; it increments `halfmoveClock` and only
finishes on king capture or no legal moves. Consequently cycles are possible.
The OpenSpiel metadata returns `INT_MAX` as the representable length ceiling and
does not introduce a new draw or truncation rule. Finite-game CFR training still
needs an explicit policy for this unbounded-horizon issue; do not silently add a
move limit and call it V19-equivalent.

## Build and test

Requires OpenSpiel 2.0.2 installed in the active Python environment, its C++
headers included with the wheel, a C++17 compiler, and Python `pyspiel`.

```bash
ai/openspiel/native_cpp/build_native_dev.sh
python ai/openspiel/native_cpp/test_native_v19_base.py
npm test
```

The build script links the plugin to the active environment's `pyspiel.so` and
writes `libaugment_chess_v19_native_base_dev.so`. The shared library is specific
to that Python/OpenSpiel ABI and platform; rebuild it in each target environment.

The two oracle-generation scripts use Node.js only when producing differential
test fixtures from the pinned original source. The C++ game plugin itself has no
Node.js runtime dependency.

Latest recorded differential test result: 8 source positions / 175 legal actions
and 19 source transitions passed, including king capture, promotion-rank king
capture, and no-legal-move terminal metadata. This remains base-subgame coverage,
not full Augment Chess card/effect parity.

```bash
node ai/openspiel/native_cpp/generate_v19_oracle.mjs
node ai/openspiel/native_cpp/generate_v19_transition_oracle.mjs
```

The parity test loads the compiled C++ game directly through `ctypes` and
`pyspiel`; it does not launch Node.js during game traversal or state transition.
