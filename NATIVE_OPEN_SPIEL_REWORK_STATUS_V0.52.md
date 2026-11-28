# Native OpenSpiel Rework Status — v0.52

**Current checkpoint:** Task54 / v0.52, based on v0.51 / Task53.

## PASSIVE

- Enabled V19 PASSIVE catalog: **95**.
- Implementation status: **95/95**.
- White Box source-defined candidate support: **90/90**.
- Exhaustive differential certification remains separate.

## ACTIVE — concentrated implementation batches

- Task48 / v0.46: **10/10**.
- Task49 / v0.47: **10/10**.
- Task50 / v0.48: **10/10**.
- Task51 / v0.49: **10/10**.
- Task52 / v0.50: **10/10**.
- Task53 / v0.51: **10/10**.
- Task54 / v0.52: Ascension, Black Magic, Brainwash, Campfire, Capture the Flag, Clockwork, Diagonal Chess, Dice, Disassembly and Fanatical Ritual — **10/10**.

The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task54 source-alignment highlights

- Ascension and Black Magic use the V19 placement contract: Black Holes are known installations but are not generic blockers; D4, collapse, Quantum, spawn, portal, Crown and large-footprint constraints remain enforced.
- Brainwash uses the V8 royal predicate, supports eligible large source pieces and preserves victim identity / movement state while applying defection and V19 large-body health semantics, including linked Colossus cores.
- Campfire can transform the eligible Big Bishop case without losing the physical footprint. Clockwork remains restricted to ordinary Rooks under the pinned catalog.
- Capture the Flag's 64 ordered column-pair support and owner-turn expiry are regression tested. Dice's lock persists until the affected side completes its own turn-countdown.
- Diagonal Chess installs its 30-piece V19 layout and resets castling rights.
- Disassembly creates fresh piece identities with `moved=false`; Fanatical Ritual preserves the converted piece's footprint and unrelated metadata.
- The information-state string schema is kept backward-compatible; Task54-only internal flags are not appended to the public debug projection.

## Verification

- Environment preflight: **PASS**.
- Clang 17 / C++20 / `-O0 -g0` build: **PASS**; two pre-existing Task27 dangling-else warnings remain.
- Task54 focused pytest: **11/11 PASS**.
- All 20 Native pytest modules: **258/258 PASS** in three independently executed groups (98 + 62 + 98).
- Dedicated direct regression runners: **8/8 PASS** individually.
- Offline wheelhouse hashes: **3/3 PASS**.
- Legacy pytest return-value warnings: 32, no failed tests.
- The combined `tools/run_native_tests.sh` invocation exceeded the 120-second command time limit; build, three full pytest groups and direct runners were run independently and each passed. Task54 is included in the runner, which now isolates pytest groups.

## Status accounting

The v0.51 status recorded **72 ACTIVE cards remaining** on the focused-implementation work queue. Task54 completes ten more cards; on the same accounting basis, **62 remain**. This count does not claim that all remaining cards have no existing code. Existing partial handlers are not counted as complete merely because they are registered.

## Boundaries

Task54's ten cards have Native candidate-generation/state-transition paths and focused runtime regression coverage. This is not exhaustive V19-vs-Native differential certification across all profiles, hidden-information projections, card combinations or event orderings. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope.
