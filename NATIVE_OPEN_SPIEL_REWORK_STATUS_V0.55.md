# Native OpenSpiel Rework Status — v0.55

**Current checkpoint:** Task57 / v0.55, based on v0.54 / Task56.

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
- Task55 / v0.53: **10/10**.
- Task56 / v0.54: **10/10**.
- Task57 / v0.55: Rule Bombs, Rule Ticket, Sacrifice, Scarecrow, Schrödinger Pawns, Socialism, Spy, Stealth, Submerge and Substitution — **10/10**.

**Task48–Task57 total: 100/100 focused ACTIVE cards implemented.** The same work-queue accounting had 42 ACTIVE cards remaining after Task56; **32 remain** after Task57.

The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task57 source-alignment highlights

- Rule Bombs uses three sequential distinct-site chance requests and the shared detonation/removal path.
- Rule Ticket uses acquisition-provided candidate metadata, applies V19 RULE eligibility filtering and resolves the selected RULE via its actual Native handler at the ticket owner's next applicable turn boundary.
- Sacrifice transfers temporary protection to the selected allied target and preserves existing shield metadata.
- Scarecrow is represented by a real `scarecrow` piece identity with its reserved/protection lifecycle rather than only an installation.
- Schrödinger Pawns uses sequential without-replacement chance transitions and the shared Quantum identity/observation path.
- Socialism applies delayed Pawn movement geometry, including the tested large-footprint profile.
- Spy restores the target Pawn's original owner after opposing promotion.
- Stealth includes Protestant in the eligible type set and applies viewer-scoped hidden projection.
- Submerge checks full large-piece footprint adjacency and opposing-player visibility.
- Substitution enforces same-effective-type swap rules and bound-target restrictions.

## Verification

- Environment preflight: **PASS** — CPython 3.13.5, pytest 9.0.2, pyspiel/OpenSpiel 2.0.2 and Clang 17/C++20 found.
- Clang 17 / C++20 Native build: **PASS**; two pre-existing Task27 dangling-else warnings remain.
- Task57 focused pytest: **13/13 PASS**.
- Full pytest regression: **296/296 PASS** across 23 modules in three isolated groups (**98 + 62 + 136**).
- Dedicated direct Native runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256: **3/3 PASS**.
- Existing legacy pytest return-value warnings: **32**; no failed tests in the isolated completed groups.

The all-in-one shell wrapper did not finish within the available combined command limit while entering ACTIVE tests; all three complete pytest groups and all eight direct runners were completed independently. The wrapper is not claimed to have passed end-to-end.

## Boundaries

Task57 closes the focused Native action-generation/state-transition paths exercised by its ten-card tests. It is not exhaustive V19-vs-Native differential certification across every board profile, hidden-information projection, card combination or event ordering. Exact V19 PRNG seed/state/word-stream parity and Perfect Recall validation remain separate.
