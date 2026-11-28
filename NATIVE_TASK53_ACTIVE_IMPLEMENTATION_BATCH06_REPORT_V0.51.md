# Task53 — Native ACTIVE batch 06 implementation report (v0.51)

## Scope and pinned source

Task53 covers the next ten enabled ACTIVE cards selected from the fixed V19 catalog and checked against the current Native action registry:

1. Acceleration
2. Barricade
3. Black Box
4. Camouflage Color
5. Chess 344200
6. Chess 960
7. Chimera
8. Cleanup Sacrifice
9. Conveyor
10. Crown

Pinned V19 engine source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.
Pinned catalog SHA-256: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`.
Catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`.

All ten entries are `enabled=true` and `activation=ACTIVE`. The six explicit AI-development exclusions remain unchanged: Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Implementation and source-contract corrections

- **Acceleration:** locked the two-black-turn activation threshold and extra-move turn sequencing with a focused transition test; the resulting `activeAfterPly` is represented as an integer in the accepted Native effect schema.
- **Barricade:** aligned candidate-square and footprint checks with V19's installation-specific blocker list rather than a broad blocker predicate. Removed a Native-only install-count cap. Concealed enemy occupants in the footprint are removed through the common identity-removal/event path before installation. Direct actions and Black Box nested actions now both satisfy the selection contract.
- **Black Box:** replaced the old flat list of preselected actions with V19-style ordered chance stages: first choose an eligible card, then choose one of that card's current legal selections. Candidate support is derived from the enabled ACTIVE non-RULE catalog pool and V19 exclusions, with the project's six AI exclusions applied. Existing cards across both inventories and cloned/White-Box granted passive cards are accounted for; same-player incompatibilities are checked before adding a candidate. The regression verifies that the catalog support is exact and that the selected nested action is actually applied.
- **Camouflage Color:** retained its viewer-dependent projection semantics and added a combined regression with Barricade, verifying that a hidden enemy occupant can be crushed without leaking its identity in the opponent's projection.
- **Chess 344200:** replaced the prior large-piece rejection with a layout routine that retains each identity's source footprint offsets, storage-cell metadata, royal classification and source order. Large bodies are placed without overlap on the appropriate two home ranks; explicit V19 blocking installations and Black Holes are respected. The regression exercises both sides and checks that both Big Rook footprints and identities survive the shuffle.
- **Chess 960:** verifies support for all 960 equiprobable outcomes and the exact pinned V19 layout mapping (index 518 maps to `rnqbbknr`, not the conventional starting rank).
- **Chimera:** synchronizes the selectable target set and chance transform support with the pinned October 15 V19 major-type set; `killer` is included and `colossus` is excluded. Royal filtering uses the V8 card identity predicate.
- **Cleanup Sacrifice:** centralizes selection, application and end-turn victim filtering on the V8 royal definition and excludes only Wall, Football and Black Hole beyond those royal identities. This avoids applying unrelated modern King-Augment or editor-only predicates.
- **Conveyor:** a piece reaching a Black Hole on the conveyor path now enters the ring destination and is then removed by the common Black Hole/removal-event pipeline, rather than treating that destination as a fixed blocker.
- **Crown:** chance candidates follow V19's center-cell placement predicate; when no directly placeable center remains, the chance support falls back to all four center cells so the reducer can perform the concealed-occupant crush behavior.

## Verification

- Environment preflight: **PASS** (CPython 3.13, OpenSpiel 2.0.2 wheel, dm-tree, ml_collections, pytest, Clang 17).
- Clang 17 / C++20 / `-O0` build: **PASS**, no compile errors. Two pre-existing Task27 dangling-else warnings remain.
- Task53 focused suite: **12/12 PASS**.
- All 19 pytest Native regression modules: **247/247 PASS**, run in three groups (98 + 62 + 87) to keep within execution limits. The final group includes Task53's 12 focused tests.
- Dedicated direct Native regression runners: **8/8 PASS** (knight transformations, grouped-piece cards, active transformations, and Task31–35 smoke suites).
- Offline wheelhouse SHA-256: **3/3 PASS**.
- Legacy `PytestReturnNotNoneWarning` warnings remain in pre-existing tests; they do not correspond to failed tests.

## Completion boundary

Task53 adds card-selection, state-transition and regression coverage for the ten cards above. The test results are not a substitute for exhaustive V19-vs-Native differential certification over every board topology, hidden-information projection, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope; stochastic behavior is evaluated by candidate support, distribution, conditional chance-request order and resulting state semantics.
