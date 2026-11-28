# Native OpenSpiel — 30 ACTIVE Cards Implementation Batch (v0.11)

## Scope

This revision adds source-pinned Native card-action registrations and C++ state/movement/lifecycle integration for the 30 ACTIVE cards listed below. It is an implementation-first source revision, not a verified release. Per the user's instruction, no C++ build, Native test, V19 oracle generation, differential comparison, or broad regression suite was run for this batch. The previous v0.10 verification result remains historical evidence for the v0.10 source only; it does not validate the v0.11 changes.

Pinned authority:

- `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- Supported catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## Cards added

| Card ID | Implemented behavior path |
|---|---|
| `man` | Transforms one eligible non-royal minor piece into Man; preserves piece identity and flattens supported large-piece footprint state. |
| `reaper` | Transforms own Queen into Reaper and initializes nearby-capture counter. |
| `eagle` | Transforms every own Knight into Eagle and creates an additional Eagle at a nearest safe square. |
| `vip` | Marks a Pawn for delayed VIP transformation; own/enemy target delay differs. |
| `bribe` | Temporarily converts an own Knight to Amazon, then restores Knight. |
| `promotion-rush` | For the current turn, grants a selected non-Pawn non-large piece Queen-like quiet movement. |
| `breakthrough-order` | For the current turn, grants own Pawns one-step forward capture. |
| `en-passant-bang` | For the current turn, grants own Pawns diagonal-forward empty-square movement with horizontal adjacent capture. |
| `disarm` | Temporarily prevents a selected enemy non-royal piece from capturing. |
| `last-resistance` | Automatically protects the own King-role piece for two owner turns, then restores prior protection state. |
| `outpost` | Protects an eligible own piece that has entered the enemy half until it moves. |
| `inertia` | Prevents a selected enemy ranged piece from moving exactly one square. |
| `stake` | Immobilizes an eligible own piece for four owner turns, then grants one-use Evasion state. |
| `homecoming` | Moves an eligible own piece back to its recorded origin square when that square is empty. |
| `chain` | Binds two nearby enemy non-royal pieces; each is movement-constrained by distance to its partner. |
| `nullification` | Marks an eligible own piece with Nullification state. |
| `extinction` | Removes all non-royal pieces of the selected effective type for the pinned catalog profile. |
| `greek-gift` | Sacrifices an own Bishop; at owner turn end removes enemy Pawns adjacent to the enemy King-role piece. |
| `bombardment` | Selects a file and schedules its collapse after the configured owner-turn countdown. |
| `blockade` | Creates temporary wall installations around the own King-role piece. |
| `metal` | Gives an eligible own ranged piece capture immunity and one-square movement restriction with cooldown after moving. |
| `bishop-infiltration` | Temporarily grants own Bishops movement through occupied pieces. |
| `snipe` | For the current turn, lets own Bishops capture along a diagonal by jumping exactly one Pawn. |
| `overtake` | For the current turn, lets own Rooks pass allied blockers along rays. |
| `canceling` | Returns an opponent castled King to its original e-file square when that square is empty. |
| `symmetry` | For the current turn, permits own pieces to move to their horizontal mirror square. |
| `relay` | For the current turn, permits an own piece to exchange places with an aligned own piece. |
| `switcheroo` | For the current turn, permits the King and an own Pawn to exchange places. |
| `e4` | For the current turn, permits an own piece to move to e4 (White) or e5 (Black). |
| `charge` | Marks an eligible Pawn for a 1–3 square forward charge; an unused charge pawn is removed at owner turn end. |


## Native integration added

- Added all 30 IDs to the Native card registry and the source-catalog hash gate. They use a common batch enumerator/effect dispatcher with card-specific selection schemas and effect branches.
- Added per-player inventory summaries for all 30 cards (five features per card per player) and action feature tokens 14–43. The source feature layout is board stride 111, metadata 818, candidate row offset 7923, and tensor length 31923 (`2000 × 12` candidate rows plus the count feature).
- Added piece-state attributes and observation serialization for protection, outpost, inertia, stake/evasion, nullification, charge, metal, disarm, bribery, VIP countdown, promotion rush, Reaper capture count, chain membership, and related timing state.
- Connected card-granted movement rules to the Native move generator, including Breakthrough Order, En Passant Bang, Promotion Rush, Charge, Bishop Infiltration, Snipe, Overtake, Relay, Switcheroo, Symmetry, and E4.
- Added turn-boundary handling for Charge expiry, Greek Gift, Bombardment, Blockade, VIP transformation, Disarm expiry, Bribe reversion, Last Resistance restoration, Stake expiry, Metal cooldown, and one-turn card effects.
- Updated the supported-context gate to recognize the new card IDs only under the pinned source catalog. The six AI-excluded cards remain rejected and draft selection remains outside the action space.

## Known incomplete or approximate behavior

These are implementation gaps, not verified equivalences:

1. **Eagle chance placement:** V19 chooses among nearest safe squares using its chance/RNG stream. The current Native path deterministically selects the first sorted candidate because exact chance-node/RNG integration is not yet available.
2. **Stake Evasion:** the post-Stake one-use Evasion state is represented, but its V19 random adjacent-destination resolution is not connected to the Native chance stream; the current path uses deterministic stable-hash selection.
3. **Reaper non-move death events:** direct capture deaths now update the nearby counter and can trigger the V19 threshold execution/win consequence. Other V19 death sources (for example explosions and scripted removals) are not all connected to the same Reaper event path yet.
4. **Broader interactions:** card responses, all triggers, all installations/terrain combinations, complete transformed-piece follow-up abilities, chance outcomes, and player-specific hidden-information/perfect-recall semantics are not complete. Some new handlers may need refinement when the deferred batch verification is run.
5. **No execution evidence:** source edits, registration, and documentation are present, but v0.11 has not been compiled or executed. The calculated tensor size and offsets are source-level layout values, not runtime-confirmed values.

## Current counts and retained policy

- Prior verified v0.10 baseline: 13 registered handlers.
- v0.11 source registry: 43 registered handler IDs (13 prior + 30 added).
- Eligible catalog cards after the six AI exclusions: 266.
- Eligible cards without a registered handler: 223 (registration count only; not a claim that all 43 handlers are complete or exact).
- Six excluded cards remain: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, `premove`.
- Action cap: 2,000; overflow policy remains raise/no truncation.
- Deep CFR memory capacity: 10,000 per buffer.
- Full-game parity and full-game Deep CFR training: BLOCKED.

## Deferred verification plan

At the next requested verification batch, build the Native plugin and run source-derived candidate/transition fixtures, movement-set comparisons, state/observation checks, turn-boundary lifecycle tests, excluded-card checks, and the complete existing Native regression suite. Do not treat this revision as verified until those are executed against this exact source tree.
