# Task55 — Native ACTIVE batch 08 implementation report (v0.53)

## Scope and pinned V19 source

Task55 implements the next ten enabled V19 ACTIVE cards after Task54:

1. **Football** (`football`)
2. **Freeze** (`freeze`)
3. **Hallucination** (`hallucination`)
4. **Horse Riding** (`horse-riding`)
5. **ICBM** (`icbm`)
6. **Idol** (`idol`)
7. **Insight** (`insight`)
8. **Joker** (`joker`)
9. **Macho Chess** (`macho-chess`)
10. **Missionary** (`missionary`)

The source engine SHA-256 is `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`; the V19 catalog SHA-256 is `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`; the catalog hash is `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`.

The focused suite pins those hashes, verifies each target is enabled and `activation=ACTIVE`, verifies that the six explicit AI exclusions are unchanged, and checks the complete 27-card V19 RULE/ACTIVE set used by Joker filtering.

## V19 source-alignment and Native implementation changes

- **Football:** The neutral-installation candidate order now follows V19 square-name ordering. The central candidates use V19's blocking-installation predicate; a Black Hole is not treated as a generic blocking installation for this path. The Native state validator now accepts the Football installation's V19 `moved` and `origin` metadata after the chance outcome is resolved.
- **Freeze:** The existing native chance support is covered by a focused test for three distinct non-royal enemy anchors. The three-turn duration is decremented on the affected side's completed turns, and a selected piece's move is disabled until the duration expires.
- **Hallucination:** The viewer projection reads the effect from the affected viewer's color-effect collection and checks its `by` field against the source piece owner. Thus only the opponent of the source player sees the source player's pieces as Queens. The five-turn duration is tied to the affected viewer's completed turns; the source player's view remains unchanged.
- **Horse Riding:** The King receives Knight movement for the current turn only. The source-side action and next-turn expiry are exercised through actual legal-move generation.
- **ICBM:** The delayed blast removes the launching Queen and all identities in the target Queen's 3×3 blast area through the shared Task31 removal-event pipeline. The pending trigger is erased **before** calling `RemovePieceById`: identity removal may itself add or erase global effects (for example, Necromancy or Chain Bond), so retaining an iterator into `global_effects` across removal is unsafe. The same iterator-safety rule is applied before removal-event dispatch, which can also mutate that vector. A regression reproduces the launch/turn-boundary/blast sequence and checks that the process remains stable and all blast identities are removed.
- **Idol:** The Queen-to-Idol transformation, no-capture behavior and one-Encore-per-owner-turn rule are retained. The internal Encore marker now uses the schema-valid `fx1_` opaque effect identifier format.
- **Insight:** Candidate generation and reduction cover the V19 removable-effect families rather than a short hand-picked subset. The reducer clears eligible enemy beneficial effects and allied harmful effects across supported piece statuses/attributes, actor-owned color effects and relevant global/piece-linked state, while preserving unrelated identities and metadata.
- **Joker:** Both the actual action generator and the application-time revalidation now exclude PASSIVE cards and the full 27-card V19 `draftCategory=RULE`, `activation=ACTIVE` set. This prevents a registry-supported but invalid card from being returned. A non-RULE ACTIVE spent card remains recoverable.
- **Macho Chess:** The no-backward and sideways-only-on-capture constraints are tested in actual legal actions. Moving a King onto the opponent's back rank triggers the source-defined immediate win.
- **Missionary:** Spawn candidates use the V19 placement checks, including explicit Black Hole exclusion. Chance resolution revalidates the chosen square. The transformed Bishop and spawned Missionary preserve identity semantics, and the newly spawned piece is marked moved as required by V19.

The Native runner now includes `test_native_active_cards_task55.py` in the ACTIVE group.

## Verification

- Environment preflight: **PASS** — CPython 3.13.5, pytest 9.0.2, pyspiel/OpenSpiel 2.0.2, dm-tree 0.1.10, ml_collections 1.1.0 and Clang 17/C++20 found.
- Clang 17 / C++20 / `-O0` Native build: **PASS**. Two pre-existing Task27 dangling-else warnings remain.
- Task55 focused runtime/source-contract pytest: **12/12 PASS**.
- PASSIVE acquisition regression: **98/98 PASS**.
- PASSIVE source/completeness regression: **62/62 PASS** (20 existing `PytestReturnNotNoneWarning` warnings).
- ACTIVE regression, including Task48–Task55 and batch37: **110/110 PASS** (12 existing `PytestReturnNotNoneWarning` warnings).
- Total pytest regression: **270/270 PASS** across 21 modules in three isolated groups.
- Dedicated direct Native runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256: **3/3 PASS**.

The full regression groups and direct runners were executed as separate commands. The unified shell wrapper was not used as one combined invocation for this checkpoint; the component results above are the recorded verification evidence.

## Status accounting

The previous v0.52 focused-implementation queue recorded 62 ACTIVE cards remaining. Task55 completes ten additional cards, leaving **52** on that same queue. The concentrated ACTIVE implementation batches Task48–Task55 now cover **80/80** cards. The previously recorded **95/95 enabled PASSIVE** implementation and **90/90 White Box candidate support** remain unchanged.

## Completion boundary

Task55 completes the Native action-generation/state-transition paths and focused regression coverage for these ten cards. It is not an exhaustive V19-vs-Native differential certification across all combinations, hidden-information views, board profiles and event orderings. Perfect Recall validation remains a separate task. Exact V19 PRNG seed/state/word-stream replay is intentionally out of scope; stochastic parity is judged by candidate support, conditional chance-request order, outcome distribution and resulting state semantics.
