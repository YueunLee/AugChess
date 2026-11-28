# Native OpenSpiel Rework Status — v0.57

**Current checkpoint:** Task59 / v0.57, based on v0.56 / Task58.

## PASSIVE

- Enabled V19 PASSIVE catalog: **95**.
- Implementation status: **95/95**.
- White Box source-defined candidate support: **90/90**.
- Exhaustive differential certification remains separate.

## ACTIVE — concentrated implementation batches

- Task48 / v0.46 through Task58 / v0.56: **110/110**.
- Task59 / v0.57: Witch Trial, Zugzwang, Loyalist, Parry, Fleeting Dream, Empty Lunchbox, Platform, Siege Ram, Suspicious Potion and Magic Girl — **10/10**.

**Task48–Task59 total: 120/120 focused ACTIVE cards implemented.** The focused implementation queue had 22 ACTIVE cards remaining after Task58; **12 remain** after Task59.

The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task59 source-alignment highlights

- Witch Trial uses target-owner-turn expiry and grants temporary protection after the marked piece successfully captures.
- Zugzwang checks for a legal King-role move before activation and restricts the constrained side to King-role moves.
- Loyalist exposes a one-shot special relocation to an empty cell adjacent to the friendly King; the special move uses an explicit action suffix.
- Parry is represented as ten equiprobable outcomes, four countering and six failing (40/60).
- Fleeting Dream reverts promoted-from-Pawn identities to Pawn without replacing their original identity/base metadata.
- Empty Lunchbox handles King adjacency over the full footprint of a large piece and removes expired targets through the shared removal-event path.
- Platform uses a ten-ply chance cadence and a forced same-piece continuation after landing. Its chance action label now resolves candidate-array indices to the actual board square.
- Siege Ram preserves the selected minor identity and activates its two-square orthogonal movement.
- Suspicious Potion's chance support is dynamically filtered by target type, Royal/Pawn status, ranged/large capabilities, Barrier immunity and the pinned profile; valid Chimera outcomes are admitted by the status schema.
- Magic Girl preserves the transformed Rook identity and activates its dedicated movement profile.

## Verification

- Environment preflight: **PASS** — CPython 3.13.5, pytest 9.0.2, OpenSpiel/pyspiel 2.0.2, Clang 17/C++20.
- Clang 17 / C++20 Native build: **PASS**; two pre-existing Task27 dangling-else warnings remain.
- Task59 focused pytest: **13/13 PASS**.
- Full pytest regression: **321/321 PASS** in isolated groups/chunks (**98 + 62 + 161**).
- ACTIVE regression: **161/161 PASS** (12 + 38 + 37 + 36 + 38).
- Dedicated direct Native runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256: **3/3 PASS**.
- Legacy pytest return-value warnings: **32**; no failures in completed groups.

The all-in-one shell wrapper did not complete within the available execution window during the ACTIVE portion. Each complete pytest group/chunk and all eight direct runners passed independently. `tools/run_native_tests.sh` now includes Task59 and divides ACTIVE modules into smaller groups; its end-to-end completion is not claimed in this checkpoint.

## Boundaries

Task59 closes focused Native action-generation/state-transition paths exercised by its ten-card tests. This is not exhaustive V19-vs-Native differential certification across every board profile, hidden-information projection, card combination or event ordering. Exact V19 PRNG seed/state/word-stream parity and Perfect Recall validation remain separate.
