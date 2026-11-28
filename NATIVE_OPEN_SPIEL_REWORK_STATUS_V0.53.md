# Native OpenSpiel Rework Status — v0.53

**Current checkpoint:** Task55 / v0.53, based on v0.52 / Task54.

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
- Task54 / v0.52: **10/10**.
- Task55 / v0.53: Football, Freeze, Hallucination, Horse Riding, ICBM, Idol, Insight, Joker, Macho Chess and Missionary — **10/10**.

**Task48–Task55 total: 80/80 focused ACTIVE cards implemented.** The same work-queue accounting had 62 ACTIVE cards remaining after Task54; **52 remain** after Task55.

The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task55 source-alignment highlights

- Football uses V19 neutral-installation placement candidates and accepts the V19 `moved`/`origin` installation metadata after chance resolution.
- Freeze's three-target chance and affected-owner turn countdown are covered.
- Hallucination projects the Queen disguise only to the affected viewer and expires on that viewer's five completed turns.
- Horse Riding's King Knight movement is limited to the current turn.
- ICBM resolves on the owner's next turn start through the shared capture/removal event pipeline. The pending effect is erased before removals to prevent `global_effects` iterator invalidation.
- Idol's Encore marker uses a schema-valid opaque effect ID; one Encore is allowed per owner turn.
- Insight removes the V19-defined eligible beneficial enemy and harmful allied effects across supported state scopes.
- Joker's action generation and apply-time validation reject PASSIVE cards and all 27 V19 RULE/ACTIVE cards.
- Macho Chess's movement restrictions and opposite-rank King victory are runtime tested.
- Missionary candidate generation/revalidation follows V19 placement restrictions; the spawned piece starts moved.

## Verification

- Environment preflight: **PASS**.
- Clang 17 / C++20 build: **PASS**; two pre-existing Task27 dangling-else warnings remain.
- Task55 focused pytest: **12/12 PASS**.
- Full pytest regression: **270/270 PASS** across 21 modules in three isolated groups (**98 + 62 + 110**).
- Dedicated direct regression runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256: **3/3 PASS**.
- Existing legacy pytest return-value warnings: **32**; no failed tests.

## Boundaries

Task55 implements the Native action-generation and state-transition behavior covered by the ten-card batch and focused tests. This does not constitute exhaustive differential certification across every board topology, hidden-information projection, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope. Perfect Recall validation remains separate.
