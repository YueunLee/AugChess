# Native OpenSpiel Rework Status — v0.46

**Current checkpoint:** Task48 / v0.46, based on v0.45 / Task47.

## PASSIVE status

- Fixed enabled V19 PASSIVE catalog: **95 cards**.
- Fully implemented: **95/95 (100%)**.
- White Box source-defined candidate support: **90/90**.
- White Box all-available chance distribution: **90 equiprobable outcomes, each 1/90**.
- No outstanding PASSIVE implementation gate remains.

## ACTIVE status — Task48 closeout

Task48 completed the first 10-card ACTIVE implementation batch:

`disarm`, `last-resistance`, `outpost`, `inertia`, `stake`, `homecoming`, `chain`, `nullification`, `extinction`, `greek-gift`.

The implementation is connected to Native-owned state, legal-action, movement, capture/removal and turn-lifecycle paths. This batch is closed; it does not imply that the rest of the ACTIVE catalog is complete. See `NATIVE_TASK48_ACTIVE_IMPLEMENTATION_BATCH01_REPORT_V0.46.md`.

## Environment assets

The user-provided OpenSpiel 2.0.2, `dm-tree` 0.1.10 and `ml_collections` 1.1.0 wheels remain included in `wheelhouse/cp313-linux-x86_64/` with SHA-256 pins. Offline setup, dependency preflight and the regression runner are included. The wheelhouse is not a complete system image: NumPy, pytest, a C++20 compiler and any additional optional training dependencies remain external requirements and are reported by preflight. See `ENVIRONMENT_BUNDLE.md`.

## Verification

- Wheelhouse SHA-256 pins: 3/3 match the supplied wheels.
- Clang 17 / C++20 / `-O0` build: PASS, zero errors, two pre-existing Task27 dangling-else warnings.
- Task48 focused runtime suite: 13/13 PASS.
- Combined passive/acquisition/completeness, Task37 ACTIVE and Task48 pytest suite: 185/185 PASS, 32 legacy return-value warnings.
- Dedicated aggregate runners: 8/8 PASS when invoked individually (Knight-transform, grouped-piece, ACTIVE transformations, Task31–Task35 smoke).
- The unified shell runner's pytest phase passed, but the full wrapper exceeded the 300-second execution limit during the direct-runner phase; every direct runner was subsequently invoked individually and passed.

## Validation boundaries

No exhaustive V19-vs-Native differential certification was performed across every topology, ruleset, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope. See the Task48 report for card-specific details.
