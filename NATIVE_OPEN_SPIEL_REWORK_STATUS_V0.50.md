# Native OpenSpiel Rework Status — v0.50

**Current checkpoint:** Task52 / v0.50, based on v0.49 / Task51.

## PASSIVE

- Enabled V19 PASSIVE catalog: **95**.
- Fully implemented: **95/95** (implementation status; exhaustive certification remains separate).
- White Box source-defined candidate support: **90/90**.

## ACTIVE — concentrated implementation batches

- Task48 / v0.46: **10/10**.
- Task49 / v0.47: **10/10**.
- Task50 / v0.48: **10/10**.
- Task51 / v0.49: **10/10**.
- Task52 / v0.50: Jester, Judgment, Lobster, Log, Ordination, Pegasus, Standard Bearer, Taunt, Ice Sheet and Reverse Pawns — **10/10**.

Task52's cards are all enabled ACTIVE entries in the pinned V19 catalog. The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task52 source-alignment highlights

- Shared selected-transform candidate predicate follows V19 `cardIdentityType` and Regency-heir semantics.
- Judgment uses the V19 November-expansion target predicate (`capturesMade >= 3`), stores the displaced identity, restores at the timed opponent-turn boundary and resolves an occupied origin through shared removal events.
- Lobster uses the V19 two-half-turn delayed spawn contract, integer square reservation, Pawn base identity and Lobster type override.
- Log records a structured `logDir` during a stationary adjacent direction action and rolls at the owner's next turn start; roll captures use the common removal-event path.
- Ordination sacrifices the first other Bishop in row-major board order before promoting the selected Bishop to Cardinal.
- Ice Sheet and Reverse Pawns use source-aligned target/conflict predicates and three-turn countdowns.
- Taunt lasts for the opponent's next turn; Jester, Pegasus and Standard Bearer use the V19 transform target contract.

## Verification

- Environment preflight: PASS.
- Clang 17 / C++20 / `-O0` build: PASS, two existing Task27 dangling-else warnings.
- Task52 focused pytest: **14/14 PASS**.
- 18-module pytest regression: **235/235 PASS** in three groups; 32 existing return-value warnings remain.
- Direct regression runners: **8/8 PASS individually**.
- Offline wheelhouse hashes: **3/3 PASS**.
- Archive CRC, SHA-256 and core-file hashes: PASS.

## Status accounting

The prior v0.49 planning estimate had 92 ACTIVE cards remaining. Task52 completes ten more from that queue; on that same accounting basis, **82 remain**. This is a work-queue count, not a claim that every other card lacks all code. Existing partial handlers are not counted as complete solely because they are registered.

## Boundaries

The Task52 batch has Native action/state paths and targeted transition coverage. It is not exhaustive V19-vs-Native differential certification across every board topology, ruleset, hidden-information projection, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope.
