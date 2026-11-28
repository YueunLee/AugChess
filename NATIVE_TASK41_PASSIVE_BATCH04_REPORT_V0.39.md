# Task41 — PASSIVE Batch 04: Native-owned acquisition and gameplay

Revision: **v0.39**  
Base revision: **v0.38 / Task40**  
Pinned V19 source: `src/engine-v19-source.js`  
Pinned source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Pinned catalog file SHA-256: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`

## Implementation contract

This batch completes the next ten enabled PASSIVE cards: `hedgehog`, `herald`, `holdout`, `hook`, `horde`, `imperial-studies`, `infiltration`, `initiative`, `injury`, and `iqp`.

Native resolves each `ON_ACQUIRE` effect from the **pre-acquisition board plus APPLIED inventory**. The implementation does not depend on a post-acquisition V19 board snapshot, V19-preselected target, or V19-resolved outcome. Native owns the state changes, target candidate construction, chance transitions, and subsequent gameplay rules. Draft selection remains outside the policy action space. Random candidate selection uses OpenSpiel chance transitions with uniform `1/n` probability; exact V19 PRNG seed/word-stream reproduction remains intentionally out of scope.

## Per-card implementation

| Card | Native acquisition and continuing behavior |
|---|---|
| `hedgehog` | Selects an eligible allied Queen through a Native chance transition and transforms it into Hedgehog. Records its moved state and two retaliation charges; enables the one-step Queen-like movement profile, retaliates when captured, consumes one charge per retaliation, removes the capturing attacker, and applies the source-defined immediate movement lock. The common capture path now recognizes Hedgehog as well as Bear. |
| `herald` | Selects an allied Rook through a Native chance transition, transforms it into Herald, and sets the persistent `heraldJumpUnlocked` state used by actual move generation. The unlocked move includes the V19 three-square jump limit and intervening-square handling. |
| `holdout` | Selects an eligible allied a-file Pawn at acquisition and stores its identity, owner, and owner-turn deadline. If that identity remains alive, Native promotes it to Queen at the beginning of the 28th owner turn. This is turn-boundary state, not a display-only counter. |
| `hook` | Implements the two-stage chance process. Stage one uniformly selects and sacrifices an allied Rook without routing it through capture triggers. Stage two then uniformly selects an eligible allied Queen and transforms it into Hook. Native checks that a Queen candidate exists before beginning, so a Rook is not sacrificed when stage two cannot be fulfilled. The pending chance request and stage counter survive between transitions. |
| `horde` | Rebuilds the acquiring side's army from the Native board state: preserves the King-role identity, relocates the King to the source-defined home square, removes the other allied pieces, and places the Horde Pawn formation. Existing Big-Rook formations are reconstructed from their identity/footprint representation before the source-defined terminal/collapse pruning is applied. Castling rights are cleared. |
| `imperial-studies` | On allied King-role captures, resolves the captured identity's V19 movement type, applies the source-defined exclusions and aliases, and accumulates the learned types. Move generation uses the union of the learned movement geometries, reusing Native geometry and legality checks rather than recording metadata alone. |
| `infiltration` | After each eligible allied move, detects arrival on the opponent's home rank and evaluates isolation against all occupied cells of every identity, including large-piece footprints. An isolated identity receives submerged state and is hidden from the opponent's observation. It re-emerges when an enemy identity approaches any body cell; the refresh path now uses the full large-piece footprint rather than only the anchor. |
| `initiative` | Applies the opponent-side capture lock for the source-defined first-eight-fullmove window. The lock is removed immediately when the owner captures a piece or gives check to the opposing King, and expires at the source-defined turn boundary. The lock is enforced during legal action generation. |
| `injury` | Applies the Knight-family injury rule to the opponent's source-defined piece classes. Knight L-moves are rejected when the relevant intermediate square is occupied, except for the source-defined friendly-Ghost exception. The rule is integrated into Native geometric legality rather than applied as a post-generation display filter. |
| `iqp` | On the owner's next turn after the opponent's intervening response, removes the opponent's Pawns on the c- and e-files using the Native turn-start resolver. |

## Common-engine changes

- Added Native-owned source-path acquisition handling for the ten cards, including chance candidate support, staged requests, and persistent effect metadata.
- Connected Herald, Hedgehog, Imperial Studies, Injury, Initiative, Infiltration, Holdout, and IQP to actual move generation, capture handling, turn-boundary processing, or observations as applicable.
- Added Imperial Studies learned-movement metadata to Native state validation, serialization/observation projection, and the supported-type schema.
- Added the `injury-cleared` color-effect schema entry required by the Native status lifecycle.
- Fixed Hedgehog retaliation in the common capture path and applied the corresponding immediate movement lock to Hedgehog as well as Bear.
- Fixed Infiltration's large-identity checks in both initial submerge detection and later re-emergence detection to inspect the full body footprint.
- Kept acquisition handling Native-owned and re-import-safe; no post-acquisition V19 snapshot or V19-resolved random target is consumed.

## Focused tests

`ai/openspiel/native_cpp/test_native_passive_acquisition_batch04.py`: **16/16 PASS**.

- `test_hedgehog_acquisition_transforms_queen_and_enables_bear_retaliations`
- `test_hedgehog_retaliates_against_capture_and_is_temporarily_move_locked`
- `test_herald_acquisition_transforms_rook_and_unlocks_three_square_jump`
- `test_holdout_promotes_selected_a_file_pawn_after_28_owner_turns`
- `test_hook_uses_rook_sacrifice_then_queen_conversion_as_two_chance_stages`
- `test_hook_does_not_sacrifice_rook_when_no_queen_candidate_exists`
- `test_horde_rebuilds_army_in_native_preacquisition_position`
- `test_horde_reconstructs_preexisting_big_rook_formation`
- `test_imperial_studies_learns_and_unions_captured_piece_movement_types`
- `test_infiltration_submerges_isolated_unit_on_enemy_home_rank`
- `test_infiltration_does_not_submerge_when_enemy_identity_is_adjacent`
- `test_infiltration_reemerges_when_enemy_approaches_any_large_body_cell`
- `test_initiative_blocks_opponent_captures_until_capture_and_releases_it`
- `test_initiative_is_released_when_owner_checks_opponent_king`
- `test_injury_blocks_knight_family_leap_over_occupied_intermediate_square`
- `test_iqp_removes_opponent_c_and_e_file_pawns_at_owners_next_turn`

## Regression and build evidence

- Combined Task38–Task41 PASSIVE acquisition suites: **63/63 PASS**.
- Existing PASSIVE 95 compatibility runner: **13 test groups, PASS**.
- Knight-transform regression: **PASS**.
- Grouped-piece regression: **PASS**.
- Task36 ACTIVE transformation regression: **PASS**.
- Task37 ACTIVE batch regression: **PASS**.
- Clang C++20 `-O0` Native shared-library build: **PASS**, zero errors.
- The build emits two existing Task27 `-Wdangling-else` warnings in the Reversal and Solidarity expiry code; these are outside Task41 and were not introduced by this batch.

Exact commands and regression outcomes are recorded in `TASK41_NATIVE_PASSIVE_BATCH04_BUILD_AND_REGRESSION_V0.39.txt`.

## Acceptance boundary

Task41 closes the source-path implementation batch for these ten cards. It is not a claim of exhaustive V19 behavioral parity. The focused tests cover the listed state transitions and important interactions, but do not enumerate every board topology, ruleset, card combination, or environmental-event ordering. A full V19-vs-Native differential campaign remains separate/deferred. Exact V19 PRNG seed and random-word-stream parity is intentionally not required.

## PASSIVE progress

- Enabled PASSIVE catalog: 95.
- Task38–Task41 implementation batches: 40 cards completed in four ten-card batches.
- The remaining PASSIVE work is the pre-existing 20-card source-path completeness review plus 35 additional formerly hookless cards: **55 cards remain**.
- ACTIVE implementation remains paused until all 95 enabled PASSIVE cards have source-path implementation complete.

## Files

- Native implementation: `ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc`
- Task41 focused tests: `ai/openspiel/native_cpp/test_native_passive_acquisition_batch04.py`
- Built Native shared library: `ai/openspiel/native_cpp/libaugment_chess_v19_native_large_effects_dev.so`
- Pinned V19 source and catalog are unchanged from v0.38.
