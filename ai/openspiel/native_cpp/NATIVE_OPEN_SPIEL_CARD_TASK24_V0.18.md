# Native OpenSpiel Card Task 24 — v0.18 (Implementation Only)

## Batch

Task: `NATIVE-CARDS-24`
Base: v0.17 / NATIVE-CARDS-23
Cards: insight, joker, macho-chess, missionary, mistake, mistake-card, monster, necromancy, othello, palace
Batch size: 10

All ten card IDs are enabled `ACTIVE` cards in the pinned V19 catalog and do not overlap the six AI exclusions. Each ID is registered to `EnumerateTask24Selections` and `ApplyTask24Effect`.

## Implemented source paths

| Card | Source-level path |
|---|---|
| Insight | Removes selected represented enemy protection statuses/attributes and own negative statuses/selected color/global effects. |
| Joker | Explicit choice to restore a consumed inventory card, restricted to cards with a registered Native handler and supported inventory state. |
| Macho Chess | Global movement-generation rule: no backward moves; noncapturing lateral movement restricted; if an en-passant move exists, move enumeration is narrowed to en-passant moves. |
| Missionary | Select an own Bishop, convert it to Missionary, then sample a second spawn square via OpenSpiel chance; supported movement/capture and freshness lifecycle are connected. |
| Mistake | On eligible ordinary direct captures, open a five-outcome chance node; one outcome reverses the capture. |
| Mistake Card | Install a protected-side one-shot effect; next eligible ordinary direct capture uses a two-outcome chance node and the effect expires at the protected owner's turn boundary. |
| Monster | Spawn a neutral Monster installation with center-first/fallback placement; periodic neutral Monster movement uses sequential chance nodes. |
| Necromancy | Record supported captured piece types by color; select an own Pawn, chance-transform it to a pool type for three own turns, then restore Pawn. |
| Othello | Mark the effect pending and flip all supported directly bracketed adjacent enemy pieces at the owner's turn boundary, including represented Royal/VIP/Merchant terminal outcomes. |
| Palace | Select the first enemy King-role found in board order, store its clipped 3x3 cells, and restrict the King-role to that cell set. |

## Explicit chance transitions

- `missionary-spawn`: uniform over prioritized diagonal candidates, then orthogonal, then nearest nonempty Chebyshev ring.
- `monster-spawn`: uniform over central 2x2 empty cells, falling back to minimum center-distance open cells.
- `necromancy-roll`: uniform over the actor's recorded Native-supported capture-type pool (without deduplication).
- `neutral-monster-move`: sequential eight-way raw chance for each due neutral Monster installation, sorted by installation ID; raw direction maps modulo the eligible candidate count.
- `mistake-capture`: Mistake has five equiprobable outcomes (1 reversal); Mistake Card has two (1 reversal). The normal path resumes the original move through a bypass token.

OpenSpiel chance outcomes do not reproduce the seeded V19 JavaScript RNG stream.

## Source-derived model input

| Component | Value |
|---|---:|
| Base piece channels | 12 |
| Variant type channels | 50 |
| Piece attribute channels | 58 |
| Installation channels | 5 |
| Terrain channels | 1 |
| Board stride | 126 |
| Board features | 8064 |
| Metadata features | 1200 |
| Candidate count feature index | 9264 |
| Candidate row offset | 9265 |
| Candidate row width | 12 |
| Action cap | 2000 |
| Tensor size | **33265** |

These dimensions are calculated from source constants and are not runtime-verified.

## Static checks

- Native registry contains 113 unique entries; the ten Task24 IDs each map to the Task24 enumerator and apply handler.
- Five Task24 chance kinds have explicit `DoApplyAction` branches.
- The task ledger and pinned card catalog parse as JSON.
- All ten new IDs are enabled `ACTIVE` and preserve the configured six-card AI exclusion list.
- No C++ compilation or runtime test was executed.

## Scope boundaries

- Insight removes only the Native-represented statuses, piece attributes, palace/chain effects and selected color effects enumerated in Task24HasInsightRemovable/ApplyTask24Effect; it does not clear every V19 status, effect family, or every player-scoped modifier.
- Joker can restore only a consumed card that has a registered Native handler, uses_remaining=0, and is not itself Joker/Blood Card or a RULE-acquired card. V19 recovery of other ACTIVE cards is not represented.
- Macho Chess applies the Native global backward-move and non-capturing lateral-move restrictions, plus en-passant-only move restriction when any en-passant move exists. Interactions with every special move geometry and source-specific move generator remain unverified.
- Missionary selection requires an own orthodox Bishop. Missionary spawn uses the prioritized diagonal/orthogonal/ring candidate sets and explicit OpenSpiel chance; the native candidate order is sorted by square and is not a replay of the V19 RNG stream. Missionary movement/capture is limited to the Native ordinary 8x8 geometry and implemented fresh-no-capture lifecycle.
- Mistake (1/5) and Mistake Card (1/2) intercept eligible ordinary direct captures only. En-passant, portal, jump, large-body, health-hit, special-move and other nonordinary capture channels are not intercepted. Democracy capture survival, Imperial Study and every capture-trigger side effect are not replicated in the reversal branch.
- Monster placement uses center-first/fallback empty cells. Neutral Monster movement is represented as sequential explicit 8-outcome chance nodes for installations sorted by installation ID and due every three half-moves; it filters only the represented Native installation/status predicates. Reaper-soul accounting, pending-spawn/portal reservations and every Omega Chesstron/source-specific side effect are not integrated.
- Necromancy records captured friendly pieces only when their effective type has a Native variant-type channel; unsupported V19 piece families and Colossus Core links are omitted. The pool has a cap of 64, chooses among recorded supported types, and the temporary Pawn transformation/no-capture duration is represented for the Native-supported profile; Berolina Pawn is not modeled.
- Othello converts directly bracketed one-step queen-direction enemy anchors at the owner turn boundary, including King-role/VIP/Merchant terminal conversion. Quantum-cell alternates, large-piece footprint cases and nonstandard capture/defection hooks are not represented.
- Palace confines the first enemy King-role anchor found in board order to its clipped 3x3 cell set. Multiple King-role candidates, alternate Royal semantics and every teleport/portal/forced-movement escape channel remain unverified.
- All Task24 stochastic transitions use explicit OpenSpiel chance outcomes; they do not replay the seeded V19 JavaScript RNG stream. Cross-card trigger ordering and all card/effect interactions remain pending consolidated differential validation.

## Verification state

**Implementation-only.** C++ build: not run by user request. Native tests: not run by user request. V19 oracle generation and differential comparison: not run by user request. Full regression: deferred. Deep CFR: blocked pending full-game readiness and consolidated validation.

## Catalog continuation

Enabled ACTIVE cards without a registered Native handler: 58.
Next batch (`NATIVE-CARDS-25`): panic, periodic-collapse, poisoned-pawn, portal, quantum-mechanics, random-roulette, recycling, reposition, revelation, royal-command.
