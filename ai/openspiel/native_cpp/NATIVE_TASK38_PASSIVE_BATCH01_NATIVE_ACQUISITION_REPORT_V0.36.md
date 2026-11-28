# Task38 Rework — Native-owned PASSIVE Acquisition Effects (v0.36)

Date: 2026-11-26  
Base checkpoint: v0.35 / Task38 PASSIVE batch 01  
Pinned V19 source: `src/engine-v19-source.js`  
Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Supported catalog hashes: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY` and `RwuA-UM13lt5Yq69JE_JrNx7I7odMTY0acAYKUYX_4k`.

## 1. Scope and architecture change

This task reworks the first ten enabled PASSIVE cards from Task38:

`antichess`, `apprentice-knights`, `assembly`, `backward-knight`, `barrier`, `berserker`, `big-bishop`, `big-rook`, `bina-mate`, and `brutus`.

The v0.35 implementation depended on a post-acquisition V19 `authority_state_json` for several ON_ACQUIRE outcomes. That meant Native received already-transformed pieces or an already-selected Rook. This rework moves the direct-acquisition effects into Native.

The Native input boundary is now the authoritative **pre-acquisition board state plus APPLIED card inventory**. Native determines and applies the direct acquisition effect itself. The V19 post-acquisition transformed board or resolved Rook identity is no longer required for these direct paths. The authoritative base state and inventory still enter through the existing authority-state interface.

Card drafting is deliberately **not** added to the AI action space. Where V19 chooses a Rook randomly, Native exposes the eligible targets through a uniform OpenSpiel chance transition. The project's previously established RNG policy remains: reproduce correct candidate support, conditional chance order and outcome semantics, but do not attempt identical V19 PRNG seed/word-stream reproduction.

## 2. Native-owned acquisition behavior

| Card | Native acquisition behavior in v0.36 |
|---|---|
| Antichess | Creates the initial color progress effect from the APPLIED inventory when it is absent; initializes count and last-enemy-ply state without importing a V19-created effect snapshot. |
| Apprentice Knights | Converts the acquiring side's Pawns on the two outer files into Squires and marks them moved, using the supported V19 balance/catalog profile. |
| Assembly | Activates the acquiring color's Assembly progress effect from inventory. Its later Rook-captures-Bishop conversion remains in the gameplay transition path. |
| Backward Knight | No separate ON_ACQUIRE board mutation; its gameplay movement/turn-retention hook remains Native. |
| Barrier | Builds the eligible own-Rook candidate set and resolves selection through a uniform Native chance transition; transforms the selected identity and applies V19 Barrier-state normalization across existing Barrier pieces. |
| Berserker | Builds the eligible own-Rook candidate set and resolves selection through a uniform Native chance transition; transforms the selected identity, clears the former ability state using the pre-transform type, and applies the global Barrier-state normalizer. |
| Big Bishop | Creates the source-defined 2×2 body and three companion pieces at its fixed acquisition anchor; removes occupants and their attached effects, repairs relevant castling rights, and initializes companion movement/identity metadata. |
| Big Rook | Same Native-owned placement/removal path with the Big Rook anchor and companion layout. Includes the Horde Pawn and Monochrome Camel companion branches, `monoShade` / `londonSystemPawn` metadata, and source-defined environmental King-removal result. |
| Bina-Mate | No separate ON_ACQUIRE board mutation; its distinct-attacker victory behavior remains Native. |
| Brutus | Builds the eligible own-Rook candidate set and resolves selection through a uniform Native chance transition; transforms the selected identity to Brutus and marks it moved, following Brutus's distinct V19 branch. |

For Big Rook/Bishop, removal is not limited to the visible square occupant: Native also removes the associated piece identity/effect records and updates castling-right state. If the prescribed footprint removes a King, the resulting environmental terminal outcome is applied during acquisition.

## 3. Implementation details

The implementation is in `native_cpp/augment_chess_v19_native_pieces.cc` and the Native lifecycle support in `native_cpp/native_lifecycle/`.

- Added a pending passive-acquisition transition queue and a dedicated `passive-acquisition` chance-node kind.
- Added supported-catalog/ruleset gates and APPLIED-inventory markers to make initialization idempotent and to avoid double-applying a direct effect when an already-resolved identity is present.
- Added source-ordered helpers for Apprentice Knights, random Rook transforms, Big Rook/Bishop placement, companion generation, effect cleanup, castling cleanup and Barrier normalization.
- Added the `monochrome-chess` global-effect validation needed by the source-defined Camel companion branch.
- Preserved the existing game/action contract: card draft selection is not exposed as an AI action.

## 4. Verification performed

### Build

- Clang C++20 `-O0` Native shared-library build: **PASS**.
- Compiler errors: **0**.
- Two pre-existing Task27 `dangling-else` warnings remain; this task did not alter those warning sites.

### New direct-acquisition tests

`test_native_passive_acquisition_batch01.py`: **12/12 PASS**.

The 12 groups cover Squire conversion; Barrier and Berserker candidate selection; Brutus candidate selection and moved state; Berserker's Barrier-state normalization; Big Rook/Bishop body and companion creation; environmental King removal; Antichess initialization; Horde Pawn companion; Monochrome Camel plus metadata; and the no-draft-action contract.

All acquisition fixtures supply the **pre-acquisition board plus APPLIED inventory**. They do not pass a V19 post-acquisition board snapshot.

### Regression tests

- `test_native_passive_95_batch01.py`: **13/13 groups PASS**.
- `test_native_passive_batch01.py`: **7/7 groups PASS**.
- `test_native_active_cards_batch37.py`: **12/12 groups PASS**.
- `test_native_active_transformations_completion.py`: **11/11 groups PASS**.

Full captured output: `TASK38_NATIVE_ACQUISITION_BUILD_AND_SMOKE_V0.36.txt`.

## 5. Remaining boundary — virtual Clone/White-Box grants

This closeout removes the post-acquisition-snapshot dependency for the **direct APPLIED-inventory acquisition paths** of the ten cards. It does not claim that every cross-card acquisition route is complete.

V19 can grant copied passives through Clone/White-Box virtual inventory paths. The new acquisition queue currently handles the direct inventory acquisition boundary; propagating a virtual Clone grant into the same acquisition-effect mechanism is carried forward to Task39, which includes Clone. Therefore the ten direct card paths are implemented and smoke-tested, but the Clone-mediated virtual-acquisition interaction is **not** marked complete here.

Other explicitly deferred items:

- No V19-vs-Native differential comparison was run (per user scope).
- No identical V19 PRNG seed/word-stream reproduction was attempted (per established project policy).
- The focused suite is not an exhaustive cross-product over every ruleset, custom topology, variant piece, and interaction with all other cards.

## 6. PASSIVE program status

- Enabled PASSIVE catalog: **95**.
- First batch direct Native implementation: **10** cards; Clone-mediated acquisition interaction remains a carried-forward cross-card item.
- Remaining enabled PASSIVE cards for implementation/completeness review: **85**.
- The 20 cards that had Native hooks before v0.35 still require a source-path completeness pass; hook registration is not completion.
- ACTIVE work remains paused until the entire 95-card PASSIVE program is completed.

Next batch (Task39 / `NATIVE-PASSIVE-02`): `calling-card`, `chameleon-mutation`, `checker`, `citadel`, `clone`, `conversion`, `corner-kick`, `coronation`, `d4`, `dutch`.

## 7. Result classification

**PASS:** direct Native acquisition implementation paths described in Section 2; Clang build; new 12-group acquisition suite; listed regressions.

**NOT CLAIMED:** full-card V19 parity, all cross-card virtual-acquisition paths, exhaustive profile/topology combinations, RNG seed/word-stream identity, or completion of all 95 enabled PASSIVE cards.
