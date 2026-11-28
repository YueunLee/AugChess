# Native OpenSpiel Rework Status — v0.54

**Current checkpoint:** Task56 / v0.54, based on v0.53 / Task55.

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
- Task56 / v0.54: Mistake Card, Monster, Necromancy, Othello, Palace, Panic, Portal, Random Roulette, Reposition and Revelation — **10/10**.

**Task48–Task56 total: 90/90 focused ACTIVE cards implemented.** The same work-queue accounting had 52 ACTIVE cards remaining after Task55; **42 remain** after Task56.

The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Task56 source-alignment highlights

- Mistake Card activates for the opponent's next turn through a due-ply effect and resolves the next eligible capture through a two-outcome chance node.
- Monster spawn and neutral movement use V19 open-center candidates and installation lifecycle transitions.
- Necromancy chance resolution preserves Colossus-core/body identity links and reciprocal cleanup.
- Othello bracket detection counts friendly Quantum alternate cells in all eight directions.
- Palace applies the opponent King nine-cell region restriction.
- Panic turn-start chance generation occurs after the committed side-to-move is known.
- Portal supports paired endpoint landing and sliding ray traversal beyond the exit.
- Random Roulette uses the pinned V19 catalog target/outcome pools and conditional large-body/Trickster chance stages. Roulette-generated Big Rook HP metadata is provenance-scoped so ordinary Big Rooks remain valid.
- Reposition forces the same non-King identity through two quiet moves.
- Revelation adjudicates material after 60 completed full turns.

## Verification

- Environment preflight: **PASS** — CPython 3.13.5, pytest 9.0.2, pyspiel/OpenSpiel 2.0.2, dm-tree 0.1.10, ml_collections 1.1.0 and Clang 17/C++20 found.
- Clang 17 / C++20 Native build: **PASS**; two pre-existing Task27 dangling-else warnings remain.
- Task56 focused pytest: **13/13 PASS**.
- Full pytest regression: **283/283 PASS** across 22 modules in three isolated groups (**98 + 62 + 123**).
- Dedicated direct Native runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256: **3/3 PASS**.
- Existing legacy pytest return-value warnings: **32**; no failed tests in the isolated completed groups.

The all-in-one shell wrapper stalled under the combined tool invocation while entering ACTIVE tests; all three complete pytest groups and all eight direct runners were then run independently to completion. The wrapper is not claimed to have passed end-to-end.

## Boundaries

Task56 implements the Native action-generation and state-transition behavior covered by this ten-card batch and its focused tests. This is not exhaustive V19-vs-Native differential certification across every board topology, hidden-information projection, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay and Perfect Recall validation remain separate.
