# Native OpenSpiel Rework Status — v0.56

**Current checkpoint:** Task58 / v0.56, based on v0.55 / Task57.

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
- Task57 / v0.55: **10/10**.
- Task58 / v0.56: Suicide Bomber, Traitor, Transcendence, Trojan Horse, Trolley, Twins, Ultimatum, Vanish, Vortex and Winter Kingdom — **10/10**.

**Task48–Task58 total: 110/110 focused ACTIVE cards implemented.** The focused implementation queue had 32 ACTIVE cards remaining after Task57; **22 remain** after Task58.

The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task58 source-alignment highlights

- Suicide Bomber detonation uses the common removal pipeline.
- Traitor uses V19 Pawn prioritization and royal fallback while preserving identity and updating defected state.
- Transcendence upgrades the actual capturing Bishop and preserves capturer ownership for its post-capture chance transition.
- Trojan Horse creates a fresh Pawn identity.
- Trolley uses conditional chance stages for score tuple, disjoint enemy bundles, ally bundle and orientation; compatible-bundle weighting yields a uniform disjoint pair. A five-outcome fixture verifies `0.2` per outcome. Missionary combat value is profile-specific and equals 3 in the pinned Merchant Remake configuration.
- Twins swaps bonded identities after the triggering move.
- Ultimatum targets unique identities, including large pieces, and removes them at due-ply expiry.
- Vanish operates on unique identities at the relevant owner turn boundary.
- Vortex resolves sequentially without replacement over the V19 Pawn-family support.
- Winter Kingdom freezes large identities and blocks their dedicated movement generator.

## Verification

- Environment preflight: **PASS** — CPython 3.13.5, pytest 9.0.2, pyspiel/OpenSpiel 2.0.2 and Clang 17/C++20 found.
- Clang 17 / C++20 Native build: **PASS**; two pre-existing Task27 dangling-else warnings remain.
- Task58 focused pytest: **12/12 PASS**.
- Full pytest regression: **308/308 PASS** in isolated completed suites/chunks (**98 + 62 + 148**).
- ACTIVE regression: **148/148 PASS** across earlier and later chunks (**75 + 73**).
- Dedicated direct Native runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256: **3/3 PASS**.
- Existing legacy pytest return-value warnings: **32**; no failed tests in the isolated completed groups.

The all-in-one shell wrapper did not finish within the available combined command limit while entering ACTIVE tests. All individual groups/chunks and all eight direct runners completed independently. The wrapper is not claimed to have passed end-to-end.

## Boundaries

Task58 closes the focused Native action-generation/state-transition paths exercised by its ten-card tests. It is not exhaustive V19-vs-Native differential certification across every board profile, hidden-information projection, card combination or event ordering. Exact V19 PRNG seed/state/word-stream parity and Perfect Recall validation remain separate.
