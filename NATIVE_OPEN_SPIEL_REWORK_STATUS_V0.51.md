# Native OpenSpiel Rework Status — v0.51

**Current checkpoint:** Task53 / v0.51, based on v0.50 / Task52.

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
- Task53 / v0.51: Acceleration, Barricade, Black Box, Camouflage Color, Chess 344200, Chess 960, Chimera, Cleanup Sacrifice, Conveyor and Crown — **10/10**.

Task53's ten cards are enabled ACTIVE entries in the pinned V19 catalog. The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task53 source-alignment highlights

- Barricade selection uses V19 installation blockers, accepts concealed enemy occupants under the placement predicate, removes concealed occupants through the shared removal path and does not impose a Native-only installation-count cap.
- Black Box now uses two ordered chance requests: candidate-card selection, then a currently legal action for that candidate. Candidate support is derived from the pinned V19 enabled ACTIVE non-RULE pool, V19 exclusions/conflicts and the six AI exclusions; it accounts for both inventories and granted passive cards.
- Chess 344200 preserves large-piece footprint geometry, storage identity, royal classification and collision-safe placement through both sides' shuffle transitions.
- Chess 960 exposes 960 chance outcomes and uses the source-pinned layout mapping.
- Chimera target and transform supports follow the October 15 V19 major-type list (`killer` included, `colossus` excluded).
- Cleanup Sacrifice uses the V8 royal predicate consistently for candidate generation, action application and delayed victim resolution.
- Conveyor arrivals at Black Holes use the shared removal-event pipeline.
- Crown uses V19 center-cell candidates and the four-center fallback when no direct location is placeable.
- Acceleration's activation threshold and Camouflage Color's viewer-dependent projection were fixed by focused transition regressions.

## Verification

- Environment preflight: PASS.
- Clang 17 / C++20 / `-O0` build: PASS; two pre-existing Task27 dangling-else warnings remain.
- Task53 focused pytest: **12/12 PASS**.
- 19-module Native pytest regression: **247/247 PASS**, in three groups (98 + 62 + 87).
- Dedicated direct regression runners: **8/8 PASS individually**.
- Offline wheelhouse hashes: **3/3 PASS**.
- Archive CRC, SHA-256 and core-file hashes: checked after packaging.
- Existing legacy pytest return-value warnings remain; they are not failures.

## Status accounting

The v0.50 status recorded **82 ACTIVE cards remaining** on the focused-implementation work queue. Task53 completes ten more cards; on the same accounting basis, **72 remain**. This is a work-queue count, not a claim that every other card lacks all code. Existing partial handlers are not counted as complete solely because they are registered.

## Boundaries

Task53 provides Native candidate-generation/state-transition paths and focused regression coverage for this batch. It is not exhaustive V19-vs-Native differential certification across all board topologies, hidden-information projections, card combinations or event orderings. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope.
