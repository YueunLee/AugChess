# Task54 — Native ACTIVE batch 07 implementation report (v0.52)

## Scope and pinned source

Task54 covers the next ten enabled ACTIVE cards in the fixed V19 catalog and the corresponding Native action/state paths:

1. **Ascension** (`ascension`)
2. **Black Magic** (`black-magic`)
3. **Brainwash** (`brainwash`)
4. **Campfire** (`campfire`)
5. **Capture the Flag** (`capture-the-flag`)
6. **Clockwork** (`clockwork`)
7. **Diagonal Chess** (`diagonal-chess`)
8. **Dice** (`dice`)
9. **Disassembly** (`disassembly`)
10. **Fanatical Ritual** (`fanatical-ritual`)

Pinned V19 engine source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.  
Pinned catalog SHA-256: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`.  
Catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`.

The Task54 regression verifies that all ten are `enabled=true`, `activation=ACTIVE`, and outside the six explicit AI exclusions: Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Implementation and V19 source-contract corrections

- **Ascension:** uses V19's piece-placement contract for its selected destination and delayed return. A Black Hole is a recognized installation but is not treated as a generic blocking installation. Opposing D4 restrictions, collapse, large-body occupancy, Quantum reservations, pending spawns, portals and Crown ground are checked. The return remains pending while collapse or the opposing D4 rule blocks the square; a Black Hole alone does not suppress the return. The original Queen identity is restored, and a physical occupant / Quantum reservation at the return square is resolved through the normal state transition.
- **Black Magic:** separates the known-installation schema from the blocking-installation predicate. The placement support now follows V19's `v19PiecePlacementSquareOpen` semantics, including D4/King placement restrictions, large-body and Quantum occupancy, collapse, pending spawns, portal reservations and Crown ground. It no longer rejects a Black Hole merely because it is an installation and no longer imposes a Native-only installation-count cap.
- **Brainwash:** candidate and reducer checks use the pinned V8 royal identity predicate. Large source pieces are accepted where V19 permits them. The victim is converted in place without changing its piece identity or falsely setting `moved`; the `defected` flag is set. Large-body health is reset according to V19, including Colossus and invincible-Colossus cases, and linked Colossus cores are converted with their parent.
- **Campfire:** the unsupported Big Bishop rejection is removed. Candidate generation uses the King-Augment role predicate and preserves the physical footprint of large identities when the movement/type override changes.
- **Capture the Flag:** retained its source-defined 64 ordered column-pair chance support and owner-turn countdown behavior; added a focused regression for a flag occupied by the opponent and the exact owner-turn loss boundary.
- **Clockwork:** selection and application consistently reject King-Augment roles and large Rooks, while accepting ordinary Rooks in the pinned catalog.
- **Diagonal Chess:** the V19 30-piece diagonal layout is tested as a full transition, including castling-right reset.
- **Dice:** `dice-lock` is an owner-turn countdown, not a generic `appliedPly` one-turn effect. Generic stale-effect cleanup now preserves it; only the sealed side's own completed turns decrement the remaining duration. The rolled type is the type whose moves are sealed.
- **Disassembly:** the original Queen identity is removed and the split Rook/Bishop are created with fresh piece identities and `moved=false`. The source-square spawn is permitted only when the V19 placement constraints are satisfied.
- **Fanatical Ritual:** target generation and chance reduction use V8 royal filtering. Transformation preserves the source piece identity, large footprint, origin, mana and other existing ability metadata; the conversion changes the type override and moved state rather than deleting unrelated attributes.

The information-state debug serializer was kept backward-compatible: Task54-specific internal attributes are not appended to the public text representation merely to make tests inspect them. Tests assert observable board/transition semantics instead.

## Verification

- Environment preflight (`tools/check_native_environment.py --mode tests`): **PASS** — CPython 3.13.5, pyspiel/OpenSpiel 2.0.2 wheel headers, NumPy, dm-tree, ml_collections, pytest 9.0.2 and Clang C++20 compiler found.
- Clang 17 / C++20 / `-O0 -g0` build: **PASS**. Two pre-existing Task27 dangling-else warnings remain.
- Task54 focused pytest: **11/11 PASS**.
- Complete Native pytest regression: **258/258 PASS**, run in three isolated groups: **98 + 62 + 98** across 20 modules (PASSIVE acquisition; PASSIVE source/completeness; ACTIVE batches including Task54).
- Dedicated direct Native regression runners: **8/8 PASS** (knight transformations, grouped-piece cards, active transformations, and Task31–35 smoke runners).
- Offline wheelhouse SHA-256: **3/3 PASS**.
- Existing legacy `PytestReturnNotNoneWarning`: **32 warnings** (20 in the passive source/completeness group and 12 in the active group); no failed tests.

The unified `tools/run_native_tests.sh` invocation did not finish inside the 120-second command time limit while combining preflight, compilation and all suites. The component checks were therefore run separately: the build, all three complete pytest groups and all eight direct runners each completed successfully. The runner now lists Task54 and separates the three pytest groups into independent processes.

## Completion boundary

Task54 implements the Native action-generation and state-transition behavior covered by the ten-card batch and focused tests. It does not constitute exhaustive V19-vs-Native differential certification over every board topology, hidden-information projection, multi-card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope; stochastic parity is judged by candidate support, distribution, conditional chance-request order and resulting state semantics.
