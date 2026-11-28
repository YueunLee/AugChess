# Native OpenSpiel Rework Status — v0.48

**Current checkpoint:** Task50 / v0.48, based on v0.47 / Task49.

## PASSIVE

- Enabled V19 PASSIVE catalog: **95**.
- Fully implemented: **95/95**.
- White Box source-defined candidate support: **90/90**.
- All-candidates-eligible distribution: uniform **1/90**.

## ACTIVE — closed implementation batches

- Task48 / v0.46: Disarm, Last Resistance, Outpost, Inertia, Stake, Homecoming, Chain, Nullification, Extinction and Greek Gift — **10/10**.
- Task49 / v0.47: Armistice, Canceling, Castling, Charge, Collapse, Conscription, Constitutional Monarchy, Desperado, Dragon and Eastern Policy — **10/10**.
- Task50 / v0.48: En Passant Bang, Bombardment, Blockade, Metal, Bishop Infiltration, Snipe, Overtake, Symmetry, Relay and Switcheroo — **10/10**.

The report files describe the source-path behavior and the specific regressions for each batch. Other enabled ACTIVE cards are not claimed complete.

## Task50 source-alignment details

- Switcheroo follows the pinned catalog's source-defined Pawn-consumption behavior; four legacy V19 catalog hashes retain the earlier swap behavior.
- Bombardment automatic removals now go through the common event dispatcher. Pending Recurrence chance preparation is sequenced after the collapse effects, and iterator invalidation is avoided by re-finding global effects by stable identity.
- Metal candidate enumeration matches V19 and does not filter `nullification` attributes.
- Blockade uses V19's placement-open semantics, including Black Hole non-blocking placement and pending-Portal reservation handling.

## Environment and verification

The user-provided OpenSpiel 2.0.2, `dm-tree` 0.1.10 and `ml_collections` 1.1.0 wheels remain in `wheelhouse/cp313-linux-x86_64/` with SHA-256 pins. NumPy, pytest and Clang 17/C++20 are external requirements, explicitly checked by `tools/check_native_environment.py`.

- Wheelhouse hashes: **3/3 PASS**.
- Environment preflight: **PASS**.
- Clang 17 / C++20 / `-O0` build: **PASS**, zero errors, two pre-existing Task27 dangling-else warnings.
- Task50 focused tests: **12/12 PASS**.
- Combined pytest: **210/210 PASS**, 32 legacy return-value warnings.
- Dedicated aggregate runners: **8/8 PASS individually**.
- The default runner includes Task50. One end-to-end wrapper run reached the direct-runner phase after passing preflight/build/pytest but hit the execution wrapper limit; the direct runners were run independently and all passed.

## Boundaries

This is source-path implementation plus focused regression evidence, not exhaustive V19-vs-Native differential certification across every board topology, ruleset, cross-card combination or event order. Exact V19 PRNG seed/state/word-stream parity remains intentionally out of scope.
