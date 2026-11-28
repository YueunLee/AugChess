# Native OpenSpiel Rework Status — v0.45

**Current checkpoint:** Task47 / v0.45, based on v0.44 / Task46.

## PASSIVE status

- Fixed enabled V19 PASSIVE catalog: **95 cards**.
- Fully implemented: **95/95 (100%)**.
- White Box source-defined candidate support: **90/90**.
- White Box all-available chance distribution: **90 equiprobable outcomes, each 1/90**.
- ACTIVE implementation may resume; there is no remaining PASSIVE implementation blocker.

## Task47 closeout

Task47 completed `wanderer`, `pawn-chain`, `penta-check`, `killer`, and `omega-chesstron` in Native-owned source-path logic. The added runtime paths include identity-preserving transformations, bounded Pawn Chain links, per-turn Wanderer move limits, Penta-Check attacker signatures, Killer turn-end royal execution, and Omega Chesstron's six-owner-turn delayed 3×3 summon.

The Native enabled-PASSIVE registry is checked for exact set equality with the 95 enabled V19 PASSIVE catalog entries. White Box now has all 90 supported candidates; it no longer blocks acquisition on the prior four candidates.

## Environment assets

The user's OpenSpiel 2.0.2, `dm-tree` 0.1.10 and `ml_collections` 1.1.0 wheels are included in `wheelhouse/cp313-linux-x86_64/` with SHA-256 pins. Offline installation and preflight scripts are included. The wheelhouse is not a complete system image: NumPy, pytest, a C++20 compiler and some transitive/training Python dependencies remain external requirements and are checked/reported explicitly. See `ENVIRONMENT_BUNDLE.md`.

## Verification

- Wheelhouse hashes: 3/3 PASS.
- Environment preflight: PASS.
- Clang 17 / C++20 / `-O0` build: PASS, zero errors, two pre-existing Task27 dangling-else warnings.
- Passive/acquisition/completeness: 160/160 PASS.
- ACTIVE Task37 regression: 12/12 PASS.
- Combined pytest: 172/172 PASS, with 32 legacy return-value warnings.
- Knight-transform, grouped-piece, ACTIVE transformation aggregate runners: PASS.
- Task31–Task35 transition/chance smoke runners: PASS.

## Remaining validation boundaries

No exhaustive V19-vs-Native differential certification was performed across every topology, ruleset profile, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope. See `TASK47_NATIVE_PASSIVE_IMPLEMENTATION_BATCH04_REPORT_V0.45.md` for detail.

## Next phase

Resume ACTIVE-card implementation. The implementation priority gate requiring all 95 enabled PASSIVE cards to be complete is now satisfied.
