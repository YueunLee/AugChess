# Task58 — ACTIVE batch 11 implementation report (v0.56)

## Scope

Base checkpoint: v0.55 / Task57. This batch implements the next ten cards in `NATIVE-CARDS-27`:

1. Suicide Bomber (`suicide-bomber`)
2. Traitor (`traitor`)
3. Transcendence (`transcendence`)
4. Trojan Horse (`trojan-horse`)
5. Trolley (`trolley`)
6. Twins (`twins`)
7. Ultimatum (`ultimatum`)
8. Vanish (`vanish`)
9. Vortex (`vortex`)
10. Winter Kingdom (`winter-kingdom`)

The implementation is assessed against the pinned V19 engine and catalog. A handler being registered is not treated as sufficient: the focused tests exercise action generation, chance transitions, state changes, piece identity/metadata and lifecycle behavior.

## Source changes

- **Suicide Bomber:** detonation resolves through the common piece-removal path so the bomber and blast victims trigger the same capture/removal hooks as other removals.
- **Traitor:** candidate selection uses V19's eligible Pawn prioritization and royal fallback, while recoloring preserves the piece identity and updates defected metadata.
- **Transcendence:** the upgraded piece is the actual capturing Bishop after capture reactions. Its chance node remains owned by the capturing player and is validated before turn hand-off.
- **Trojan Horse:** the response creates a fresh Pawn identity rather than reusing the captured/attacking piece identity.
- **Trolley:** deterministic first-candidate selection was replaced by conditional OpenSpiel chance stages for tied score tuples, disjoint enemy bundles, allied bundle and orientation. Candidate support excludes zero-probability outcomes. The left-bundle probability is weighted by the number of compatible right bundles so the resulting disjoint pair is uniform. A five-outcome fixture verifies five probabilities of exactly 0.2. V19's profile-specific Missionary combat value is 3 in the pinned Merchant Remake profile; Native now uses that value rather than the encyclopedia default.
- **Twins:** bonded piece identities exchange positions after the triggering partner moves.
- **Ultimatum:** targeting and expiry operate on unique piece identities, including large pieces, rather than only board squares.
- **Vanish:** selects one unique eligible identity at the relevant owner turn boundary.
- **Vortex:** performs sequential without-replacement chance selection over the V19 Pawn-family candidate support.
- **Winter Kingdom:** freezes eligible piece identities including large pieces; the large-piece move generator now honors the same frozen state as ordinary movement.

The Trolley RNG seed-to-word-stream mapping is not reproduced bit-for-bit. OpenSpiel receives explicit conditional chance requests with the source-defined candidate support and resulting probability distribution, consistent with the project's stated RNG-parity scope.

## Verification

| Check | Result |
|---|---:|
| Task58 focused tests | 12/12 PASS |
| PASSIVE acquisition | 98/98 PASS |
| PASSIVE source/completeness | 62/62 PASS |
| ACTIVE regression, earlier chunk (batch37 and Task48–52) | 75/75 PASS |
| ACTIVE regression, later chunk (Task53–58) | 73/73 PASS |
| ACTIVE total | 148/148 PASS |
| **Total pytest regression** | **308/308 PASS** |
| Dedicated direct Native runners | 8/8 PASS |
| Clang 17 / C++20 build | PASS |
| CPython 3.13.5 / pytest / OpenSpiel 2.0.2 environment preflight | PASS |
| Offline wheelhouse SHA-256 | 3/3 PASS |

The aggregate pytest total is 98 + 62 + 148 = 308. The three broad groups were completed in separate processes/chunks. The all-in-one `tools/run_native_tests.sh` invocation exceeded the available 120-second combined command limit while entering the ACTIVE group; this is not reported as an end-to-end wrapper pass. The individual suites/chunks completed successfully.

Two existing Task27 dangling-else compiler warnings remain. The project also retains 32 legacy pytest return-value warnings; neither warning class represents a test failure.

## Checkpoint accounting

- Enabled PASSIVE implementation: 95/95.
- White Box source-defined candidate support: 90/90.
- Concentrated ACTIVE batches Task48–Task58: 110/110.
- Remaining cards on the same focused ACTIVE implementation queue: 22.
- AI-excluded cards remain exactly Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Boundaries

This batch closes focused Native implementation and regression coverage for these ten cards; it does not constitute exhaustive V19-vs-Native differential certification across all board profiles, card combinations, event orderings or hidden-information views. Perfect Recall validation remains separate. Exact V19 PRNG seed/state/word-stream parity is not a project requirement.
