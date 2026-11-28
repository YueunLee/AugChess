# Task49 — ACTIVE Implementation Batch 02 (v0.47)

**Base checkpoint:** v0.46 / Task48  
**Pinned V19 engine:** `src/engine-v19-source.js`  
**Pinned V19 catalog:** `src/data/card-catalog-v19.json`  
**Engine SHA-256:** `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
**Catalog SHA-256:** `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`

## Outcome

Task49 completes the second ten-card ACTIVE implementation batch. The work closes the V19-defined effect paths in Native legal-action generation, state transitions, capture/removal dispatch and turn-boundary processing. Pre-existing registration or state-field presence was not counted as implementation completion by itself.

## Cards completed

| Card | Native behavior connected |
|---|---|
| Armistice | Suppresses capture actions for the complete V19-defined two action-pair duration, then expires the global effect. |
| Canceling | Returns an eligible opponent castled KingAugment-role identity to its recorded e-file origin; clears en-passant state and resolves a collapsed origin via the common removal path. |
| Castling | Executes the card-defined King/Rook relocation, preserves both identities, and clears the corresponding castling/en-passant state. |
| Charge | Gives a selected eligible Pawn its three-square forward charge action; consumes the marker on movement and removes an unused charged Pawn at its owner's turn boundary through common automatic-removal reactions. |
| Collapse | Schedules and executes the outer-ring collapse at the source-defined owner-turn boundary, updates collapse depth/state identity and removes affected pieces. |
| Conscription | Spawns the source-defined allied Pawn group on the central home-rank squares, applying the full Native occupancy/terrain/reservation eligibility predicate. |
| Constitutional Monarchy | Transforms the selected eligible Queen identity into Prime Minister while retaining identity and applying the shared transformation cleanup/lock behavior. |
| Desperado | Forces the selected identity through its two-action sequence; when the continuation is completed or unavailable, the identity is sacrificed through the common non-direct removal/event path. |
| Dragon | Supports the source-defined Knight jump and allied identity exchange. Allied swaps are treated as exchanges rather than capture attempts, so transformation capture locks do not incorrectly block them. |
| Eastern Policy | Includes eligible Native minor identities under the source predicate, transforms the selected identity into Cannon, clears former movement attributes and applies the shared fresh-transformation capture lock. |

## Cross-cutting corrections

- Routed delayed and self-sacrifice removals for Charge and Desperado through the common removal/event dispatcher. These are automatic/non-direct removals, not ordinary direct captures.
- Separated KingAugment-role classification from broader royal-identity classification wherever the source eligibility predicates differ.
- Corrected Canceling/Collapse interaction when the recorded King origin lies on a collapsed square.
- Reused the same Conscription square-eligibility predicate for action enumeration and action application, avoiding support/application disagreement.
- Corrected Dragon allied exchanges so they do not enter the capture-attempt path.
- Updated the standard `tools/run_native_tests.sh` pytest list to include Task49's focused runtime suite.
- Pinned V19 source and catalog files remain unchanged.

## Verification

- Clang 17 / C++20 / `-O0` shared-library build: **PASS**, zero errors.
- Compiler diagnostics: two pre-existing Task27 `-Wdangling-else` warnings; no new Task49 compile errors.
- Task49 focused runtime tests: **13/13 PASS**.
- Combined passive/acquisition/completeness and ACTIVE regression pytest set including Tasks 48 and 49: **198/198 PASS**, with 32 legacy `PytestReturnNotNoneWarning` warnings.
- Dedicated aggregate runners, each invoked directly: **8/8 PASS** — Knight-transform, grouped-piece, ACTIVE transformation completion, and Task31–Task35 smoke/chance runners.
- Environment preflight: **PASS** using the supplied OpenSpiel 2.0.2 / dm-tree 0.1.10 / ml_collections 1.1.0 wheelhouse, CPython 3.13.5, NumPy and pytest available in the base/system Python environment, and Clang 17.
- The default unified runner now includes `test_native_active_cards_task49.py`. The pytest suite and direct-runner suite were executed and verified separately; a single uninterrupted end-to-end invocation of the entire wrapper is not claimed because the previous wrapper invocation exceeded the execution time limit during the direct-runner phase.

## Implementation status

- Enabled V19 PASSIVE: **95/95 implemented** (unchanged).
- White Box: **90/90 source-defined candidates supported** (unchanged).
- Task48 ACTIVE batch 01: **10/10 completed**.
- Task49 ACTIVE batch 02: **10/10 completed**.
- This closes the second ten-card ACTIVE batch only. It does not claim that all enabled ACTIVE cards are complete.

## Validation boundaries

This is Native source-path implementation with focused runtime regression evidence. It is not exhaustive V19-vs-Native differential certification over every board topology, ruleset profile, card combination, and event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope; chance semantics continue to prioritize source-defined support, request order and probability distribution rather than seed-to-identical-outcome parity.
