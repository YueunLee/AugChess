# Native OpenSpiel Card Task 25 — v0.19 (Implementation Only)

## Batch

Base: v0.18 / `NATIVE-CARDS-24`  
Task: `NATIVE-CARDS-25`  
Cards: `panic, periodic-collapse, poisoned-pawn, portal, quantum-mechanics, random-roulette, recycling, reposition, revelation, royal-command`  
Registered Native card handlers: **123** (source registry count)  
Enabled catalog IDs after six AI exclusions: **266**  
Enabled ACTIVE cards after exclusions: **171**  
Eligible ACTIVE cards without a Native handler: **48**

## Implemented source paths

- Panic: select two eligible enemy piece identities; at the opponent turn boundary, relocate them sequentially through explicit 64-outcome raw chance nodes modulo the supported legal-empty destination list.
- Periodic Collapse: advance one outer ring every twentieth completed full turn, preserving collapse depth in Native global state.
- Poisoned Pawn: sample up to three distinct eligible allied Pawn identities without replacement using sequential OpenSpiel chance nodes; capturing a poisoned Pawn applies a two-own-turn poison-stun to supported ordinary attackers.
- Portal: connect c3 and f6 for supported orthodox rook, bishop and queen slider rays through the paired portal.
- Quantum Mechanics: prohibit capture on the first supported ordinary move after activation and attach a chance-selected alternate-square marker to the moved piece for the opponent turn window.
- Random Roulette: select an eligible non-royal major piece and transform it through an explicit chance outcome over the implemented Native variant-type pool, with type-specific initialization for supported Wizard, Windmill and Bear states.
- Recycling: record supported normally captured allied-piece types in a dedicated per-side pool, constrain orthodox Q/R/B/N Pawn promotion choices to matching recorded entries, and consume the chosen type on promotion.
- Reposition: prohibit ordinary captures for the owner turn and force the first eligible ordinarily moved piece to make one additional noncapturing move before turn handoff.
- Revelation: after 60 completed full turns, terminate by the Native material-value sum over unique remaining piece identities; equal material yields a draw.
- Royal Command: from the owner’s next turn, substitute King-like ordinary movement for supported allied single-cell pieces for two completed own turns.
- NativeCardToken: add unique nonzero action-feature tokens for every Task22–25 registered card, so all registered card actions remain distinguishable in the candidate-action tensor.

## Explicit chance transitions

- `panic-roll`: 64 equiprobable raw outcomes for each selected piece; raw outcome is reduced modulo the sorted supported legal-empty destination list. The two target pieces are processed in selection order.
- `poisoned-pawn-roll`: Uniform outcome over the remaining eligible Pawn identity list, removing each selected identity before the next roll; at most three unique Pawns are poisoned.
- `random-roulette-roll`: Uniform outcome over supported Native variant types excluding the current type. This deliberately does not include unimplemented V19 variant families or exact full V19 initialization.
- `quantum-position`: 64 equiprobable raw outcomes reduced modulo currently available empty squares, stored as a single alternate-square observation marker rather than true double occupancy.


## Model input dimensions

All dimensions below are derived from C++ source constants. They are **not runtime verified**.

| Quantity | Value |
|---|---:|
| Base piece channels | 12 |
| Variant type channels | 50 |
| Piece attribute channels | 62 |
| Installation channels | 5 |
| Terrain channels | 1 |
| Board stride | 130 |
| Board feature size | 8320 |
| Metadata features | 1264 |
| Candidate count feature index | 9584 |
| Candidate row offset | 9585 |
| Candidate row features | 12 |
| Action cap | 2000 |
| Total tensor size | **33585** |

## Known scope boundaries

- Panic excludes large pieces and King-role/royal targets; relocation candidates use the Native ordinary geometric move generator and do not cover every special-move, large-body, portal or nonstandard occupancy path.
- Periodic Collapse removes identities intersecting the current outer ring through the Native generic removal path. Source-specific death accounting, simultaneous interactions, special installation occupancy and exact post-collapse win/terminal rules are not fully mirrored.
- Poisoned Pawn samples up to three unique currently represented Pawn identities with explicit uniform chance. Stun is applied only for supported ordinary direct captures by non-royal, non-King-role, non-large attackers; en-passant, large-body, special and scripted capture paths are not comprehensively intercepted.
- Portal only augments orthodox rook/bishop/queen slider rays through c3/f6. Variant sliders, jumps, nonstandard portals, occupancy edge cases and all source-specific portal transitions are not covered.
- Quantum Mechanics stores one alternate square as a marker on a single piece. It does not implement true simultaneous occupancy, alternate geometry/attack generation, duplicate state branches or full information-set uncertainty; only the first supported ordinary noncapture move is intercepted.
- Random Roulette outcome pool is limited to Native-recognized variant types with registered feature channels. Large-piece variants, unimplemented variants, complete V19 outcome weighting and all type-specific initial attributes are not reproduced.
- Recycling records only supported types removed through the standard direct-capture path. Current Move promotion encoding exposes only orthodox Q/R/B/N outcomes: variant types are recorded in the pool but are not yet selectable as promotion outcomes, despite the Catalog wording. Some special captures, multi-cell damage/fracture, scripted removal and non-move death paths are not included; the pool is capped at 64 entries.
- Reposition applies the no-capture restriction in the ordinary geometry path and forced continuation to the first eligible ordinary single-cell move. Special moves, automatic moves, nested response windows and large-piece movement are not comprehensively covered.
- Revelation uses Task22MaterialValue over Native-recognized remaining identities and skips unknown material values. Exact V19 pieceCombatValue parity and interactions with all terminal effects remain unverified.
- Royal Command substitutes King-like movement only in the ordinary single-cell movement path; large pieces, castling and special/automatic movement paths are not fully integrated.
- All new stochastic paths are explicit OpenSpiel chance distributions and do not replay the V19 seeded RNG stream.


## Validation status

Source-level checks only: registry entries, Task25 enumerator/applier connections, explicit chance branches, Catalog order/exclusions, Ledger JSON and package structure. No C++ build, Native runtime tests, V19 oracle generation, differential comparison, full regression, or Deep CFR training was run. These remain deferred for consolidated validation. The implementation must not be described as full V19 behavioral parity or runtime-verified.

## AI policy preserved

Excluded from all AI card pools: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, `premove`. `Death Squad` remains eligible. Draft selection remains outside the AI action space.

## Next batch

`NATIVE-CARDS-26` (10 IDs, Catalog order): `rule-bombs, rule-ticket, sacrifice, scarecrow, schrodinger-pawns, socialism, spy, stealth, submerge, substitution`.
