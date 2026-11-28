# Native OpenSpiel Rework Status — v0.47

**Current checkpoint:** Task49 / v0.47, based on v0.46 / Task48.

## PASSIVE status

- Fixed enabled V19 PASSIVE catalog: **95 cards**.
- Fully implemented: **95/95 (100%)**.
- White Box source-defined candidate support: **90/90**.
- White Box all-available chance distribution: **90 equiprobable outcomes, each 1/90**.
- No outstanding PASSIVE implementation gate remains.

## ACTIVE status — Task49 closeout

Task49 completed the second 10-card ACTIVE implementation batch:

`armistice`, `canceling`, `castling`, `charge`, `collapse`, `conscription`, `constitutional-monarchy`, `desperado`, `dragon`, `eastern-policy`.

Task48's first 10-card batch remains complete:

`disarm`, `last-resistance`, `outpost`, `inertia`, `stake`, `homecoming`, `chain`, `nullification`, `extinction`, `greek-gift`.

Both batches are connected to Native-owned state transitions, legal actions, movement, capture/removal dispatch and applicable turn-boundary lifecycles. This does **not** imply that the remaining ACTIVE catalog is complete. See `NATIVE_TASK49_ACTIVE_IMPLEMENTATION_BATCH02_REPORT_V0.47.md`.

## Environment assets

The user-provided OpenSpiel 2.0.2, `dm-tree` 0.1.10 and `ml_collections` 1.1.0 wheels remain included in `wheelhouse/cp313-linux-x86_64/` with SHA-256 pins. Offline setup, dependency preflight and the regression runner are included. The wheelhouse is not a complete system image: NumPy, pytest, a C++20 compiler and optional training-stack dependencies remain external requirements and are checked/reported by preflight. See `ENVIRONMENT_BUNDLE.md`.

## Verification

- Wheelhouse SHA-256 pins: 3/3 match the supplied wheels.
- Clang 17 / C++20 / `-O0` build: PASS, zero errors, two pre-existing Task27 dangling-else warnings.
- Task49 focused runtime suite: 13/13 PASS.
- Combined passive/acquisition/completeness and ACTIVE pytest suite including Tasks48 and 49: **198/198 PASS**, with 32 legacy return-value warnings.
- Dedicated aggregate runners: **8/8 PASS** when invoked individually (Knight-transform, grouped-piece, ACTIVE transformations, Task31–Task35 smoke/chance).
- Environment preflight: PASS with CPython 3.13.5, pyspiel 2.0.2, NumPy, dm-tree, ml_collections module, pytest 9.0.2, OpenSpiel headers and Clang 17.
- The default `tools/run_native_tests.sh` pytest list now includes Task49. The pytest phase and eight direct runners were executed separately and passed; a single uninterrupted invocation of the entire wrapper is not claimed because the prior wrapper run exceeded the execution time limit during direct-runner execution.

## Validation boundaries

No exhaustive V19-vs-Native differential certification was performed across every topology, ruleset, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope. Chance behavior prioritizes source-defined support and probability semantics rather than seed-to-identical-outcome parity.
