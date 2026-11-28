# Native OpenSpiel Rework Status — v0.59

**Current checkpoint:** Task61 / v0.59, based on v0.58 / Task60.  
**Date:** 2026-11-28.

## PASSIVE

- Enabled PASSIVE catalog: **95**.
- Native source-path implementation: **95/95**.
- White Box source-defined candidate support: **90/90**.
- Exhaustive differential certification remains separate.

## ACTIVE

- Enabled AI-eligible ACTIVE handler registry: **171/171**.
- Task48–Task60 focused batches: **130/130**.
- Task61 / v0.59 closes the final seven IDs in the deduplicated ACTIVE source-completeness queue: Saturation, Seal, Severance, Slime, Solidarity, Taboo and Transmission Tower (**7/7**).
- The audited deduplicated source-completeness queue is now **0 remaining**. This is not an assertion that every possible behavior of all 171 ACTIVE cards has been exhaustively certified.
- The six AI exclusions remain exactly Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible. Draft selection remains outside the AI action space.

## Task61 implementation highlights

- Saturation's three-capture limit applies to both sides.
- Seal's target selection, caster-linked activation boundary, and bound-state release are represented in Native-owned piece state.
- Severance uses the target owner's two-turn expiry and the V19 movement restriction contract.
- Slime creates a fresh Slime identity on the departure square under source placement restrictions.
- Solidarity uses the source minor-piece taxonomy and identity-preserving allied exchange.
- Taboo sacrifices the selected Queen at the owner's turn boundary and spawns two neutral Monster piece identities; the chance resolver now supports both Taboo piece identities and the legacy Monster-rule installation representation.
- Transmission Tower transforms only an eligible allied Rook and supports transport with full-footprint landing checks.

## Verification

- Environment preflight: **PASS** — CPython 3.13.5, pytest 9.0.2, OpenSpiel/pyspiel 2.0.2, Clang 17/C++20.
- Clang 17 / C++20 Native build: **PASS**; one dangling-else warning remains in the earlier Solidarity expiry expression; no errors.
- Task61 focused pytest: **9/9 PASS**.
- Standard pytest regression: **341/341 PASS** in six isolated groups (**98 + 62 + 12 + 63 + 48 + 58**).
- Correct subtotal: PASSIVE **160/160**; ACTIVE **181/181**.
- Dedicated direct Native runners: **9/9 PASS individually**.
- Offline wheelhouse SHA-256: **3/3 PASS**.
- All standard groups and direct runners were run independently; the full wrapper is not claimed as one uninterrupted invocation.

## Non-standard probe

The standalone `test_native_large_effects.py` probe returned **5 passed / 5 failed** in the current Task61 tree. It is outside the standard regression set and not counted in 341/341. Four failures concern captured identities still present in the capture-event ledger while the legacy test expects them absent from the information-state; one exercises an unsupported legacy fixture context which fails closed. Its baseline against v0.58 was not independently re-established in Task61.

## Boundaries and next work

Task61 closes the seven-card deduplicated source-completeness queue. The next work should be a consolidated source-path audit across all enabled ACTIVE cards and expanded differential coverage of state/action/chance semantics, including cross-card event ordering, hidden-information projections and full chance-support checks. This checkpoint does not claim exhaustive V19-vs-Native certification, Perfect Recall validation, or exact V19 PRNG seed/state/word-stream parity.
