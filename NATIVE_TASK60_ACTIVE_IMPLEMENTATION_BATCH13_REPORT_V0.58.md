# Task60 — ACTIVE batch 13 implementation report (v0.58)

## Scope

Base checkpoint: v0.57 / Task59. This batch closes the next ten source-completeness items in the pinned V19 ACTIVE-card set:

1. E4 (`e4`)
2. File Conveyor (`file-conveyor`)
3. Ice King (`ice-king`)
4. Medium (`medium`)
5. Miracle (`miracle`)
6. Replay (`replay`)
7. Reversal (`reversal`)
8. Revolving Door (`revolving-door`)
9. Roller (`roller`)
10. Royal Command (`royal-command`)

The V19 engine and catalog source files are unchanged and remain pinned to the hashes recorded below. Handler registration alone is not treated as completion: the focused suite checks candidate/selection support, actual state transitions, piece identity, large-footprint behavior, timing and expiry.

## Source-alignment work

- **E4:** verified the pinned color-specific destination contract (`e4` for White and `e5` for Black) and the one-turn availability window, including the special `:e4` action label.
- **File Conveyor:** changed the turn-boundary reducer so each cell occupied by a large-piece footprint is a fixed barrier. The old implementation treated a large body anywhere in the selected file as a reason to cancel the entire conveyor; the corrected reducer still advances independent chains on the same file without splitting or moving the large identity.
- **Ice King:** freezes both King-role identities and ticks each freeze counter on that frozen side's own completed turn. The regression covers all three owner-turn decrements and verifies that both Kings remain unable to move until their own timers expire.
- **Medium:** bootstraps the pinned catalog's global `medium-last-capture` movement-memory effect during Native authority-state import when it is absent. This matches the V19-created shared-memory state and allows later captures to update the movement type used by Medium. The generated effect ID uses the Native `fx1_` opaque-ID contract.
- **Miracle:** selection now considers a Bishop that has at least one source-valid enemy target across its full footprint geometry. Resolution recomputes targets, de-duplicates multi-cell identities, preserves target piece IDs, converts the relevant identities (including the King-role terminal case), updates color/display and clears castling rights as required.
- **Replay:** validated the Native move-delta history path against a two-ply move sequence. Replay restores the recorded board delta without rolling back unrelated history/state and remains one-shot.
- **Reversal:** candidate selection now uses the V19 minor-piece taxonomy rather than only Knight/Bishop names. The sacrificed identity is removed without incorrectly emitting a capture/necromancy event. The temporary Reversal rule now also changes the movement geometry used by Bishop Snipe: orthogonal rays with exactly one pawn hurdle are accepted while the rule is active. Its effect is removed at the specified owner-turn boundary.
- **Revolving Door:** the ring reducer now pins every cell belonging to a large identity's complete footprint, not only the anchor or the cells explicitly present in the ring. Other unblocked pieces rotate while the large identity and metadata remain intact.
- **Roller:** path recording now runs after the castling reducer relocates the auxiliary Rook. The before/after identity-anchor comparison therefore records the Rook's actual travel path even though the player action is a King castle move. Ordinary orthogonal Rook paths remain recorded as before.
- **Royal Command:** the focused sequence verifies activation after the initial owner turn, the granted movement during its valid window, and removal at expiry.

## Task60 focused tests

`test_native_active_cards_task60.py` contains 11 tests: one pinned-source/catalog and batch-membership check, plus ten card-level regressions.

Result: **11/11 PASS**.

## Regression and build verification

All standard regression groups were run in isolated pytest processes after the Task60 source changes:

| Suite | Result |
|---|---:|
| PASSIVE acquisition | 98/98 PASS |
| PASSIVE source/completeness | 62/62 PASS |
| ACTIVE baseline batch37 | 12/12 PASS |
| ACTIVE Task48–Task52 | 63/63 PASS |
| ACTIVE Task53–Task56 | 48/48 PASS |
| ACTIVE Task57–Task60 | 49/49 PASS |
| **Overall pytest** | **332/332 PASS** |

Additional focused regression: Task56 + Task59 + Task60 modules passed **37/37**. The Native Replay history executable passed. Nine dedicated direct runners passed individually: Knight transforms, grouped piece cards, active transformations, Replay history, Task31 Evasion, Task32 dynamic movement, Task33 resurrection/promotion, Task34 multiposition and Task35 chance semantics.

- Clang 17 / C++20 / `-O0` Native build: **PASS**.
- Native environment preflight (CPython 3.13.5, pytest 9.0.2, OpenSpiel 2.0.2): **PASS**.
- Offline wheelhouse SHA-256 verification: **3/3 PASS**.
- One pre-existing compiler warning remains for the compressed Solidarity `if/else` at `Task29AdvanceTurnBoundary`; no build errors.
- The full default shell wrapper was not claimed as a single uninterrupted invocation. Its preflight/build/Task60 target passed, and the complete pytest groups and direct runners were run separately to completion.

An additional standalone probe of `test_native_large_effects.py` returned 31 passed and 5 failed. That file is not part of the default regression runner. Four failures are legacy assertions that expect a removed large-piece identity not to appear anywhere in the information-state string even though its captured-identity event is serialized; the fifth encounters the existing fail-closed unsupported-context guard for `wall`/`football`/`monster` installation fixtures. These five are not counted in the 332/332 standard regression result, and their baseline status was not independently compared with v0.57.

## ACTIVE queue accounting correction

Task59's report stated that 12 cards remained by subtracting nominal batch sizes. A subsequent audit found five repeated card entries across the earlier integration batches and the later ten-card batches. The source-completeness backlog was therefore 17 unique targets, not 12. Task60 closes ten of those targets. The remaining source-completeness queue is:

- Saturation (`saturation`)
- Seal (`seal`)
- Severance (`severance`)
- Slime (`slime`)
- Solidarity (`solidarity`)
- Taboo (`taboo`)
- Transmission Tower (`transmission-tower`)

The catalog's **171/171 enabled, AI-eligible ACTIVE card handlers remain registered**. This queue count concerns completion of V19-defined behavior in previously partial/registered paths, not missing registry entries.

## Status and boundaries

- Enabled PASSIVE implementation: 95/95.
- White Box V19 candidate support: 90/90.
- Task60 batch: 10/10 closed with focused runtime regressions.
- Remaining focused ACTIVE source-completeness queue: 7 cards (listed above).
- Six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.
- No exhaustive V19-vs-Native differential certification across every card combination/profile/event order is claimed.
- Exact V19 PRNG seed/state/word-stream parity remains out of scope; source-derived candidate support, conditional chance-request order, outcome support/distribution and state semantics remain the target.
- Perfect Recall and full Deep CFR readiness remain separate validation tasks.
