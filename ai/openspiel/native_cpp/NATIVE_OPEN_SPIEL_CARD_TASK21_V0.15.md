# Native OpenSpiel — NATIVE-CARDS-21 (10-card batch) v0.15

## Status

**Ten additional Native ACTIVE-card handler paths and their selected action/state-transition paths have been added. This is an implementation-only update. Runtime verification and full V19 semantic parity are not claimed.**

The batch size is now fixed at **10 cards per implementation Task**. The intent is to finish the selected ten within one bounded Task instead of registering a large batch and carrying cards forward. The ten IDs below all have a Native registry entry, action enumerator, and effect handler path in the current source. No Task21 card ID is carried to Task22 as an unimplemented registry item.

## Cards included

| Card ID | Source-level implementation path |
|---|---|
| `acceleration` | Stores the activation ply and per-color extra-action cadence; completes the second action before changing player when active. |
| `barricade` | Enumerates a legal center square and installs three horizontal wall segments for the pinned V19 catalog profile. |
| `black-box` | Creates an explicit chance node over supported, unowned ACTIVE-card actions; executes the selected nested card action and records the revealed card. |
| `camouflage-color` | Adds the global camouflage effect; hides eligible opposing pieces from viewer-specific FEN/observation and from the current viewer's geometry enumeration. |
| `chess-344200` | Builds sequential Fisher–Yates chance transitions for both colors' two home ranks; King and Merchant are assigned to the home rank first, then other pieces to remaining cells. |
| `chess-960` | Exposes 960 equally weighted explicit chance outcomes and applies the corresponding Chess960 back-rank layout. |
| `chimera` | Marks an eligible own major-piece target and creates a post-move chance transition to a supported Native movement identity. |
| `cleanup-sacrifice` | Records a selected own non-royal piece and, at the owner's turn boundary, samples an eligible opposing piece of the same effective type for simultaneous removal; the friendly sacrifice still resolves if no matching enemy remains at that boundary. |
| `conveyor` | Rotates eligible occupants/installations clockwise around the 8×8 perimeter after a move; updates moved flags, supported promotion/en-passant state, and Black Hole landing resolution. |
| `crown` | Places the Crown on one of the four central squares through chance, supports inheritance/transfer, tracks holder turns, and applies the ten-turn victory condition. |

## State and observation changes

- Registered Native ACTIVE-card handler IDs: **83** (13 prior baseline handlers + the two previous 30-card source batches + 10 Task21 handlers).
- Eligible V19 catalog IDs after the six AI exclusions: **266**.
- Eligible catalog IDs without a Native handler: **183**.
- Enabled ACTIVE-card IDs after the six exclusions: **171**; ACTIVE cards without a Native handler: **88**.
- Board stride: **116**.
- Board feature size: **7,424**.
- Metadata feature size: **1,180**.
- Candidate-count feature index: **8,604**.
- Candidate-row offset: **8,605**.
- Candidate row width: **12**.
- Action cap: **2,000**; overflow remains fail-fast and is never truncated.
- Information-state tensor size: **32,605**.

The new metadata region records Task21 inventory summaries, acceleration/barricade/camouflage/conveyor/Crown state, pending Chess-344200 shuffle continuation, Chimera outcomes, and Task21 chance kinds. Two overlapping writes into the Chess-344200 continuation feature slots were removed before packaging; Black Box count is represented in its dedicated feature and Crown holder presence is inferable from the holder-color feature.

## Explicit scope boundaries (not carried as unimplemented card IDs)

The ten Native action/effect paths are present, but the following contexts are not asserted to have full V19 parity:

1. **Black Box:** the chance pool is restricted to currently registered Native handlers and uses one canonical legal selection per candidate card. It does not reproduce the complete V19 random candidate pool, random shuffle/RNG stream, or every possible target selection.
2. **Chess-344200:** the implemented path covers ordinary non-large 8×8 pieces. Large-piece home-rank layout and its complete V19 body/identity interactions are rejected rather than approximated.
3. **Chess-960:** only the standard 8×8 orthodox back-rank starting multiplicities are eligible for activation. The 960 outcome layouts are represented explicitly, but the existing castling generator still assumes the orthodox e-file King and a/h-file Rooks; Chess960-specific castling after a non-orthodox layout is therefore not implemented.
4. **Chimera:** the random transformation outcomes are restricted to the 16 movement identities currently represented by this Native slice. This is not the full V19 major-piece roulette pool.
5. **Camouflage:** the path hides the defined same-color-square opposing pieces in viewer-specific observation and geometry generation. Full hidden-information noninterference, every special attack map, and every overlay interaction are not established.
6. **Conveyor:** the current implementation rotates the orthodox 8×8 outer ring; large-piece footprints remain fixed. Special triggers, every installation type, and every cross-effect interaction are not established.
7. **Crown:** the central-square selection, holder transfer, and ten-holder-turn countdown are represented, but profile-specific regency/legacy King-role transfer and every former-piece ability cleanup are not certified identical to V19.

8. **Acceleration/Barricade/Cleanup Sacrifice:** their timing, candidate predicates, and effect consumers are represented for the pinned catalog/profile, but exhaustive cross-card and lifecycle parity is not established.

These are declared Native-subgame boundaries and consolidated-validation items; they are not silently dropped candidates within the supported path. A future scope expansion should add the missing V19 contexts before enabling them, rather than treating handler registration as proof of full support.

## Policies preserved

- AI exclusions remain exactly `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, and `premove`.
- `death-squad` remains eligible.
- Draft selection remains outside the AI action space.
- Factorized or lazy-factorized actions are not introduced.
- Distinct legal actions remain capped at 2,000; overflow raises instead of truncating.
- The V19 JavaScript source is an offline oracle only; Native runtime does not call Node/V19.

## Verification

Per the existing instruction to defer verification until a consolidated pass, this batch did **not** run:

- C++ compilation or Native plugin build;
- Native tests;
- V19 oracle generation;
- source-vs-Native differential comparison;
- full regression suite;
- Deep CFR training.

The tensor dimensions above are read from the source constants and index layout, not confirmed by constructing a runtime tensor in this revision. Packaging integrity is checked separately with SHA-256; it does not validate gameplay semantics.

## Next batch

`NATIVE-CARDS-22` is assigned the next ten alphabetically ordered enabled ACTIVE-card IDs without Native handlers:

`ascension`, `black-magic`, `brainwash`, `campfire`, `capture-the-flag`, `clockwork`, `counterattack`, `diagonal-chess`, `dice`, `disassembly`.
