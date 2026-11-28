# Native OpenSpiel — NATIVE-CARDS-20 Implementation Report (v0.14)

## Status

**Implementation paths added with known parity limitations. Runtime verification is deferred by user request.**

No C++ build, Native test, V19 oracle generation, source-vs-Native differential comparison, full regression suite, or Deep CFR training was run for this revision. The source-level feature dimensions below are calculated from the edited constants and are not runtime-confirmed.

## Scope completed

This task resolves the six IDs carried forward from the v0.11 and v0.12 implementation batches:

1. `baby-bear`
2. `alekhine-machine-gun`
3. `feudal-contract`
4. `eagle`
5. `stake`
6. `reaper`

### Baby Bear

The ordinary, single-square, non-large attacker path now processes the Bear capture retaliation as one transition: the attacker is removed, the Bear remains on the attacker's capture destination, the retaliation counter is decremented, and the Bear receives the owner-turn movement lock. The retaliation death is also sent through the source-aware Reaper death-cell handler.

**Limitations:** large attackers, multiple captured identities, and nonstandard capture/response windows are not covered by this exact path. Growth and timing remain unverified against all profile interactions.

### Alekhine Machine Gun

The pinned profile's no-selection effect now finds the first eligible effective Queen in board order, checks own Rooks on the same file, verifies the Queen is at the appropriate extreme, and protects the Queen plus the first two same-file Rooks. Protection is represented through the Native `protected` attribute consumed by capture-protection checks.

**Limitations:** all interactions with other protection statuses, capture restrictions, and transformed/royal piece variants remain unverified.

### Feudal Contract

The candidate and application path now accepts the supported Pawn-family set including `berolina-pawn` and `squire`, in addition to Pawn, Fanatic, and Standard Bearer. Guardian restrictions, the contract identity, and the existing counterstrike transition remain in place.

**Limitations:** exact parity for all selection-order variants and large/special guardian or attacker interactions is not established.

### Eagle

Eagle is now applied in the actual card executor rather than candidate enumeration. All eligible own Knights are transformed first; then each Knight is processed sequentially through an explicit OpenSpiel chance node. Each node exposes 64 equally weighted raw outcomes, mapped modulo the nearest safe-square candidate count. Prior spawned Eagles occupy their squares before the next Knight's candidate list is generated. If no safe square exists, that Knight is skipped. Spawned Eagles receive movement reset, origin, fresh-capture lock, and transformation provenance metadata.

**Important source detail:** V19 uses `v8EaglePlacementCandidates` and `raw % candidates.length`; it does not use a deterministic first-sorted candidate. The Native implementation now models this stochastic behavior, but its finite 64-outcome raw domain is an explicit chance abstraction, not a replay of V19's seeded random stream. Moreover, Native placement safety currently relies on `SquareAttacked`, which does not reproduce every V19 `v6Attacks` geometry and overlay.

### Stake

When the supported direct-capture transition triggers Evasion, the attacker is moved to the capture square and the evading piece is removed from the board into a pending chance state. OpenSpiel then selects among the available adjacent empty squares; the chosen square receives the evading piece and the turn-boundary transition is applied.

**Limitations:** portal, large-body, and other special capture contexts are not established. The OpenSpiel chance transition is not a replay of the source's purpose-keyed seeded RNG stream.

### Reaper

Reaper death-cell counting now accepts a source-piece identity and is connected to ordinary direct captures, full large-piece removals, Baby Bear retaliation, Log automatic captures, and Black Hole occupant removals caused by a moving piece. Partial large-body fractures do not count as a complete piece death. For the pinned catalog hash, source-less delayed/card cleanup batches do not advance Reaper, matching the source's October-7 balance guard.

**Limitations:** other scripted source-caused deaths are not all connected. Exact witness ordering, Democracy interactions, and every royal-target selection/relocation priority case are not established.

## Source-level observation layout

| Quantity | v0.14 source value |
|---|---:|
| Board stride | 113 |
| Board feature size | 7,232 |
| Metadata feature size | 978 |
| Candidate-count feature index | 8,210 |
| Candidate row offset | 8,211 |
| Candidate row width | 12 |
| Action cap | 2,000 |
| Information-state tensor size | 32,211 |

The tensor length follows `8,211 + 2,000 × 12 = 32,211`. Runtime construction has not been checked in this revision.

## Project-wide counts and policies

- Registered Native card handler IDs: **73**.
- Eligible V19 catalog IDs after the six AI exclusions: **266**.
- Eligible IDs without a Native handler: **193**.
- The six AI exclusions remain `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, and `premove`.
- Death Squad remains eligible.
- Draft selection remains outside the AI action space.
- Full restricted-profile parity: **BLOCKED**.
- Full-game Deep CFR training: **DISABLED / BLOCKED**.

## Consolidated validation backlog

The following are not certified by this implementation-only revision: Exile/Judgment delayed-return and occupied-origin retry semantics; Eagle's complete non-orthodox attack geometry and seeded RNG replay; Stake's nonstandard capture contexts and seeded RNG replay; Baby Bear large/special attacker interactions; Alekhine protection cross-effects; Feudal Contract selection and capture edge cases; Reaper's remaining scripted death sources and exact execution target priority; and all cross-card, trigger/response, lifecycle, hidden-information, and perfect-recall interactions.

The later consolidated validation pass should build Native OpenSpiel, run targeted Native suites, generate V19 source oracles, perform differential comparisons, and then run the full regression suite. Those steps were intentionally not run here.

## Files updated

- `ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc`
- `ai/openspiel/NATIVE_PORT_TASKS.json`
- `ai/openspiel/NATIVE_OPEN_SPIEL_PORT_STATUS.md`
- `NATIVE_OPEN_SPIEL_REVISION.txt`
